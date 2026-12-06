# Conflict Handling and Per-Store Resolution Policies

## 1. What Is a Distributed Data Conflict?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications may persist data in MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). These four stores provide different access models, replication mechanisms, transactions, and concurrent update handling. Hence, **you cannot apply a single conflict-resolution policy uniformly across every store**.

Consider an ordering service: two requests both read `available = 1` for product `p-42` and both attempt to reserve one unit. If both write `available = 0` without checking the previously read state, the system may confirm **two orders for one unit of inventory**. The final value 0 looks plausible, yet **the business decision was wrong**.

Another example: two devices edit the same user's display name while offline. Upon syncing, you must choose among “last edit”, “higher version”, prompting the user, or merging by business rules. Depending on the store, detecting two versions and resolving them occurs at different layers.

### 1.1. Three Levels of Conflict to Separate

| Level | Example | Question to Answer |
|---|---|---|
| **Concurrent write contention** | Two Java instances update balance/inventory simultaneously | How do we prevent lost updates, duplicate writes, or broken invariants? |
| **Replica and timing conflicts** | Writes reach different replicas; updates arrive out of order | Does the store decide observed values by timestamps, commit order, or consensus? |
| **Business / cross-store conflicts** | MongoDB recorded the order, Redis holds stale cache, Neo4j has not received the event | Which source is authoritative, and how are events replayed and reconciled? |

**A successful write does not mean a conflict was resolved correctly at the business level.** The database may commit cleanly while the application made two decisions over the same unit of resource. Conversely, a write rejected due to a revision mismatch is **a useful signal**, not an error to retry blindly.

## 2. Shared Vocabulary for Analyzing Conflicts

Before choosing drivers or Spring Data annotations, align on these concepts:

- **Lost update:** two parties read the same state, and the later writer inadvertently overwrites the earlier writer's change.
- **Write skew:** two transactions read related state and modify different records, violating a cross-record invariant; not every anti-lost-update mechanism prevents write skew.
- **Duplicate effect:** timeouts or retries cause an operation with side effects to execute twice.
- **Stale read:** a read observes data older than a value already written elsewhere.
- **Conflict detection:** detecting prior data modification via revisions, conditional writes, uniqueness constraints, locks, transaction conflicts, or consensus.
- **Conflict resolution:** deciding which value to keep, how to merge, or escalating to manual handling.
- **Idempotency:** re-running the same request produces no new business side effects after the first successful execution.

### 2.1. Timeline of a Lost Update

```text
Time           Request A                       Request B
T1             Read stock = 5
T2                                             Read stock = 5
T3             Compute stock = 4
T4                                             Compute stock = 4
T5             Write stock = 4
T6                                             Write stock = 4

Outcome: stock = 4 even though two requests decremented 1.
```

Several solutions exist depending on the operation:

1. **Atomic update commands:** decrement quantity and check non-negativity inside one command or appropriate transaction.
2. **Optimistic concurrency control (OCC):** add condition `revision = expectedRevision`; only one writer wins while the loser re-reads and decides.
3. **Transactions/locks:** serialize related read/write operations within the datastore's scope.
4. **Contention-avoiding data design:** split hot objects, use append-only events, or adopt suitable resource-allocation models.

Selection is driven not just by “which store is faster”, but by **which invariant must be protected**. For view counts, bounded discrepancies under a defined model may be acceptable; for money or inventory, lost updates must not be assumed acceptable.

### 2.2. Revision, Schema Version, and Timestamp Are Not Interchangeable

| Field | Role | How It Can Be Used |
|---|---|---|
| `revision` | Detects whether an aggregate changed | Compare-and-set: write only if revision matches the value read |
| `schemaVersion` | Identifies data structure for decoding | Select v1/v2 mapper; never use in place of OCC |
| `updatedAt` | Time the update was recorded | Display, filtering, freshness checks; not an automatic conflict lock |
| Request/event ID | Identifies a business command/event | Deduplicate on retries or replays |
| Log sequence/offset | Marks position in an event stream | Per-partition/aggregate processing order within guaranteed scope |

Machine clocks can drift; a “later” timestamp does not necessarily represent the better business decision. **Last-write-wins (LWW) is a policy**, not the definition of consistent data.

## 3. Process for Choosing a Resolution Policy Before Writing Code

Clarify five questions:

1. **What object is protected?** A field, document, key, row/partition, node, relationship, or a multi-record invariant?
2. **What kind of contention occurs?** Concurrent requests, replica lag, offline edits, timeout retries, or updates from two systems?
3. **What guarantee is desired?** Prevent overselling, avoid overwriting edits, accept eventual consistency, or require an owner's decision?
4. **Where does the conflict check happen?** Filter update, CAS, transaction, constraint, queue, workflow, or business logic?
5. **What happens when a conflict occurs?** Reject with `409 CONFLICT`, re-read and retry, merge independent fields, retain competing versions for reconciliation, or escalate manually?

```mermaid
flowchart TD
    A[Receive write command] --> B{Business invariant?}
    B -->|Single entity| C[Atomic update / CAS]
    B -->|Multiple entities in same store| D[Evaluate transactions and isolation]
    B -->|Multiple stores| E[Choose authoritative source and workflow]
    C --> F{Conflict?}
    D --> F
    E --> G[Outbox, idempotent consumer, reconciliation]
    F -->|No| H[Return success]
    F -->|Yes| I[Classify and apply business policy]
    I --> J[Reject / bounded retry / merge / manual review]
```

This is a business decision flow; it does not imply every store supports transactions or CAS with identical semantics.

## 4. MongoDB: Atomic Updates, Conditional Writes, and Transactions

MongoDB writes on a replica set's **primary** under MongoDB replication mechanics; write operations on a single document are atomic at the document level. MongoDB does not provide a generic built-in rule like “two concurrent documents automatically merge fields” for all cases. If both requests perform full **replace** operations based on stale reads, the application can still suffer lost updates.

### 4.1. Using Filters to Protect an Invariant

