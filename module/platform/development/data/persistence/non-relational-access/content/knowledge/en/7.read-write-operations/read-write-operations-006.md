# Atomic Operations: Incrementing Counters, Adding Elements, and Conditional Writes

## 1. The Problem to Solve

Suppose two Java requests simultaneously increment a product's view count. If each request reads the current value `10`, adds `1` in memory, and writes back `11`, the final value is `11` instead of `12`. This is a **lost update**: both requests complete, yet one update was overwritten. The same problem arises when two users concurrently edit an order, add tags to a set, or create a resource under the same key.

An **atomic operation** ensures a single change or group of changes executes as a single unit within the **guarantee boundary defined by the datastore**. For operations such as incrementing numbers, adding elements, and conditional writes, the goal is usually to push the check and the mutation **into the same operation at the store**, eliminating the gap between reading and writing.

This lesson belongs to the **Read-Write Operations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. We examine Java applications accessing **document, key–value, wide-column, and graph** models—corresponding to MongoDB, Redis, Cassandra, and Neo4j. The main focus is understanding **command semantics**, driver/repository usage, consistency and transaction boundaries, and deciding retry, error-handling, and scaling strategies.

After this lesson, you will be able to:

- Recognize when a `read → calculate → write` sequence causes race conditions.
- Use the right **increment**, **add-to-collection**, **compare-and-set (CAS)**, and **insert-if-absent** primitives in each store.
- Distinguish **atomicity**, **isolation**, **durability**, **idempotency**, and **replica consistency**.
- Interpret results of conditional operations to distinguish success, conflict, and errors.
- Design Java write paths safe against contention, timeouts, retries, and duplicate events.

## 2. "Atomic" Always Has a Boundary

### 2.1. Distinguishing Guarantees

| Concept | Question to answer | Example |
|---|---|---|
| **Atomicity** | Within what boundary is the set of changes applied as a single unit? | Incrementing a field on a single MongoDB document |
| **Isolation** | How can two concurrent operations observe each other's state? | Conditional write using version when multiple users edit an order |
| **Durability** | Once the server acknowledges, which failure classes does the data survive? | Configured write concern/replication/persistence |
| **Consistency** | When reading after a write from which node/replica, under what guarantee is the new result visible? | Cassandra consistency level or MongoDB read concern |
| **Idempotency** | Does executing the same request multiple times produce additional effects? | Adding a member to a Set vs. incrementing a counter |

A statement like "Redis is atomic" is insufficient to claim **two databases updated together**, **data is durably persisted**, or **clients cannot observe stale data**. You must state the exact command, the key/document/partition/transaction it acts on, and how the application reads the result back.

### 2.2. The Read-Modify-Write Race Condition

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: GET counter
    DB-->>A: 10
    B->>DB: GET counter
    DB-->>B: 10
    A->>DB: SET counter = 11
    B->>DB: SET counter = 11
    Note over DB: Result is 11; one increment is lost
~~~

Instead of computing the new value in Java, send an **increment command to the store** when the technology supports it:

~~~text
Request A: INCREMENT counter by 1
Request B: INCREMENT counter by 1
Result: 12 (provided both increments are actually applied once)
~~~

The parenthetical condition is critical. If Request A times out and the application **retries an increment the server already executed**, the value can increment twice. Atomicity alone does not solve duplicate command delivery.

## 3. Three Operation Groups Requiring the Right Primitive

### 3.1. Incrementing or Decrementing Numbers

Examples: view counts, quantities, event counters.

- **Wrong under contention:** `getCount() → count + 1 → save(count)` without locking or conditions.
- **Appropriate:** native increment/decrement, or version-based conditional updates when paired with business invariants.
- **Clarify upfront:** Is double-counting acceptable if a message is redelivered? Can the count go negative? Is immediate read-after-write accuracy needed, or are approximate metrics acceptable?

View counters may tolerate approximate statistics; inventory deduction or balance updates typically require stricter business conditions.

### 3.2. Adding Elements

Examples: adding tags, adding users to permission sets, adding line items.

- **List:** allows duplicates; typically preserves ordering.
- **Set:** deduplicated semantics; adding the same value repeatedly leaves state unchanged after the first addition.
- **Graph relationship:** adding an edge governed by source–target identity and relationship type rules.