Suppose collection `inventory` contains:

```json
{
  "_id": "p-42",
  "available": 1,
  "revision": 7
}
```

This MongoDB command decrements one unit only when enough stock remains:

```javascript
db.inventory.updateOne(
  { _id: "p-42", available: { $gte: 1 } },
  { $inc: { available: -1, revision: 1 } }
);
```

MongoDB evaluates the update filter against the document state when the command is applied. Two competing requests on the same document cannot **both** succeed when each requires `available >= 1` and only one item remains. The application must inspect `matchedCount`: 1 means the condition matched and the update applied; 0 means no match or missing document.

**Never split into “read available → compute available - 1 → write new number”** if you intend to rely on atomic conditional update semantics.

### 4.2. Java Driver: Atomic Conditional Update

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class InventoryWriter {
    static boolean reserveOne(
            MongoCollection<Document> inventory, String productId) {
        UpdateResult result = inventory.updateOne(
            Filters.and(
                Filters.eq("_id", productId),
                Filters.gte("available", 1)),
            Updates.combine(
                Updates.inc("available", -1),
                Updates.inc("revision", 1)));
        return result.getMatchedCount() == 1;
    }
}
```

This snippet illustrates a single-document command assuming `available`/`revision` are integer fields. In real systems, configure suitable write concerns, distinguish network errors from `matchedCount = 0`, enforce tenant authorization, and manage clients properly.

**Critical trap:** if the client times out right after the command succeeds, it may miss the response. Blindly re-calling `$inc` **can decrement twice**. Atomicity of a single command does not equal idempotency of the overall request. When preventing double effects, pair a request ID and deduplication mechanism with the inventory update inside an appropriate atomic/transaction scope.

### 4.3. Compare-and-Set via Revision

For updates that cannot be expressed as `$inc`, use a revision:

```javascript
db.products.updateOne(
  { _id: "p-42", revision: 7 },
  {
    $set: { price: 1290000 },
    $inc: { revision: 1 }
  }
);
```

If the document already moved to revision 8, `matchedCount = 0`. The application can return `409 CONFLICT` with the newer revision for user confirmation, or reload and merge independent fields under an **explicit business policy**.

Spring Data MongoDB supports optimistic locking via `@Version` on supported save flows; to ensure it reliably catches conflicts, inspect mapping rules, operation types, write concerns, and exceptions for your version. Certain bulk or native updates may **not automatically enforce** the same version checks unless designed explicitly.

### 4.4. Unique Indexes and Multi-Document Transactions

If the requirement is “each user can use a promo code only once”, enforce a database-level constraint such as a unique compound index on `(campaignId, userId)`:

```javascript
db.coupon_uses.createIndex(
  { campaignId: 1, userId: 1 },
  { unique: true }
);
```

Two concurrent inserts with the same key pair cannot both create valid documents; the loser receives a duplicate key error to classify. Inspect existing indexes and legacy data before enforcing uniqueness constraints.

When operations must update **multiple documents/collections**, MongoDB provides transactions on supported topologies and configurations. Use sessions/transactions properly, retry transient transaction conflict errors, and avoid external side effects inside logic blocks that may retry.

Transactions uphold guarantees within MongoDB's scope and isolation; **they do not automatically roll back** external Redis or Neo4j operations. When commit encounters a timeout or uncertain outcome, follow driver guidance on unknown commit results rather than initiating a fresh business transaction and repeating all side effects.

### 4.5. Replication and Freshness Are Not Field-Level Conflict Policies

Read concern, write concern, read preference, and sessions affect write durability and read freshness. For example, reading from a secondary may return data older than the primary. Reading stale data and sending an unconditioned replace can drop newer edits; the fix is **protecting writes**, not merely raising read concern.

Do not invent an application policy claiming “higher timestamp always wins” simply because MongoDB has an oplog or primary write order. During failovers, consider write concern and potential rollbacks of insufficiently durable writes. Choose guarantees based on business needs and test on real topologies.

## 5. Redis: Atomic Commands, Optimistic Transactions, and Timed Locks

Redis executes commands on a single server with per-command atomic semantics; structures such as Strings, Hashes, Sets, and Sorted Sets offer specialized atomic updates. This helps avoid lost updates for **operations expressible as Redis commands**, yet it does not mean multiple Java operations across keys or stores form a rollback-capable transaction.

### 5.1. Atomic Commands Instead of Read–Modify–Write

For counters:

```text
SET pageview:42 0
INCR pageview:42
INCR pageview:42
GET pageview:42
```

Two `INCR` commands increment the counter by two without a race where both clients read 0 and `SET 1`. However, **one request retried twice can increment twice**: `INCR` is atomic, not idempotent by request ID.

For inventory, `DECR` alone does not stop negative numbers. Use a Lua script or Redis Function to **check the condition and decrement within one server-side operation**:

```lua
-- KEYS[1]: String key holding reservable quantity
local available = tonumber(redis.call('GET', KEYS[1]))
if available == nil then
  return -2  -- key missing or not a valid number
end
if available < 1 then
  return 0   -- out of stock
end
redis.call('DECR', KEYS[1])
return 1     -- reserved one unit
```

Invoke scripts with explicit key lists, execution timeouts, and error handling. In Redis Cluster, keys in multi-key operations must obey hash-slot constraints; never assume Lua provides arbitrary cross-shard transactions.

**Caution:** this script protects **a single execution**, not deduplication of **a resent business command**. If the connection drops after the script returns yet before the client receives the reply, retrying can decrement again. Store a request ID and processing outcome within the same atomic scope when duplicate prevention is required.

### 5.2. `WATCH`/`MULTI`/`EXEC` and Redis-Style CAS

Redis supports optimistic transactions: a client `WATCH`es keys, reads values, and queues a `MULTI`/`EXEC` transaction. If watched keys change before `EXEC`, Redis aborts execution, allowing the application to re-read and retry within bounds.

```text
Client A                   Client B
WATCH stock:p-42
GET stock:p-42  => 5
                           DECR stock:p-42  => 4
MULTI
SET stock:p-42 4
EXEC  => aborted because watched key changed
```

Important differences to note:

- `WATCH` binds to a **specific connection**; with Java Redis connection pools, retain the exact same connection through the whole cycle.
- `MULTI/EXEC` batches commands per Redis semantics; **there is no SQL-style rollback** for already-executed commands if a command inside fails at runtime.
- `WATCH` detects per-key changes, **not arbitrary multi-store business invariants**.
- High contention on the same key causes repeated retries to fail. Bound retries, add backoff, and return clear errors when completion fails.

### 5.3. `SET NX` and Distributed Locks: Not a Cure-All for Conflicts

Redis can use `SET lockKey token NX PX ttlMillis` to request ownership of a key for a lease duration:

```text
SET lock:product:p-42 random-owner-token NX PX 5000
```

A random token identifies the owner; on unlock, delete only if the current value still matches the issued token (typically via an atomic script/transaction), **never an unconditional `DEL lockKey`**.

However, TTL locks create a classic hazard:

1. Client A acquires the lock and pauses for longer than 5 seconds.
2. The lock expires; client B acquires a new lock and updates the data.
3. A resumes and **still executes its stale write**, despite no longer holding the lock.

Thus, for strong invariants, evaluate **monotonically increasing fencing tokens checked by the target resource**, or use CAS/transactions directly in the authoritative datastore. A Redis-only lock does not create distributed transactions across MongoDB, Cassandra, or Neo4j.

### 5.4. Replication, Failover, and Conflict Policies

In standard Redis primary/replica deployments, replication can be asynchronous; a write accepted by the primary is not guaranteed to appear immediately on replicas or survive all failovers. Mechanisms such as `WAIT` improve replica receipt guarantees in some scenarios, yet **they do not turn Redis into a strongly durable transactional database under every failure**.

Some Redis editions/deployments support **active-active/CRDTs** or multi-primary capabilities where merge rules depend on data type and product behavior. Never generalize from ordinary Redis command atomicity that all multi-region setups apply identical “last-write-wins” rules.

**Good fits:** high-throughput counters, rate limiters, caches, short-lived session state. When Redis caches authoritative MongoDB data, cache conflicts are handled via **version/TTL invalidation and refresh**; never let cache decide that an order succeeded.

## 6. Cassandra: Timestamp-Based Last-Write-Wins and Lightweight Transactions

Cassandra distributes data by partition and replicates across nodes. For **standard column writes** under contention, reconciliation relies primarily on cell-level **write timestamps** plus value/tombstone tie-breakers when timestamps match. Hence Cassandra is commonly described as **timestamp-based last-write-wins (LWW)**, not “last request to reach a node” or “last commit on a reliable global clock”.

### 6.1. LWW Can Drop Valid Updates

Suppose two clients update the same `display_name` column in a row:

```text
Client A (timestamp 200): display_name = "An"
Client B (timestamp 201): display_name = "Bình"

Winner under LWW reconciliation: "Bình"
```

If client B's clock ran fast, `timestamp 201` does not mean B edited after seeing A's update. A write with an anomalous future timestamp can also make subsequent updates with lower timestamps unable to overwrite that value.

Key facts to understand:

- Cassandra **does not automatically keep both concurrent versions for the application to choose** on ordinary fields; under storage policy, one value wins reconciliation.
- LWW operates at **cell granularity**, so columns within one row can reflect different writers if writers touch disjoint column subsets.
- Writing `NULL`/deleting creates **tombstones** that participate in anti-resurrection rules; TTL, compaction, and repair settings affect cost and operational safety.
- Some data types have different semantics—such as **counters**, collections, or conditional writes; never assume “higher timestamp accumulates properly” for every type.

If the business rule requires “two devices editing the same field must detect the conflict and merge”, ordinary LWW writes are **insufficient**; record revisions/operation logs or use conditional updates.

### 6.2. Consistency Levels Do Not Automatically Resolve Business Conflicts

With `RF = 3`, configuring `QUORUM` for reads and writes selects replica participation counts. Under proper assumptions, `R + W > RF` lets reads/writes observe acknowledged updates at the requested consistency level. However:

- It does not mean two clients modifying the same column concurrently will have changes **merged** or the later one rejected.
- It does not eliminate **competing timestamps**, clock skew, request timeouts, repairs, or weak idempotency.
- In multi-datacenter deployments, distinguish cluster-wide `QUORUM` from per-datacenter `LOCAL_QUORUM`, along with replication definitions.
- You cannot conclude every scenario is linearizable merely by selecting `QUORUM`.

Consistency levels govern how many replicas participate; a **business rule** such as “transition PENDING to APPROVED at most once” needs another mechanism.

### 6.3. Lightweight Transactions (LWT): Compare-and-Set

Cassandra supports conditional updates via **lightweight transactions** (consensus for conditional operations). Simple table example:

```sql
CREATE TABLE order_state (
    order_id text PRIMARY KEY,
    status text,
    revision int
);

INSERT INTO order_state (order_id, status, revision)
VALUES ('o-100', 'PENDING', 1)
IF NOT EXISTS;
```

Transitioning state with the read revision:

```sql
UPDATE order_state
SET status = 'APPROVED', revision = 2
WHERE order_id = 'o-100'
IF revision = 1;
```

The conditional write returns `[applied]`: `true` if the condition succeeded, `false` if revision changed or the condition no longer holds. The application must inspect the result and distinguish **valid conflicts** from uncertain connection/timeout errors.

**Do not default every write to LWT:** it carries higher coordination overhead than regular writes. Reserve it for invariants genuinely requiring CAS, bound contention, and monitor latency. LWT protects conditional checks within the relevant partition under Cassandra semantics; it does not create general ACID transactions across arbitrary partitions, tables, or datastores.

### 6.4. Java Driver 4: Reading CAS Outcomes

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class OrderStateWriter {
    static boolean approve(
            CqlSession session, String orderId, int expectedRevision) {
        PreparedStatement ps = session.prepare(
            "UPDATE order_state " +
            "SET status = ?, revision = ? " +
            "WHERE order_id = ? IF revision = ?");

        ResultSet result = session.execute(ps.bind(
            "APPROVED",
            expectedRevision + 1,
            orderId,
            expectedRevision));

        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
```