"Adding an element is atomic" does not mean **all invariants are protected**, such as a cap of 10 members or permission to add members. If you must check count before adding, look for a conditional command or transaction covering **both the check and the mutation**.

### 3.3. Conditional Writes

Common patterns:

| Pattern | Condition | Meaning |
|---|---|---|
| **Insert-if-absent** | Key/record does not exist yet | Create exactly one resource per unique key |
| **Version-based CAS** | Current version equals version read by client | Prevent overwriting someone else's change |
| **Conditional state transition** | Current state is `PENDING` | Transition to `PAID` only when rules allow |
| **Add-if-not-present** | Element not yet in Set | Preserve uniqueness within operation scope |
| **Conditional decrement** | Remaining quantity sufficient to deduct | Avoid overselling inventory under chosen model |

Do not equate `upsert` with `insert-if-absent`. Upsert can update an existing record; creating strictly once requires a **unique key/constraint and matching condition**.

## 4. MongoDB: Atomic Mutations Within a Single Document

MongoDB supports updating a document via operators like `$inc`, `$addToSet`, `$push`, `$set`, and filter conditions. A single-document update is atomic within that document. **Two different documents—or one MongoDB document and Redis—are not automatically combined into one transaction.**

### 4.1. `$inc`: Incrementing Views

~~~javascript
db.product_stats.updateOne(
  { _id: "product-42" },
  { $inc: { viewCount: 1 } },
  { upsert: true }
)
~~~

Here MongoDB performs the increment server-side. If a new document is created, `viewCount` receives the incremented value starting from an absent field per `$inc` semantics; if the existing field is `null` or a non-numeric type, the command may error. There is no need to read the count into Java before writing.

With the MongoDB Java Sync Driver:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.inc;

final class MongoViewCounter {
    private final MongoCollection<Document> counters;

    MongoViewCounter(MongoDatabase database) {
        this.counters = database.getCollection("product_stats");
    }

    void addView(String productId) {
        UpdateResult result = counters.updateOne(
            eq("_id", productId),
            inc("viewCount", 1L),
            new UpdateOptions().upsert(true)
        );
        // result exposes matchedCount, modifiedCount, upsertedId.
        // Do not use modifiedCount to prove request idempotency.
    }
}
~~~

`_id` is guaranteed unique within the collection by MongoDB. In deployment, clients/drivers are typically shared via dependency injection. Increment commands remain **non-idempotent**: if the client misses the acknowledgment, retrying can increment twice.

### 4.2. `$addToSet` and `$push`: Different Semantics

~~~javascript
// Add "vip" if this value is not yet in the array.
db.customers.updateOne(
  { _id: "C-71" },
  { $addToSet: { tags: "vip" } }
)

// Append element to end of array, even if an identical element exists.
db.customers.updateOne(
  { _id: "C-71" },
  { $push: { activityIds: "evt-201" } }
)
~~~

`$addToSet` compares **element values** using MongoDB BSON semantics; for subdocuments, two elements sharing a business ID but differing in another field are not considered equal. If uniqueness by `lineId` is needed, design a separate key or suitable conditional update rather than assuming `$addToSet` inspects a single subfield.

`$push` allows duplicates, fitting ordered histories or lists with separate rules. To cap list length, MongoDB supports modifiers such as `$each` and `$slice` in appropriate contexts; however, avoid using an unbounded array for event logs.

### 4.3. Version-Based Compare-and-Set