This Java Driver 4 example inspects `[applied]`. It does not distinguish a missing record from a changed revision; if exact business error messages are needed, read/inspect further per policy.

On timeout, **never assume the LWT failed**. A conditional write may have been accepted while the response was lost. Re-read state or persist operation IDs/idempotency in the data model. With revision updates, retrying the same `expectedRevision` generally avoids a second transition, yet you must tell whether the current state came from your request or a competing one.

### 6.5. LWT, Counters, and Transaction Needs

Do not pick Cassandra **counters** simply wanting “safe numeric addition” in every context; counter retry, idempotency, and operation limits differ from ordinary integer columns. If a counter write succeeds and the client misses the reply, retrying can increment twice.

For changes spanning multiple rows, design around aggregates/partitions or dedicated workflows. Cassandra batches are not general SQL transaction mechanisms; never use batches to enforce multi-partition invariants without checking real limits.

## 7. Neo4j: Graph Transactions, Constraints, and Relationship Conflicts

Neo4j provides transactions over nodes and relationships using locking and conflict detection under graph database semantics. It fits invariants expressible and verifiable **within a single graph transaction scope**. However, transactions do not enforce business rules automatically unless the application adds proper conditions or constraints.

### 7.1. Uniqueness Constraints Prevent Entity Duplicates

For instance, each `User` has a unique business ID:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.id IS UNIQUE;
```

When two concurrent requests create nodes with the same `id`, the constraint prevents duplicate nodes violating uniqueness. Design IDs and tenant scopes for your domain; never merely run `MATCH` to check “not found” in Java and then `CREATE`, because another writer can interleave between the two statements.

Cypher offers `MERGE` to match or create a pattern:

```cypher
MERGE (u:User {id: $userId})
ON CREATE SET u.displayName = $displayName
RETURN u.id AS id;
```

`MERGE` is useful when pattern idempotency is needed, yet **it does not replace constraints**. Especially with relationships, complex patterns, and concurrency, inspect lock scope, uniqueness, and contention errors; never treat `MERGE` as a “never-duplicating distributed transaction” for the entire graph.

### 7.2. Lost Updates on Node Properties

Suppose two users edit `profile.bio` concurrently:

```text
Request A reads bio = "A" and decides to change to "B".
Request B also reads bio = "A" and decides to change to "C".
Request A writes "B"; Request B writes "C".
```

If the application permits both writes without checking revisions, the earlier update can be overwritten. A transaction serializing write execution does not automatically detect **conflicts in modification intent based on stale reads**. You can apply:

- A `revision` property checked via `WHERE u.revision = $expectedRevision` before updating.
- A Cypher transaction checking state with appropriate locks/isolation and returning updated node counts to confirm success.
- Field-level merge policies or prompting the user if two operations edited the same non-mergeable field.

Conditional update example:

```cypher
MATCH (u:User {id: $userId})
WHERE u.revision = $expectedRevision
SET u.displayName = $newName,
    u.revision = u.revision + 1
RETURN u.id AS id, u.revision AS revision;
```

**Very important caveat:** a conditional read-then-write pattern on a graph must be evaluated under Neo4j's actual locking and isolation mechanics. If concurrent transactions contend on the same node and the revision check occurs before a write lock is held, additional query structure or locking may be required to guarantee true CAS behavior. **Never look at `WHERE revision = ...` and equate it to atomic CAS across every backend**. For critical invariants, verify transactions/locking with concurrency tests or framework-supported mechanisms.

### 7.3. Java Driver: Managed Transactions and Retries

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

final class Neo4jUserWriter {
    static String createIfAbsent(
            Driver driver, String userId, String displayName) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> tx.run(
                "MERGE (u:User {id: $id}) " +
                "ON CREATE SET u.displayName = $name " +
                "RETURN u.id AS id",
                Map.of("id", userId, "name", displayName))
                .single().get("id").asString());
        }
    }
}
```

Managed transaction callbacks can be retried by the driver on recognized transient errors. Never send emails, charge external payment gateways, or publish events **directly inside the callback** expecting single execution. For uniqueness or business conflicts, not every error should retry; classify by error code and business goal.

### 7.4. Relationship Creation Conflicts

Two requests concurrently try to create `(a)-[:FOLLOWS]->(b)`. If the application uses `CREATE`, business-duplicate relationships can appear. Use `MERGE` for identified relationship patterns and design constraints/locking or model **at most one allowed relationship per pair**. If relationships carry their own operation IDs, define explicit idempotency rules; never assume Neo4j relationships are automatically unique per node pair.

Neo4j provides session/transaction mechanisms and bookmarks for causal coordination across cluster reads and writes. Bookmarks help implement read-after-write within supported scope, yet **they do not resolve business conflicts across MongoDB, Redis, and Cassandra**.

## 8. Comparing Conflict Policies Across Four Stores

| Store | Notable Guarantee Unit | Conflict Detection / Prevention Mechanisms | Limits to Remember |
|---|---|---|---|
| **MongoDB** | Atomic single-document update; multi-document transactions where supported | Conditional filters, `$inc`, revision/`@Version`, unique indexes, transactions | Uncertain timeouts; stale reads and write concerns; external stores do not roll back |
| **Redis** | Server-side atomic commands and scripts/functions; optimistic transactions | `INCR`, Lua, `WATCH/MULTI/EXEC`, `SET NX` where suitable | Retries can duplicate effects; lock TTLs; replication/failover not strong by default |
| **Cassandra** | Distributed writes, cell-level timestamp reconciliation; conditional LWT | LWW for normal writes; `IF NOT EXISTS`, `IF revision = ...` for CAS | Clocks/timestamps, tombstones, LWT cost, not arbitrary cross-partition ACID |
| **Neo4j** | Graph transactions, constraints, and graph-data locks | Unique constraints, transactions, revision checks, and relationship modeling | Graph contention, concurrency semantics, retried callbacks, and external side effects |