Suppose order `O-1024` has `version = 7`. Two clients edit the status concurrently. Only the first client matching version 7 succeeds:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean changeStatus(
        String orderId, long expectedVersion, String nextStatus
    ) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", orderId),
                eq("version", expectedVersion)
            ),
            combine(
                set("status", nextStatus),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
~~~

Returning `false` can mean either **order not found** or **version no longer matches**. If the API must distinguish 404 from 409, it can re-read the source and decide at the application layer; since state can change between the two operations, error codes must reflect the business contract. Every authoritative write path touching status must honor the version mechanism and validate transitions.

For an invariant like "deduct stock only if enough remains", put the condition into the filter and decrement in the same command:

~~~javascript
db.inventory.updateOne(
  { _id: "sku-42", available: { $gte: 2 } },
  { $inc: { available: -2 } }
)
~~~

Consider `available >= 0` enforced by this command only if **every related decrement/increment path** enforces matching invariants and no replacement write bypasses the condition. Ordering across multiple SKUs may require transactions or dedicated reservation/recovery designs.

### 4.4. When Must You Use MongoDB Transactions?

When a single business command must mutate **multiple documents** atomically, evaluate MongoDB transactions under a supported topology and configuration, managing sessions and retry semantics carefully. Transactions carry overhead and do not automatically wrap Redis, Cassandra, or Neo4j commands into a shared transaction. For emitting events after commit, a common pattern is the **transactional outbox** in the same store.

## 5. Redis: Atomic Single Commands and Key Conditions

Redis offers many commands directly matching these behaviors. Within a single Redis instance, Redis's execution model makes each individual command atomic per command semantics; in a cluster, key placement and multi-key constraints must be accounted for separately. **Command-execution atomicity does not mean data is durably replicated across all replicas.**

### 5.1. `INCR`, `INCRBY`, `DECRBY`

~~~text
INCR page:42:views
INCRBY inventory:sku-42:reserved 3
DECRBY inventory:sku-42:available 2
~~~

`INCR` initializes a missing key to `0` before incrementing. It returns the new value; if the existing value is not a valid integer or overflows supported bounds, Redis returns an error. These commands remain **non-idempotent** if resent.

Important: `DECRBY` does not check "deduct only if sufficient". To keep inventory non-negative, use a conditional operation/transaction, or let another authoritative datastore execute the reservation.

### 5.2. `SADD`, `HSETNX`, `SET NX`

~~~text
# Set keeps unique members.
SADD user:C-71:tags vip

# Add field to Hash only if the field does not exist.
HSETNX customer:C-71:flags verified 1

# Create key only if absent; set 60-second lifetime.
SET request-lock:resource-42 token-123 NX EX 60
~~~

`SADD` returns the count of **newly added** members. Adding an existing member leaves state unchanged, unlike `LPUSH`, which can insert duplicates. `HSETNX` writes a hash field only if absent; `SET NX` writes a key only if the key does not exist.

**Note:** `SET ... NX EX` creates a conditional key with a TTL. If used as a distributed lock, design an ownership token and token-verified release; plain `DEL` could delete a lock newly acquired by another client after expiration. This locking pattern also does not guarantee all business invariants across network failures/timeouts.

Example in Java Lettuce, assuming the connection is managed externally:

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

final class RedisAtomicCommands {
    private final RedisCommands<String, String> redis;

    RedisAtomicCommands(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    long incrementViews(String productId) {
        return redis.incr("product:" + productId + ":views");
    }

    boolean addTag(String userId, String tag) {
        return redis.sadd("user:" + userId + ":tags", tag) == 1L;
    }

    boolean claimTemporaryKey(String commandId) {
        String response = redis.set(
            "idem:" + commandId,
            "1",
            SetArgs.Builder.nx().ex(3600)
        );
        return "OK".equals(response);
    }
}
~~~

An idempotency pitfall to watch: **claiming a key** in Redis and then updating an order in MongoDB are still **two operations across two stores**. If the application crashes after claiming but before writing the order, a retry gets rejected even though the business action never completed. For critical flows, persist idempotency state in the primary store's transaction or design an explicit recovery protocol.

### 5.3. Multiple Steps on One Key: Use Appropriate Scripts or Transactions

To transition status only when `version` matches inside the same Redis Hash, a short Lua script can be used:

~~~lua
-- KEYS[1]: order hash; ARGV[1]: expectedVersion
-- ARGV[2]: newVersion; ARGV[3]: newStatus
local version = redis.call('HGET', KEYS[1], 'version')
if version ~= ARGV[1] then
    return 0
end
redis.call('HSET', KEYS[1],
    'version', ARGV[2],
    'status', ARGV[3])
return 1
~~~

Scripts execute with Redis's atomic execution semantics on a single Redis server, so no other client command interleaves between check and update. However:

- Scripts must be **short and resource-bounded**; long-running scripts block other commands.
- Validate `newVersion` (e.g., strictly equal to `expectedVersion + 1`) in business logic or inside the script so arbitrary versions are not accepted.
- In Redis Cluster, keys accessed by the script must satisfy cluster hash-slot/cross-slot constraints.
- Scripts do not combine Redis updates with MongoDB/Cassandra/Neo4j transactions.
- `WATCH` + `MULTI`/`EXEC` is an alternative for conditional updates; the application must handle aborted transactions when watched keys change.

**Never label a script "exactly-once".** If a client times out after server execution, re-running a non-idempotent script can still cause side effects. In the version-CAS example, re-running with the stale expectedVersion is rejected, yet the client must read state to distinguish a conflict from another client vs. its own earlier success.

## 6. Cassandra: Counters, Collections, and Lightweight Transactions

Cassandra prioritizes data modeling around partition keys and known queries. The primitives below solve **different classes of problems**; do not treat `counter`, collection updates, and LWT as providing identical guarantees.

### 6.1. Counter Columns: Increment Without Reading First

~~~sql
CREATE TABLE page_views (
    page_id text PRIMARY KEY,
    views counter
);

UPDATE page_views
SET views = views + 1
WHERE page_id = 'product-42';
~~~

`counter` is a specialized column type for adding/subtracting counts; tables with counters cannot mix counters with regular non-key data columns. Counters do not share the same write, delete, TTL, or conditional capabilities as regular columns. **You cannot use standard LWT/CAS on counter columns** to enforce complex business invariants.

Counter updates are **non-idempotent**. If Cassandra applies the increment and the connection fails before the client receives the response, a retry can increment again. When exact once-per-event counting is required, consider storing event IDs with conditional writes in a suitable model and deriving statistics from controlled events rather than relying solely on auto-retried counters.

### 6.2. Adding Elements to CQL Sets or Maps

~~~sql
CREATE TABLE user_labels (
    user_id uuid PRIMARY KEY,
    labels set<text>,
    attributes map<text, text>
);

-- Assumes user_id is a valid UUID passed as a bind parameter.
UPDATE user_labels
SET labels = labels + {'vip'}
WHERE user_id = ?;

UPDATE user_labels
SET attributes['theme'] = 'dark'
WHERE user_id = ?;
~~~

These commands express CQL collection updates. Sets deduplicate **by element value**, though that does not mean combining an update with an external check is atomic as desired. Cassandra collections fit **small/bounded** sets, not unbounded event logs; large collections pressure partitions, reads/writes, tombstones, and compaction.

For time-ordered histories, model **individual rows** with partition/clustering keys serving the query rather than appending every event into a `list`.

### 6.3. Lightweight Transactions (LWT) for Conditional Writes

Cassandra supports conditional statements such as `IF NOT EXISTS` or `IF version = ...`, commonly called **lightweight transactions**. These operations use consensus coordination, incurring more round-trips and resources than normal writes.

~~~sql
CREATE TABLE orders (
    order_id text PRIMARY KEY,
    version bigint,
    status text
);

INSERT INTO orders (order_id, version, status)
VALUES ('O-1024', 1, 'PENDING')
IF NOT EXISTS;

UPDATE orders
SET status = 'PAID', version = 2
WHERE order_id = 'O-1024'
IF version = 1;
~~~

LWT responses carry an **applied** status; callers must inspect it rather than assuming "execute did not throw" means the condition succeeded.

Java Driver 4.x example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement change;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.change = session.prepare(
            "UPDATE orders SET status=?, version=? " +
            "WHERE order_id=? IF version=?"
        );
    }

    boolean changeStatus(
        String orderId, long expectedVersion, String nextStatus
    ) {
        Row result = session.execute(
            change.bind(
                nextStatus, expectedVersion + 1,
                orderId, expectedVersion
            )
        ).one();
        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
~~~

This example assumes keyspace and schema exist, the driver is configured with appropriate consistency/serial consistency, and all version-mutating commands follow the same convention. LWT resolves contention on the stated condition; it **does not turn Cassandra into an arbitrary multi-partition or multi-database ACID transaction engine**.

Under heavy contention on the same partition/key, LWT can create bottlenecks. Measure p95/p99 latency and **not applied** rates instead of enabling LWT on every write "just to be safe".

## 7. Neo4j: Incrementing Properties, Adding Relationships, and Transactional Writes

In Neo4j, the data units are **nodes, relationships, and properties**. Mutations execute inside a **Neo4j transaction**; the engine supports constraints/indexes to enforce entity identity. A notable distinction is that "adding an element" frequently means **creating a relationship** rather than appending a string to an array.

### 7.1. Incrementing a Node Property

~~~cypher
MATCH (p:Product {id: $productId})
SET p.views = coalesce(p.views, 0) + 1
RETURN p.views AS newViews;
~~~

This syntax updates the property value. However, when concurrent transactions execute **read property, compute, then write**, you must understand when Neo4j acquires a write lock and whether the read occurred prior to locking. **Do not assume an additive expression in `SET` automatically eliminates all lost updates under high contention.** For counters requiring strict accuracy, choose an appropriate locking/transaction strategy—possibly forcing a write lock before reading—or model events with unique IDs and aggregate per required semantics. Test concurrency against your actual Neo4j version and query plan.

### 7.2. `MERGE` to Create Relationships by Pattern

~~~cypher
MATCH (u:User {id: $userId})
MATCH (t:Tag {name: $tagName})
MERGE (u)-[:HAS_TAG]->(t)
RETURN u.id AS userId, t.name AS tagName;
~~~

`MERGE` matches or creates the specified relationship pattern and is commonly used to **avoid duplicating the same pattern**. Yet under high concurrency, **define schema constraints for node identities**, verify how transactions lock/evaluate patterns, and precisely specify desired relationship uniqueness. `MERGE` does not replace multi-attribute uniqueness constraints or prevent every race when concurrent transactions create both nodes and relationships.

Example business-key constraints:

~~~cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

CREATE CONSTRAINT tag_name_unique IF NOT EXISTS
FOR (t:Tag) REQUIRE t.name IS UNIQUE;
~~~

Constraints belong in migrations/schema setup, not per-request execution. If `User` or `Tag` does not exist yet, the `MATCH` above creates no relationship; the application must decide whether to create missing nodes or return 404.

### 7.3. Neo4j Transactions and Retries

With the Java Neo4j Driver, managed transactions execute a group of commands within the database scope while benefiting from driver retries on **selected recoverable errors**:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class GraphTagWriter {
    private final Driver driver;

    GraphTagWriter(Driver driver) {
        this.driver = driver;
    }

    boolean attachTag(String userId, String tagName) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (u:User {id: $userId}) " +
                    "MATCH (t:Tag {name: $tagName}) " +
                    "MERGE (u)-[:HAS_TAG]->(t) " +
                    "RETURN u.id AS id",
                    Values.parameters(
                        "userId", userId,
                        "tagName", tagName
                    )
                );
                return result.hasNext();
            });
        }
    }
}
~~~