**No single Spring Data annotation translates an identical conflict policy into equivalent behavior across all four backends.** Repository abstractions organize Java code, while most real guarantees come from native statements, transaction managers, storage structures, and each system's topology.

## 9. Business-Layer Conflict Resolution Rules

Even when a datastore provides LWW, unique constraints, or CAS, the application must still decide **which updates are valid** and how to handle conflicts. Common policy families include:

### 9.1. Reject: Do Not Guess User Intent

For user profiles, when two editors modify the same `displayName` starting from revision 10:

1. Request A succeeds; revision becomes 11.
2. Request B submits `expectedRevision = 10` and hits a conflict.
3. API returns `409 CONFLICT` or the corresponding HTTP contract representation.
4. Client reloads the newer version and shows both changes for the user to decide.

This preserves user intent better than LWW when an overwrite could destroy edits. If request B modified a different independent field from A, a **verified field-level merge** can help—provided you prove the fields are truly business-independent.

### 9.2. Merge: Combine Only When a Well-Defined Operation Exists

Some data types merge more naturally:

| Data | Possible Strategy | Warning |
|---|---|---|
| User-contributed tag set | Set merge with explicit add/remove rules | Concurrent add and remove of the same tag needs set semantics, not simple union |
| Event counters | Atomic increments or suitable distributed counters | Retries duplicating effects remain a hazard |
| Text content | Keep both versions or use suitable OT/CRDT | “Latest version wins” string overwrites can discard edits |
| Shipping address | Require confirmation or bind to order version | Two addresses cannot meaningfully be “added” together |
| Payment status | State machine with valid transitions and authoritative source | Reject LWW if it could regress PAID back to PENDING |

A sound merge policy must define **associativity**, **commutativity**, and **idempotency** across the actual replay scenarios the system faces. Certain CRDTs offer useful convergence properties across replicas, yet **not every field or every Redis/Cassandra/MongoDB/Neo4j store is automatically a CRDT**.

### 9.3. LWW: Use Only When Losing the Earlier Value Is Acceptable

LWW can suit replaceable data, such as a “selected UI theme color” when users accept the final value under a clear rule. However, LWW is usually **unsuitable** for:

- Inventory deductions based on stale counts.
- Balances and financial entitlements.
- Legal permissions/consents requiring decision history.
- Ordered state transitions, e.g., `PAID` must never arbitrarily revert to `CREATED`.

If using LWW at the business layer, clarify **what defines “last”** (client timestamp, server timestamp, aggregate sequence, partition processing order) and how clock skew is handled. Never simply write “latest update wins” without specifying how latest is determined.

### 9.4. State Machines and Invariants

For example, an order allows only:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED
    RESERVED --> PAID
    RESERVED --> CANCELLED
    PAID --> REFUND_REQUESTED
    REFUND_REQUESTED --> REFUNDED
```

A resent `CANCEL` arriving after state already reached `PAID` cannot be decided by “which timestamp is larger” when the contract forbids `PAID → CANCELLED`. The datastore can support CAS on `status` or `revision`; **transition rules** belong to business logic.

For event streams, distinguish “redelivering an old event” from “issuing a new transition command”: both may look like write operations, yet they require different handling.

## 10. Retries After Timeout and Idempotency: The Commonly Forgotten Piece

A request can hit four situations:

| Situation | Did Server Execute? | What Did Client Receive? | Handling |
|---|---|---|---|
| Rejected before write | No | Definite error | Fix input or report conflict |
| Command succeeded, full response delivered | Yes | Success | Record outcome |
| Command succeeded, response lost | Yes | Timeout | **Uncertain**; check/retrieve outcome before uncontrolled retries |
| Command unexecuted due to connection error | No | Timeout/network error | Safe to retry if method is designed safely |

Clients usually cannot distinguish the last two rows **from a timeout alone**. Hence, retry policies must pair with operation idempotency.

### 10.1. Two Kinds of Idempotency

**Storage-operation idempotency:** setting a field to a constant value like `SET status = "APPROVED"` yields the same final value across repeated calls. Yet without conditions it can bypass revision checks or overwrite newer states.

**Business-level idempotency:** submitting the same `requestId` twice to place an order must create **only one order, one inventory deduction, and one payment record**. This often requires idempotency records, unique constraints, transactions, or a state machine within the authoritative datastore.

An HTTP contract may accept `Idempotency-Key` from clients; the backend binds the key to caller identity, operation type, and payload fingerprint. If the same key arrives with a different payload, reject it instead of returning the cached result of a different action.

### 10.2. Processing Flow for a Request with a Request ID

```mermaid
flowchart TD
    A[Receive requestId + command] --> B{requestId already processed?}
    B -->|Yes| C[Return stored outcome]
    B -->|No| D[Check invariant / revision]
    D --> E{Condition still valid?}
    E -->|No| F[Business conflict, no blind retry]
    E -->|Yes| G[Write mutation and idempotency record]
    G --> H[Return written outcome]