The snippet uses the modern `executeWrite` API; confirm your exact driver version when integrating. Transaction callbacks can be re-executed on retryable errors. **Do not place external side effects (sending emails, transferring money, publishing messages directly) inside the callback** unless idempotent, as retried callbacks can repeat those effects.

## 8. Quick Comparison Across Storage Models

| Business Intent | MongoDB (document) | Redis (key–value) | Cassandra (wide-column) | Neo4j (graph) |
|---|---|---|---|---|
| Increment number | `$inc` on single document | `INCR`/`INCRBY` | Counter column `views = views + 1` | Property update inside transaction with locking strategy under contention |
| Add unique value | `$addToSet` on array | `SADD` | Add to bounded `set<...>` | `MERGE` relationship by pattern with identity constraints |
| Add potentially duplicate value | `$push` | `LPUSH`/`RPUSH` | CQL List when suitable, usually not for unbounded data | Create node/relationship with distinct identity |
| Write if absent | Unique index + insert, or appropriate filter/upsert | `SET NX`, `HSETNX` | `INSERT ... IF NOT EXISTS` | Constraints and model-aligned `MERGE`/transaction |
| Write by expected version | `version` filter + single-document update | Script or `WATCH`/`MULTI` in valid scope | `UPDATE ... IF version = ...` (LWT) | Transaction with appropriate lock/version check |
| Common atomic scope | Single document; multi-document transaction when configured | Single command; script/transaction within Redis limits | Per operation/partition/LWT semantics | Transaction within Neo4j database |