```

**Core design rule:** checking the request ID and writing the business mutation must be coordinated **within the same atomic boundary where possible**. If request ID lookup hits Redis while inventory deduction hits MongoDB without intermediate-state coordination, a crash between the two commands can duplicate requests or falsely mark them complete.

Store-specific approaches:

- **MongoDB:** one document holding processing state or an internal transaction combining the idempotency record with the business update; unique constraint on request ID.
- **Redis:** script/function checking the request marker and applying key updates in one atomic operation, with persistence and TTL planning.
- **Cassandra:** conditional insert/update scoped to the partition and key design; avoid assuming an LWT on table A protects a write on table B outside that scope.
- **Neo4j:** constraints for request ID/entity and a graph transaction covering the related changes; account for driver-retried callbacks.

**Never set idempotency key TTLs too short** when business retries or event replays exceed that TTL. Expiry can cause an old request to be accepted as brand new. For payments or auditable histories, many systems retain processing markers much longer than a cache.

### 10.3. Which Retries Are Safe?

Distinguish:

| Error or Result | Automatic Retry? | Reason |
|---|---|---|
| CAS/`revision` mismatch | Usually **do not** retry same payload right away | Indicates an intent conflict; re-read/apply merge policy |
| Duplicate key for same request ID | Query prior outcome and return it | Do not create a new operation |
| Transient transaction conflict | Bounded retries allowed | Avoid external side effects and ensure callbacks are safe to re-run |
| Timeout on non-idempotent operation | Only after check/dedup mechanism | Unclear whether server already executed |
| Transient unavailable replica/network | Bounded retry with backoff/jitter | Must weigh SLA and command type |
| Schema, auth, or invalid input error | Never blindly retry | Retries cannot fix root cause |

Do not map every `DataAccessException` or driver timeout into one uniform `retryWhen` loop. Verify driver retry conditions, error codes, and write durability per version and deployment.

## 11. Conflicts When the Same Data Appears Across Multiple Stores

Java application architectures often have **one authoritative write store** and other stores holding **query copies**:

- MongoDB holds product/order state.
- Redis caches product summaries.
- Cassandra stores events or key/partition-scoped history.
- Neo4j builds relationship/recommendation read models.

If MongoDB writes a new product price successfully yet the Redis update event fails, the cache lags. That is a **cross-store freshness conflict**, not two concurrent writes competing on the same row in MongoDB.

### 11.1. Choosing Authoritative Data Sources

Do not let MongoDB, Redis, and Neo4j all independently decide “official price” and reconcile by guessing “latest timestamp”. Define clearly:

| Data | Authoritative Source (Example) | Copies / Derivatives |
|---|---|---|
| Product price and status | Product aggregate in MongoDB | Redis catalog cache |
| Per-device click history | Cassandra event table | Dashboards/aggregates |
| Follow relationships | Neo4j graph updated by relationship-owning service | Caches or recommendation indexes |
| Order status | Order aggregate in chosen transactional datastore | Search/read models/notifications |

These choices are **merely an illustrative architecture**, not a rule that MongoDB is always right over Cassandra. What is mandatory is that each data group has one write-authority and canonical-source contract that copies follow.

### 11.2. Outbox and Idempotent Consumers

One cross-store update pattern writes the business mutation and an **outbox event** inside the authoritative store's transaction (when supported), after which a publisher forwards events to consumers:

```mermaid
flowchart LR
    A[Java command handler] --> B[Canonical source transaction]
    B --> C[(Aggregate + Outbox)]
    C --> D[Publisher / CDC]
    D --> E[Message broker]
    E --> F[Redis projection consumer]
    E --> G[Neo4j graph consumer]
    E --> H[Cassandra event consumer]
```

Consumers must handle **at-least-once delivery**: the same event may arrive again, arrive late, or be redelivered after the consumer succeeded but failed to ACK the broker. Never design around an assumption that every message executes exactly once across all stores.

### 11.3. Resolving Out-of-Order Events

Suppose product `p-42` has source revisions:

```text
Event E10: revision = 10, price = 1,000,000
Event E11: revision = 11, price = 1,100,000

Consumer receives E11 first, E10 later.
```

If the consumer simply applies “last arriving event wins”, Redis gets overwritten back to the old price. Enforce a policy:

1. Store `lastAppliedRevision` alongside the projection.
2. When an event arrives with revision **less than or equal to** the stored revision, ignore it per defined rule.
3. If the event is newer, check and update within **the projection's own atomic operation** to prevent races between concurrent consumers.
4. If business logic must **process every change** (e.g., adding deltas), you cannot jump from revision 9 to 11 and skip 10. Detect gaps, buffer/replay, or rebuild from source snapshots.

For projections holding **full aggregate snapshots** (events carry the final new values), skipping revision 10 to apply 11 may be valid if the contract allows. For **delta events**, preserve order and avoid missing transitions.

### 11.4. Comparing Versions to Update Redis Cache

An example using a Redis Hash holding `revision` and `price`; code must **check and write inside one Lua script/Function**:

```lua
-- KEYS[1]: product cache hash
-- ARGV[1]: source revision, ARGV[2]: source price
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'revision'))
if current ~= nil and incoming <= current then
  return 0 -- duplicate or stale event; do not regress
end
redis.call('HSET', KEYS[1],
           'revision', ARGV[1],
           'price', ARGV[2])
return 1
```

This assumes monotonically increasing revisions on **one aggregate managed by a single authoritative source**. Revisions are parsed as Lua numbers; for very large revisions, choose representations and comparisons that avoid integer precision loss in your Lua/Redis runtime. This rule does not protect un-emitted events and **does not create a transaction** between Redis and the event source.

If the cache uses TTLs, decide whether new events extend TTL; never allow stale caches to resurrect after invalidation without checking revision/freshness. A simpler strategy is **deleting the cache entry on events** and reloading from the canonical source on demand.

### 11.5. Resolving Cross-Store Divergence via Reconciliation

Do not rely solely on immediate events and retries. Build **reconciliation**:

- Scan or sample source aggregates and projections; compare revisions or normalized hashes.
- Detect missing, lagging, or diverged projections and rebuild them under defined rules.
- Monitor age of unprocessed events, revision gaps, dead-letter queues, and retry counts.
- Never overwrite a “newer copy” with an older source snapshot during concurrent events; write conditionally by version.
- Rate-limit reconciliation jobs and make them idempotent to avoid overloading stores during post-outage recovery.

This is a key trade-off in eventual consistency architectures: **the ability to heal divergence** is often just as important as reliable publishing.

## 12. Java Design Framework: Separating Business Conflicts from Infrastructure Errors

Adapters should return outcomes clear enough for services to distinguish succeeded commands, violated preconditions, and indeterminate states. Example:

```java
sealed interface WriteOutcome
    permits Applied, Conflict, AlreadyApplied, UnknownOutcome {}