This is an **API mapping**, not a guarantee that all four products share identical consistency or performance. When porting an adapter across stores, re-verify every invariant, error outcome, and retry behavior.

## 9. Java Design: Ports Express Intent, Adapters Choose Primitives

Do not let controllers execute `find → mutate field → save` when invariants depend on write contention. Ports should express **business intent** and explicit outcomes:

~~~java
import java.util.Optional;

record OrderSnapshot(String orderId, String status, long version) {}

enum ConditionalWriteResult {
    APPLIED, CONFLICT, NOT_FOUND
}

interface OrderStore {
    Optional<OrderSnapshot> findById(String orderId);

    ConditionalWriteResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}

interface UserTags {
    // true if the member was newly added; false if already present.
    boolean addTag(String userId, String tag);
}

interface ViewCounter {
    // Events may arrive twice; a dedicated contract is needed for exactly-once.
    void increment(String productId);
}
~~~

`APPLIED` indicates the conditional command was confirmed by the database, `CONFLICT` means the condition/version was not met, and `NOT_FOUND` must be determined appropriately. For instance, MongoDB returns `matchedCount=0` for both missing documents and conflicts; the adapter or application must distinguish them if the API requires it. Do not mutate a domain object in Java and expect a generic repository to infer version preconditions automatically.