record Applied(long newRevision) implements WriteOutcome {}
record Conflict(String code, long actualRevision)
    implements WriteOutcome {}
record AlreadyApplied(String operationId) implements WriteOutcome {}
record UnknownOutcome(String operationId) implements WriteOutcome {}

interface ProductCommandStore {
    WriteOutcome changePrice(
        String tenantId,
        String productId,
        long expectedRevision,
        long newPrice,
        String operationId);
}
```

This is an **interface design**, not a universal implementation across all drivers. Meaning:

- `Applied`: command confirmed successful under published guarantees.
- `Conflict`: business condition or revision mismatch; do not automatically retry the same payload.
- `AlreadyApplied`: same operation ID was already processed; return the appropriate outcome per contract.
- `UnknownOutcome`: response lost or commit state unclear; look up/deduplicate before deciding to retry.

Do not assume every datastore returns `actualRevision` on a failed CAS command. An adapter may need to re-read or return a conflict code without the revision. Likewise, `UnknownOutcome` does not mean “database failed and did not write”; it represents **lack of evidence of the outcome**.

A service can map these to HTTP:

| Outcome | Response Guidance |
|---|---|
| Applied | 200/204 or response containing the new revision |
| Conflict | 409, with safe details so the user can reload |
| AlreadyApplied | Return the original request's response per idempotency policy |
| UnknownOutcome | Processing/uncertain status or classified retryable error; instruct checking operation ID |

Never leak raw driver exceptions, internal topology, or database lock details in HTTP responses. Logs should contain operation IDs, error codes, and logical dependency names while avoiding credentials or sensitive payloads.

## 13. Deliberate Conflict Testing

Unit tests with mock repositories verify Java branching on `Conflict`, yet **never verify** real database atomicity or conflict semantics. Use integration tests against real backends/drivers (e.g., Testcontainers when suitable) and create controlled contention.

| Test Scenario | What Must Be Proven |
|---|---|
| Two concurrent requests decrement `available = 1` in MongoDB | At most one `available >= 1` update succeeds; count stays non-negative |
| Two writers use the same `expectedRevision = 7` | Both are never accepted as two edits to revision 7 |
| Timeout after MongoDB processed `$inc` | Retry does not decrement twice when business contract requires idempotency |
| Redis script checking inventory | Never returns success twice when only one unit remains |
| Redis `WATCH` interrupted by concurrent key write | Transaction aborts and caller classifies it accurately |
| Redis lock expires while worker is paused | Stale worker cannot write after new lock owner if invariant requires fencing |
| Two regular Cassandra writes with differing timestamps | Winning value follows timestamp, not response order |
| Cassandra LWT with two requests on same revision | Only one conditional transition applies |
| Cassandra LWT times out yet actually committed | Retry/status lookup avoids duplicate side effects |
| Two Neo4j transactions creating User with same ID | Constraint prevents duplicate nodes by ID |
| Two requests creating relationships or editing properties | Prevents duplicates/lost updates violating policy; check locks, constraints, revisions |
| Event revision 11 arrives before revision 10 | Projection does not regress when receiving older event |
| Consumer processes one event twice | Does not double business effects |
| Broker disconnects after source commit | Outbox retains event to republish; reconciliation heals lagged projection |

### 13.1. Typical Contention Test

Suppose 100 threads concurrently call `reserveOne(productId)` for a product with `available = 7`. Expectation:

```text
Initial available = 7
Concurrent reservation requests = 100

Applied = 7
Rejected by condition = 93
Final available = 0
```

Preconditions: each request executes **once** with no transport timeout retries; this baseline test measures only conditional-update atomicity. When adding retries, include operation IDs and assert single business-level execution.

Run tests across multiple rounds, varying connection counts and latencies, while interleaving concurrent writes/deletes. A single passing local run proves nothing about failovers, replica lag, or network partitions. In controlled test environments, inject network faults, restart nodes, add latency, and verify invariants and recovery.

### 13.2. Testing Reconciliation Policies After Receiving Stale Copies

Design a sequence:

```text
Source aggregate revision = 20
Projection revision = 18