### 9.1. Semantic Error Mapping

| Adapter result | Meaning for use case | Possible API response |
|---|---|---|
| Conditional update succeeded | Change confirmed per write policy | 200/204 and new version |
| Record absent | Target entity does not exist | 404 |
| Version/state mismatch | Already modified or ineligible | 409/412 per contract |
| Timeout/connection loss | Uncertain whether write was applied | Report indeterminate state, look up by command ID if available |
| Invalid type or out of bounds | Fails data rules | Business or data error depending on source |
| Store overloaded | Cannot serve load | 429/503 or throttling per policy |

Error mapping must separate **unmet preconditions** from **access failures**; returning `false` for all exceptions turns network failures into "data conflict" and hides incidents.

## 10. Atomicity Does Not Guarantee Idempotency

### 10.1. When a Command Succeeds but the Client Times Out

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Database
    API->>DB: INCR counter
    DB->>DB: counter 20 -> 21
    DB--xAPI: Response lost / timeout
    Note over API: Client does not know if command applied
    API->>DB: Retry INCR counter
    DB->>DB: counter 21 -> 22
    DB-->>API: 22
~~~

Both `INCR` commands are atomic; yet the original business event was counted **twice**. You must separate:

- **Atomicity:** individual commands never execute partially within their guaranteed boundary.
- **Idempotency:** receiving the same command/event ID multiple times produces only the allowed business effect.
- **Delivery semantics:** messages may be delivered at-least-once or duplicated; network timeouts can hide outcomes.

### 10.2. Choosing Idempotency by Business Case

| Case | Approach |
|---|---|
| Adding tag to Set | `SADD`/`$addToSet` works if identical values are naturally deduplicated |
| Writing status by version | CAS prevents rewriting with stale expectedVersion; still must distinguish "already applied" from "modified by someone else" |
| Creating order with request ID | Use unique key or idempotency table/collection bound to source transaction |
| Charging or ledger posting | Command ID and authoritative system guarantee once-only processing per business rules |
| Recording event log | Unique event ID; insert-if-absent/dedup before cumulative aggregation |

In MongoDB, you can store the command ID with a unique index inside the **same source transaction** alongside the business mutation and outbox when needed. In Cassandra, `IF NOT EXISTS` on an event ID prevents duplicate row creation, yet updating a counter in a separate partition is not automatically wrapped in an ACID transaction. In Redis, a script can combine deduplication + mutation **within Redis's scope** if key placement rules allow. In Neo4j, use constraints and transactions covering related nodes/relationships.