Consumer receives event revision 20: projection becomes 20.
Consumer receives event revision 19 late: projection stays 20.
Consumer receives event revision 20 again: no duplicate effect.
Consumer receives event revision 21: projection becomes 21.
```

For full-snapshot events, skipping revision 19 can be valid. For delta events such as `increment quantity by 1`, skipping step 19 produces wrong totals; tests must detect this and require replay/rebuild. **Never apply a generic revision rule to both snapshots and deltas without defining semantics.**

### 13.3. Production Observability Criteria

Meaningful metrics:

- CAS failure rate, per-aggregate conflicts, p95/p99 latency of conditional operations.
- Retry counts and causes; rate of timeouts with indeterminate outcomes.
- Deduplicated requests; idempotency keys colliding with different payloads.
- Replication lag and revision gap between canonical source and projections.
- Cassandra LWT contention/latency, timeouts, tombstones, and consistency-level failures.
- Redis hot keys, script latency, lock lease expirations, and replayable commands.
- Neo4j transient transaction errors, uniqueness violations, lock waits/deadlocks, and retries.
- Late/out-of-order events, sequence gaps, DLQs, and reconciliation repairs.

Do not log full financial payloads or personal data merely to debug conflicts. Use internal IDs, logical dependencies, revisions, error codes, and trace/correlation IDs under security policies.

## 14. Common Mistakes

| Mistake | Why Is It Wrong? | Fix |
|---|---|---|
| Believing “MongoDB atomic” means read–modify–save is safe | Operation-level atomicity does not protect intents built on stale reads | Conditional updates, revisions, unique indexes, transactions as needed |
| Using `$inc` and retrying infinitely after timeouts | Operation may already have succeeded and repeated | Operation IDs, idempotency, status verification |
| Treating Redis `SET NX` locks as multi-store transactions | Locks expire and stale workers still write; lacks target enforcement | CAS/transactions at source, fencing when required |
| Using Redis `WATCH` while switching connections between commands | Watch state is no longer tied to the intended transaction | Pin connection and inspect transaction result |
| Thinking Cassandra QUORUM catches all lost updates | CL does not replace CAS or business rules | LWT or suitable data/operation design |
| Thinking Cassandra “last” means last arriving request | Reconciliation relies primarily on cell timestamps | Manage timestamps, clock skew, conditional writes |
| Using LWT for every write | Adds unnecessary coordination cost and contention | Reserve for invariants truly needing conditions |
| Using Neo4j MERGE without constraints | May not enforce uniqueness under concurrency | Unique constraints, transactions/locking, concurrency tests |
| Retrying managed transaction callbacks with external side effects | Can send emails, publish events, or charge twice | Keep callbacks transaction-safe; use separate outbox/events |
| Treating later-arriving events as newer versions | Events can lag or arrive out of order | Per-aggregate revisions and conditional application |
| Assuming outbox gives exactly-once everywhere | Consumers can redeliver; projections lag | Idempotent consumers, sequencing, reconciliation |
| Using `schemaVersion` as OCC revision | Structural version does not reflect every write | Separate `schemaVersion` from `revision` |
| Checking only that final value matches expectation | Two bad effects can overwrite to the same final number | Verify accepted command counts, state history, and invariants |

## 15. Exercises and Self-Check Questions

### Exercise 1 — MongoDB and Redis: Two Reservation Requests

A product has `available = 1`; the ordering API uses MongoDB as inventory source and Redis caches display quantity. Two concurrent requests `R1` and `R2` arrive.

1. Draw a timeline if both read quantity and `save` the new number.
2. Write a MongoDB update filtering `available >= 1`; explain how to check `matchedCount`.
3. If R1's response is lost, design an operation ID mechanism so R1 retries without decrementing twice.
4. How is Redis cache refreshed after MongoDB commits? If the cache invalidation event is lost, how does the system recover?
5. If Redis is also used as a lock, describe the scenario where the lock expires and R1 still writes late, plus the authoritative-source defense.

### Exercise 2 — Cassandra: Timestamps and CAS

Table `order_state(order_id PRIMARY KEY, status, revision)` starts at `PENDING, revision = 3`. Two workers attempt transitions to `APPROVED` and `CANCELLED`.

1. If both use regular updates, explain why LWW does not guarantee a valid transition.
2. Write two `UPDATE ... IF revision = 3` statements and handle `[applied]`.
3. Explain why an LWT timeout does not allow concluding the command never ran.
4. If all writes use `LOCAL_QUORUM`, can we drop LWT while still enforcing “only one transition from revision 3”?
5. Propose metrics to detect contention and performance degradation when workers hit one hot partition.

### Exercise 3 — Neo4j: Unique Relationships and Property Conflicts

An app has `User` nodes, `FOLLOWS` relationships, and a `displayName` property.

1. Create a uniqueness constraint for User ID.
2. Contrast `CREATE` vs. `MERGE` when two requests concurrently create a relationship; explain why suitable transactions/constraints are still needed.
3. Describe how to guard two concurrent edits to `displayName` starting from revision 5.
4. Explain why events must not be published inside a retryable managed transaction callback.
5. Design concurrency and failover tests to ensure the graph neither duplicates nor loses data.

### Exercise 4 — Cross-Store Synchronization

Suppose product `p-42` is at revision 12 in MongoDB while Redis cache is at revision 10; event revision 12 arrives before event 11.

1. For **full-snapshot events**, define the revision application rule and draw the timeline.
2. For **delta events**, explain why applying only revision 12 can be wrong and design gap detection.
3. Propose outbox + idempotent consumer + reconciliation for a 10-minute publisher outage.
4. If a product is deleted while caches carry TTLs, define a tombstone/invalidation event and how to prevent old events from recreating deleted cache entries.
5. Describe how to choose the authoritative source when both MongoDB and Neo4j hold product information serving different queries.

### Self-Check Questions

1. How does a lost update differ from a stale read and a duplicate effect?
2. Does MongoDB guarantee `find → compute → save` never loses updates solely from document-level update atomicity?
3. Why can Redis atomic `INCR` still increment twice when a request is retried?
4. How do `WATCH` and `MULTI/EXEC` differ from rollback-capable SQL transactions?
5. Why is a Redis lock TTL insufficient to protect against a long-paused writer?
6. What primarily decides “last” in Cassandra LWW? Why is clock skew dangerous?
7. When should Cassandra LWT be used instead of regular writes?
8. Why does Neo4j `MERGE` not completely replace constraints and concurrency testing?
9. How do retried managed transaction callbacks affect external side effects?
10. Which part of dual-write does an outbox solve, and why are idempotent consumers still needed?
11. Why must event revision 11 arriving after revision 12 not regress a projection?
12. When must every event be processed in order rather than keeping only the highest snapshot revision?
13. Why must `UnknownOutcome` after a timeout differ from `Conflict` on a revision mismatch?
14. Which data types suit LWW, and which must be protected by state transitions or CAS?

**Key takeaway:** Each NoSQL store has **its own atomicity unit, replication mechanics, reconciliation policy, and transaction limits**. MongoDB supports conditional updates and versioning; Redis offers atomic commands/scripts and optimistic transactions; Cassandra reconciles normal writes primarily by timestamp and uses LWT for conditionals; Neo4j combines graph transactions with constraints/locks. For Java applications, separate technical conflicts from business conflicts, define reject/merge/retry policies upfront, build idempotency for timeouts, and combine outbox with reconciliation for cross-store copies. **Never treat a “final” stored value as proof that all business operations executed accurately.**