Never treat a "timeout error" as proof of "not written" and retry endlessly.

## 11. When Operations Span Multiple Objects or Multiple Stores

A business flow like "place order, deduct stock, log event, refresh cache" typically spans more than one document/key/partition. Systems must define an **authoritative source** and coordination strategy.

~~~mermaid
flowchart LR
    A["Java application: place order"] --> B["Authoritative source"]
    B --> C["Commit change + outbox in same transaction scope"]
    C --> D["Relay / event broker"]
    D --> E["Redis cache / read model"]
    D --> F["Cassandra timeline"]
    D --> G["Neo4j projection"]
~~~

When the primary store and outbox share a suitable transaction, the application never loses the **intent to emit an event** after source commit. Consumers must handle duplicate messages, out-of-order delivery, and network failures; projections usually **catch up asynchronously** and must not be assumed to have immediate consistency like the source.

Key architectural options:

1. **Single source, single transaction:** whenever all invariants can live within one database/transaction boundary, prefer this direct and clear approach.
2. **Outbox + asynchronous sync:** when secondary copies serve reads only and tolerate lag; monitor lag and reconcile.
3. **Saga/compensation:** when independent owning services must coordinate, design explicit steps and compensating actions per business rules.
4. **Avoid uncontrolled dual writes:** calling MongoDB then Redis in one method does not create cross-system atomicity.

Do not treat distributed locks as an automatic replacement for source constraints: locks can expire, clients can crash, and fencing/token mechanisms still must be designed; the source datastore must protect invariants even when callers misbehave.

## 12. Performance, Indexes, and Contention with Atomic Operations

Atomicity is a **correctness** criterion, yet every option carries a cost.

| Factor | What to measure or design |
|---|---|
| **Hot key/document/partition** | Many requests incrementing the same key create contention, queuing, or throughput limits |
| **Indexes and CAS conditions** | Does the access path use appropriate keys/indexes? MongoDB filters on `_id` + `version` warrant checking execution plans |
| **LWT contention** | Cassandra `[applied]=false` rate, latency, round-trips, and retries |
| **Redis script duration** | Long scripts add latency to other commands on that node; monitor slowlog/latency |
| **Neo4j lock waits/deadlocks** | Multi-node/edge transactions need consistent lock ordering when appropriate |
| **Write amplification** | Index updates, replication, outbox, and projections increase write work |
| **Connection pool and timeouts** | Requests waiting on pools inflate p99 even when server commands are fast |

**Counter sharding example:** if a single view-count key receives too many updates, distribute increments across multiple buckets and sum on read. This trades simplicity and strict freshness for throughput; aggregation and duplicate-event handling must be specified. Do not apply it to financial balances or inventory requiring immediate invariant checks without proving correctness.

For conditional writes, **conflict retries** need bounds and a resolution policy: read fresh state, re-evaluate business rules, and retry with the new version if valid. Blindly retrying with a stale version only wastes load.

## 13. Observability and Concurrency Testing

### 13.1. Metrics to Track

- **Completion latency p50/p95/p99** for increments, adds, and conditional updates at repository/API boundaries.
- **Unapplied conditional write rate** due to version/state mismatch.
- **Timeouts, retries, duplicate commands/events, unknown outcomes**, and unconfirmed requests.
- **Lock waits/transaction retries/deadlocks**, pool acquisition times, and queue depth.
- **Growth of records or elements** inside arrays, sets, partitions, and graphs.
- **Drift between authoritative source and read models** when syncing across stores.

For metric tags, use only bounded values like `operation`, `database`, and `outcome`; never attach `orderId`, `userId`, or dynamic keys as tags due to high cardinality and data-exposure risks.

### 13.2. Valuable Test Scenarios

A thorough test suite does more than call a command once and check the value:

1. **Two concurrent writers:** both read version 5; only one conditional update applies if the invariant requires CAS.
2. **100 writers incrementing a counter:** when every command is sent once and acknowledged, the final count reflects all increments within guaranteed scope; also test timeouts for unknown outcomes.
3. **Duplicate additions:** two requests add the same tag; Set holds one member; List holds two if designed that way.
4. **Failing preconditions:** insufficient inventory or wrong status leaves the record unchanged.
5. **Lost response:** server wrote but response was lost; application must not assume the write failed.
6. **Partial cross-store failure:** source commits while cache/broker fails; detection, resync, and recovery must work.
7. **Hot-key load:** measure p99, contention, and sustained capacity; verify throttling under overload.

Tests must match production consistency/write concern, topology, and driver settings; single-node test outcomes do not automatically cover cluster failover behavior.

## 14. Practice Exercises

**Context:** A Java application manages orders and a loyalty points program. MongoDB holds authoritative orders and inventory, Redis holds membership tags and a view cache, Cassandra stores activity history, and Neo4j models user–product relationships. During peak hours, high concurrency and occasional timeouts occur.

Solve the following:

1. Two users concurrently buy a SKU with `available=1`, each ordering 1. Write the MongoDB operation that deducts only if stock suffices; show how to detect the rejected request.
2. Two clients read an order at `version=12` and update `status`. Write the CAS filter/update and describe outcomes when one succeeds.
3. Use Redis `SADD` to add tag `vip`; explain why `LPUSH` does not provide the same semantics.
4. For a view counter that times out right after `INCR`, explain retry risks and propose how to prevent double counting when exactness per `eventId` is required.
5. In Cassandra, distinguish `UPDATE ... SET counter = counter + 1` from `UPDATE ... IF version = ...`; when does LWT add unnecessary overhead?
6. In Neo4j, add a `(:User)-[:FOLLOWS]->(:User)` relationship; propose constraints, handling when nodes do not exist, and concurrency tests.
7. Build a failure/lag table for when MongoDB commits successfully but the Redis projection has not updated yet.

**Explanation hints:**

- Inventory can use `updateOne({_id: sku, available: {$gte: 1}}, {$inc: {available: -1}})` and inspect `matchedCount`; if multiple SKUs must be deducted together, evaluate transactions/reservations per business rules.
- CAS checks both `_id` and `version=12`, atomically `$set`ting status and `$inc`ing version; the losing writer gets `matchedCount=0`.
- `SADD` models a deduplicated Set, whereas `LPUSH` inserts new elements into a List. Increment commands are not idempotent when resent.
- Cassandra counters suit supported counting workloads but do not combine directly with CAS like regular columns; LWT handles version conditions at consensus cost.
- Neo4j uses `MATCH` on nodes with identity constraints and `MERGE` on relationships where appropriate; run concurrency tests and never treat the keyword `MERGE` as a guarantee for unconstrained data.
- Redis cache is a read copy. Update the authoritative source and use outbox/consumers to update or invalidate cache; the API must state its freshness contract.

## 15. Checklist Before Choosing an Operation

| Question | What to determine |
|---|---|
| Which invariant is protected? | No lost increments, no duplicate tags, non-negative stock, no version overwrite |
| What is the atomic scope? | Single field/document/key/partition or full transaction? |
| Is the command idempotent? | If it times out and retries, can the result change further? |
| What does the driver return when condition fails? | Matched count, boolean, `[applied]`, exception, or current record |
| Are there concurrent writers? | Are CAS, locks, constraints, or contention handling needed? |
| What are durability and read-back guarantees? | Write concern, consistency level, replication, replica lag |
| Are multiple stores involved? | Authoritative source, outbox, projections, and reconciliation |
| Where is the bottleneck under load? | Hot key, locks, partition, connection pool, p99, retries |

## 16. Key Takeaways

**Incrementing counters, adding elements, and conditional writes** solve problems correctly only when you choose primitives with matching semantics and understand their atomic boundaries. In MongoDB, use `$inc`, `$addToSet`, and version filters on a single document; in Redis, use `INCR`, `SADD`, `SET NX`, and scripts/transactions when needed; in Cassandra, distinguish counters, collection updates, and LWT; in Neo4j, combine transactions, constraints, relationships, and contention control.

In Java applications, push preconditions into the adapter/driver and represent outcomes explicitly to the use case. Then verify **idempotency, timeouts with unknown outcomes, consistency, durability, cross-store data, and scalability**. Single-command atomicity is an essential building block, yet end-to-end business correctness depends on how all write paths coordinate together.
