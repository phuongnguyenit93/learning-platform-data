# Data No Longer Existing Differs from Data Not Yet Synced to Replicas

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **absent at the authoritative data source**, **deleted by business rules**, **expired**, **cache miss**, and **lagging replica**.
- Explain why a query returning `null`, `Optional.empty()`, `nil`, or zero rows **is not enough** to conclude a record does not exist anywhere in the system.
- Recognize both directions of replica lag: **newly created records not yet appearing** and **deleted records still appearing**.
- Apply knowledge of write acknowledgments, read consistency, TTL, tombstones, soft deletes, and change propagation when accessing MongoDB, Redis, Cassandra, and Neo4j from Java.
- Design read contracts with explicit semantics using versions, operation IDs, or watermarks where feasible to separate stale data from truly absent data.
- Build reconciliation plans, network fault tests, and replication lag monitoring to prevent data "resurrection" or accidental deletion.

## 1. The Problem: One ID, Different Answers Everywhere

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** examines NoSQL storage models—document, key-value, wide-column, and graph—using Java drivers for MongoDB, Redis, Cassandra, and Neo4j. In a distributed application, an entity's data may appear in several places: source records, replicas, caches, read tables, or graph nodes and relationships.

Suppose a service creates order `o-117`, writes it successfully to MongoDB, and returns HTTP `201 Created`. A few milliseconds later:

~~~text
MongoDB primary:        order o-117 already exists
MongoDB secondary B:    has not yet applied the change
Redis cache:            lacks key order:shop-a:o-117
Cassandra projection:   lacks the corresponding row
Neo4j projection:       lacks the order node/relationships
~~~

If a read API calls Redis `GET` and gets `nil`, or queries Neo4j and finds no node, the accurate statement may merely be **"this read path does not have the data yet."** It does not prove "the order does not exist."

The opposite happens when deleting an order:

~~~text
MongoDB source:         order o-117 marked deleted
Redis cache:            still holds stale payload
Cassandra projection:   row still exists
Neo4j projection:       relationship to order still exists
~~~

Here a stale read path can return data for a **business-deleted order**. Hence two questions must always stay separate:

1. **Does the data actually exist and remain valid at the authoritative source?**
2. **Has the store being read observed and applied all relevant changes yet?**

Without knowing the answer to the second question, you cannot reliably deduce the first from a single empty read.

## 2. From "No Data" to Meaningful States

### 2.1. States Often Collapsed into `null`

| Observation or state | Meaning | Example | Can you automatically return "does not exist"? |
| --- | --- | --- | --- |
| **Never existed** | Key was never created within the inspected scope | No order `o-999` at source | Can conclude *not found at read time* if reading the right source with sufficient guarantees |
| **Logically deleted** | Source recorded business deletion | `deletedAt != null`, status `DELETED` | Yes, for APIs returning active resources; may require 410 per contract |
| **Physically removed** | Payload, row, or node removed from storage | MongoDB `deleteOne`, Redis `DEL` | Need confirmation that it is the authoritative source and no delayed sync remains |
| **Expired** | Data passed TTL/lifecycle deadline | Redis key expired, Cassandra cell TTL | Depends on whether the store is a cache or authoritative source |
| **Evicted** | Cache dropped key under memory policy | Redis evicted key | No: source may still hold it |
| **Replica lag** | Replica has not yet applied latest version | Secondary at version 7 while source is at 8 | No |
| **Projection lag** | Read model has not yet processed new event | Cassandra read table missing newly created order | No |
| **Read filtered** | Query/ACL/status filter excluded the record | Filtering `deleted=false` or wrong tenant | No, unless the filter reason is distinguished |
| **Unavailable/timeout** | Unreadable due to failure | Node disconnected, missing quorum | No |

**"Not found"** is a **query observation**, not automatically a global, permanent truth about entity lifecycle. Even after an authoritative read returns absent, another request can create the entity the very next moment.

### 2.2. Three Layers to Distinguish in Incident Reports

- **Source truth:** protects records and business invariants; e.g., the MongoDB orders collection.
- **Replica/copy:** nodes participating in storing data within one database cluster.
- **Derived read model:** Redis caches, Cassandra tables, Neo4j graphs, or search indexes synced from the source.

Both a MongoDB secondary and a Redis cache can return stale data, yet **they do not share the same consistency guarantees**. MongoDB write concern does not govern how fast consumers update Redis, and Redis `WAIT` does not make Cassandra or Neo4j catch up.

### 2.3. Do Not Equate a Missing Field with a Missing Record

Two different situations:

~~~json
{"orderId":"o-117","note":null}
~~~

~~~text
Query orderId=o-117 -> 0 records
~~~

In MongoDB, `note` can be **absent**, **BSON null**, or **another value**. In Cassandra and Neo4j, "null" can carry deletion/absence semantics. Yet that reflects **one attribute**, not necessarily that entity `o-117` was deleted.

To track lifecycle, separately define **entity identity**, **deletion status**, and **query return semantics**.

## 3. Two Symmetric Timelines: Creation and Deletion

### 3.1. Creation: Data Exists at Source Yet Is Invisible on Replicas

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant P as Source/primary
    participant R as Lagging replica
    C->>P: CREATE order o-117
    P->>P: Write, satisfy ACK policy
    P-->>C: Success (per write concern)
    C->>R: GET order o-117
    R-->>C: Not found
    Note over C,R: Absence at R does not prove source lacks it
    P-->>R: Replica receives and applies change
    C->>R: GET order o-117
    R-->>C: Order exists
~~~

A buggy application might see the first read say "no order" and **recreate the order with a new ID**, producing two entities. A proper application keeps a **stable ID / idempotency key** and reads the source or waits for replicas via supported mechanisms before deciding to retry.

### 3.2. Deletion: Source Deleted Yet Replicas Return Old Copies

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant P as Source/primary
    participant R as Lagging replica
    A->>P: DELETE order o-117
    P->>P: Apply delete, ACK per policy
    P-->>A: Success
    A->>R: GET order o-117
    R-->>A: Returns stale version
    Note over A,R: Data at replica does not prove data is still valid
    P-->>R: Replica applies delete
    A->>R: GET order o-117
    R-->>A: Not found
~~~

This matters for sensitive data: a user's access was revoked yet caches or replicas still grant old access, or an order was canceled while a read table still shows it ready to ship.

### 3.3. Why "Wait a Few Seconds" Is Not a Consistency Contract

Synchronization latency depends on:

- Bandwidth, network latency, partitions, and datacenter placement.
- Load on primaries/replicas, consumer queues, and apply progress.
- Read/write consistency policies, routing, timeouts, and failovers.
- Index state, TTLs, background jobs, compaction, and repairs.
- Event failures, retries, poison messages, or stopped consumers.

A `Thread.sleep(1000)` only wastes time; it **never proves** replicas caught up. When you need to ensure a specific version is visible, use **sessions/bookmarks/version checks, watermarks, or sufficiently guaranteed read paths** supported by the technology.

## 4. Write Acknowledgment Differs from All Copies Converging

### 4.1. Quorum ACK Does Not Mean Every Node Is Up to Date

Suppose a record has three replicas:

~~~text
                 Replica A      Replica B      Replica C
Before write:    version=7      version=7      version=7
After step 1:    version=8      version=7      version=7
After step 2:    version=8      version=8      version=7
After step 3:    version=8      version=8      version=8
~~~

If the write contract requires only **two of three** replicas to acknowledge, the client receives ACK at step 2. Replica C remains at version 7. You cannot rely solely on that ACK to treat C as ready for read-your-writes.

Some databases use quorum mechanisms, some primary–secondary replication, and some consensus per transaction class. **Never assign identical semantics to the word "majority" across different engines.**

### 4.2. Read Concern, Read Preference, and Consistency Levels Work Together

| Question | What must be designed |
| --- | --- |
| "Which nodes acknowledged the write?" | Write concern / consistency level |
| "What failure scope is the write durable against?" | Journals, persistence, commit semantics, quorum, and backups |
| "Which node can a read hit?" | Read preference, routing, and topology |
| "Which version does a read observe?" | Read concern, read CL, causal tokens/bookmarks, versions |
| "Has the cache refreshed yet?" | Invalidation/update events, watermarks, TTL, retries |
| "Is one copy newer than another?" | Replica lag, replication offsets, applied versions |

**Durability** is whether data survives designed failures; **freshness/visibility** is how up-to-date reads are. Durably written data does not appear instantaneously across every read model.

### 4.3. R + W > RF: Helpful, Not a Universal Theorem

In quorum-style systems like Cassandra, the intuition:

\[
R + W > RF
\]

indicates that replica sets used for a read and a write overlap when evaluated in the same scope and conditions. However:

- Overlap alone does not automatically guarantee **linearizability** under concurrent contended updates.
- Timestamps, concurrent writes, read reconciliation, repairs, and topology affect outcomes.
- Do not apply this formula directly to Redis primary–replica setups or event-synced projections.
- Reading an external cache does not count toward `R` in the formula.

Always specify **which source**, **which partition**, **which datacenter**, and **which operation type** is being evaluated.

## 5. Logical Delete, Physical Delete, TTL, and Tombstones

### 5.1. Logical Delete (*Soft Delete*)

The source retains a record carrying a deleted status:

~~~json
{
  "orderId": "o-117",
  "tenantId": "shop-a",
  "status": "DELETED",
  "deletedAt": "2026-11-29T09:00:00Z",
  "version": 12
}
~~~

Benefits:

- Clear evidence **the entity existed and was deleted**, distinct from never existing.
- Late consumers can compare `version=12` against stale `version=11`.
- Supports retention periods, auditing, controlled recovery, and prevents stale events from recreating the entity.

Trade-offs:

- Queries must filter `deletedAt == null` or `status != DELETED` per contract.
- Indexes, uniqueness, and pagination lists must account for deleted records.
- Keeping metadata of deleted objects must comply with retention, privacy, and data-erasure policies.

**Soft delete does not replace actual deletion obligations** under legal or data policies. You can keep a **minimal, non-sensitive tombstone** for a suitable window and purge once eligible.

### 5.2. Physical Delete (*Hard Delete*)

When the database actually deletes a document, row, node, or key, read paths may return no data. However:

1. Other replicas may not yet have applied the delete.
2. Backups/snapshots may still contain the data per retention policy.
3. Projections/caches may retain stale copies.
4. An out-of-order event can recreate an old representation unless guarded by versions/tombstones.

**"No longer on primary"** is a useful observation, not proof that every replica and backup is clear.

### 5.3. TTL Is Not an Absolute Synchronized Deletion Instant

**TTL (time to live)** sets an existence or validity duration, yet enforcement differs:

- Redis handles expiration via key mechanisms and may also remove keys separately via eviction.
- MongoDB TTL indexes rely on a background worker; physical removal **is not guaranteed at the exact millisecond of expiry**.
- Cassandra TTL makes expired values cease to be live and can produce tombstones/compaction work.
- Neo4j has no equivalent built-in default TTL property across core Cypher; requires cleanup jobs/lifecycle logic if needed.

Distinguish **expired for business use** from **physically purged across all storage**.

### 5.4. Tombstones Are Deletion Evidence, Not Mere Garbage

Tombstones ensure lagging replicas learn that a value was previously deleted. In Cassandra-style replication and reconciliation models, dropping tombstone info prematurely while a replica lags behind can cause **resurrection (zombie data)** under certain failure/repair conditions.

At the application layer, an event:

~~~json
{
  "eventId": "evt-902",
  "tenantId": "shop-a",
  "entityId": "o-117",
  "entityVersion": 12,
  "eventType": "OrderDeleted"
}
~~~

serves as a **logical tombstone** for read models. Consumers must not discard `entityVersion` metadata while late `OrderCreated`/`OrderUpdated` events at version 11 might still arrive.

## 6. MongoDB: Deleted Document vs. Lagging Secondary

### 6.1. Creating with Majority Write Concern

Suppose MongoDB is the authoritative order source. The application can specify `w:"majority"` on writes:

~~~javascript
db.orders.insertOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(1)
  },
  { writeConcern: { w: "majority", wtimeout: 5000 } }
);
~~~

A majority ACK **does not** prove every secondary applied the write. Reading via `readPreference: secondary` can still hit a lagging secondary lacking the document. `wtimeout` can also leave the client uncertain whether the primary applied the write without meeting the ACK threshold in time.

In production, configure write concern per API/driver and deployment version. Using the MongoDB Java Sync Driver:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

final class MongoAuthoritativeOrders {
    private final MongoCollection<Document> orders;

    MongoAuthoritativeOrders(MongoCollection<Document> collection) {
        this.orders = collection.withWriteConcern(WriteConcern.MAJORITY);
    }

    void create(String tenant, String id) {
        orders.insertOne(new Document("_id", id)
                .append("tenantId", tenant)
                .append("status", "NEW")
                .append("version", 1L));
    }
}
~~~

This example omits unique-conflict/idempotency handling; real deployments need **stable IDs** and translators distinguishing duplicate inserts from uncertain timeouts. `WriteConcern.MAJORITY` also does not mean data was written to Redis.

### 6.2. `find()` Returns Nothing: Where Is It Missing?

Two queries can return different results briefly:

~~~javascript
// Query 1: read primary under appropriate policy.
db.orders.findOne({ _id: "o-117", tenantId: "shop-a" });

// Query 2: same filter, but client configured to read secondaries.
// May return null if the secondary has not yet applied the write.
~~~

`readPreference` chooses which member serves the read; `readConcern` decides what state visibility is permitted per MongoDB semantics. **`readConcern: "majority"` on a secondary does not guarantee real-time latest state**, nor does it mean all secondaries caught up.

For **read-your-writes**, build the right read path: read the source/primary with fitting concern, or use causal sessions across supported operation sequences. A causal session allows reads to wait until a node satisfies required progress instead of immediately returning stale state.

### 6.3. Soft Delete to Preserve Version Evidence

A conditional single-document operation:

~~~javascript
db.orders.updateOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    version: NumberLong(11),
    deletedAt: { $exists: false }
  },
  {
    $set: {
      status: "DELETED",
      deletedAt: ISODate("2026-11-29T09:00:00Z")
    },
    $inc: { version: NumberLong(1) }
  }
);
~~~

Single-document MongoDB updates are atomic per engine semantics; the version filter prevents deleting based on a stale snapshot. If `matchedCount=0`, the entity may not exist, already be deleted, belong to another tenant, or have a stale version. Read/reconcile intentionally rather than blindly returning 404.

When the API returns only active orders:

~~~javascript
db.orders.findOne({
  _id: "o-117",
  tenantId: "shop-a",
  deletedAt: { $exists: false }
});
~~~

Getting no result here **cannot distinguish** "never existed" from "soft-deleted": the filter deliberately hides deleted items. If the API distinguishes them (e.g., 404 vs. 410), query metadata from an authorized source per security policy.

### 6.4. Hard Delete and TTL

~~~javascript
db.orders.deleteOne({ _id: "o-117", tenantId: "shop-a" });
~~~

When hard-deleting without tombstones, distinguishing "never existed" from "deleted" becomes impossible without separate audit logs or lifecycle ledgers. A secondary that has not applied the delete can still serve the stale document under secondary read routing.

A collection for temporary items can use a TTL index:

~~~javascript
db.temporaryTokens.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Expired tokens **must be rejected by business checks against `expiresAt`**, even if the TTL worker has not physically removed the document yet. Never rely on asynchronous TTL cleanup to decide whether a token is valid.

### 6.5. Change Streams and External Read Models

When Redis/Cassandra/Neo4j are updated via MongoDB change streams or an outbox:

- A MongoDB write ACK does not mean consumers read the event.
- Consumers can disconnect, replay events, or need resume tokens/progress recovery.
- Creation and deletion events must carry verifiable ordering/versions.
- If resuming is impossible due to history window expiration or failure, **rebuild** and reconcile the read model rather than ignoring old events.

MongoDB internal replication and cross-database projection updates are **two separate channels** whose lags must be measured independently.

## 7. Redis: Missing Key Does Not Mean the Object Disappeared

### 7.1. `GET nil`, TTL, and Eviction

~~~redis
GET order:shop-a:o-117
TTL order:shop-a:o-117
~~~

For a Redis string key:

- `GET` returns **nil** if absent at the queried instance.
- `TTL` returns `-2` if the key does not exist at inspection time.
- `TTL` returns `-1` if the key exists with no expiration.
- `TTL` returns remaining seconds if the key has an expiry.

**Important:** `GET` followed by `TTL` are two separate commands observing two moments if the key changes, expires, or gets deleted in between. This pair **cannot determine** why the key is absent.

A key can be missing because:

1. Never cached.
2. Cache restarted / cold.
3. Key expired via TTL.
4. Evicted under `maxmemory` policy.
5. Explicitly removed via `DEL`/`UNLINK` after deletion.
6. Read routed to a replica that missed `SET`.
7. Wrong prefix/key namespace built by the application.

When Redis is a cache, the right response to `GET nil` is usually **cache miss—query authoritative source**, not immediately HTTP 404.

### 7.2. After Primary Deletes a Key, Replicas May Still Return Old Values

~~~redis
DEL order:shop-a:o-117
~~~

The primary executes the delete per Redis semantics. A replica lagging on the replication stream may still hold the old value. Clients reading replicas for performance can still see the stale entry briefly after `DEL` succeeds.

Redis replication is usually asynchronous. `WAIT` can wait for replicas to report receiving changes on the connection:

~~~redis
DEL order:shop-a:o-117
WAIT 1 1000
~~~

`WAIT` returns the count of acknowledging replicas per replication mechanics, which can be fewer than requested upon timeout. It **does not turn Redis into a strongly consistent store**, guarantee disk fsync across nodes, or route subsequent reads to the acknowledging replica.

### 7.3. Negative Caching and False "Does Not Exist" Risks

When the source lacks a record, applications sometimes cache a sentinel to avoid hammering the source:

~~~json
{
  "schemaVersion": 1,
  "kind": "NOT_FOUND",
  "checkedAt": "2026-11-29T09:00:00Z"
}
~~~

Negative cache **differs** from an absent Redis key. Without separating them, a cache miss can be mistaken for "order genuinely does not exist."

Risk: a user creates the order seconds after the negative sentinel was cached. The sentinel stays until TTL expires, causing the API to return not found despite the source holding the order.

Mitigations:

- Short negative-cache TTL aligned with staleness tolerance.
- Invalidate the sentinel when the source creates or restores the entity.
- Bypass negative caches on critical flows and read the source.
- If reliable versions/watermarks exist, use negative caches only when satisfying freshness bounds.
- Never store sensitive identifiers in keys/sentinels beyond storage policies.

### 7.4. Java: Separating Cache Miss from Source Not Found

Example service with driver-independent ports:

~~~java
import java.util.Optional;

record TenantId(String value) {}
record OrderId(String value) {}
record OrderView(String id, String status, long version) {}

interface OrderCache {
    Optional<OrderView> get(TenantId tenant, OrderId id);
    void put(TenantId tenant, OrderView order);
}

interface AuthoritativeOrders {
    Optional<OrderView> findActive(TenantId tenant, OrderId id);
}

final class OrderReader {
    private final OrderCache cache;
    private final AuthoritativeOrders source;

    OrderReader(OrderCache cache, AuthoritativeOrders source) {
        this.cache = cache;
        this.source = source;
    }

    Optional<OrderView> read(
            TenantId tenant, OrderId id, boolean requireFresh) {
        if (!requireFresh) {
            try {
                Optional<OrderView> cached = cache.get(tenant, id);
                if (cached.isPresent()) {
                    return cached;
                }
            } catch (CacheAccessException ex) {
                // Record metric/alert and fall back when cache is auxiliary.
            }
        }

        Optional<OrderView> actual = source.findActive(tenant, id);
        if (actual.isPresent()) {
            try {
                cache.put(tenant, actual.get());
            } catch (CacheAccessException ex) {
                // Source read succeeded; cache failure must not mask result.
            }
        }
        return actual;
    }
}

final class CacheAccessException extends RuntimeException {
    CacheAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This puts the "freshness" policy in the use case. **`requireFresh=true` is meaningful only if `source.findActive` actually uses a sufficiently strong read path/concern.** If the source method reads a lagging secondary, the flag is just a name and guarantees no freshness.

This simplified snippet also ignores **cache-fill races**: an old read can populate cache after a new write invalidated it. Production code should use versions/generations, conditional cache writes, or controlled refreshes to avoid reintroducing stale payloads.

## 8. Cassandra: Tombstones, TTL, and Unsynced Replicas

### 8.1. What Does an Empty SELECT Prove?

Consider a table:

~~~sql
CREATE TABLE order_state_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    deleted boolean,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Query:

~~~sql
SELECT status, version, deleted
FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

If a query at consistency level `ONE` returns zero rows, the chosen replica may simply not have received the create write yet. Conversely, after a delete, a replica lacking the tombstone may still hold the old value and return the record.

Account for **RF, topology, read/write consistency levels, replica health, repair**, and operation type. `LOCAL_QUORUM` raises participating replicas compared to `ONE`, yet does not guarantee reads outside that consistency scope see new writes immediately—nor does it prove projections outside Cassandra updated.

### 8.2. Cassandra Deletes via Tombstones

~~~sql
DELETE FROM order_state_by_id
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

In Cassandra, deletes typically create **tombstones** rather than immediately removing data from every SSTable on every replica. Tombstones signal to copies that older values were deleted. Compaction and retention policies then determine when data and tombstones are physically reclaimed.

A sequence might be:

~~~text
Replica A: received write version 7; then received DELETE (tombstone).
Replica B: received write version 7; missed DELETE due to network outage.
Replica C: received write version 7; received DELETE.

If B returns very late, repair/reconciliation mechanisms
must inform B that the deletion occurred.
~~~

If tombstones are purged too early while a replica still holds old values unrepaired, old data risks **reappearing** under certain conditions. That is why tombstones cannot be treated as disposable garbage to wipe immediately without checking replica and repair health.

### 8.3. `gc_grace_seconds` and Repair

`gc_grace_seconds` is part of the policy governing how long tombstones are retained before becoming eligible for compaction cleanup. Reaching the grace deadline **does not mean tombstones vanish instantly**, nor does it guarantee the cluster was fully repaired.

You must:

- Know your Cassandra version and compaction strategy.
- Align repair/anti-entropy schedules with grace windows and node health.
- Monitor long-disconnected replicas, rebuilds, and stale-data risks.
- Never blindly set `gc_grace_seconds=0` just to cut tombstones without checking specific workload/topology safety conditions.
- Track tombstone scans, slow reads, compaction, and TTL-deleted data volumes.

**Cassandra TTL** can produce tombstones upon expiration. A field/row disappearing from reads does not mean immediate physical removal from all SSTables or all replicas.

### 8.4. Model Logical Delete Explicitly If Business Needs Distinction

A hard-deleted CQL row retains no info explaining "why the row is missing." If projections and clients need lifecycle preservation, **retain a status row**:

~~~sql
UPDATE order_state_by_id
SET deleted = true,
    status = 'DELETED',
    version = 12
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 11;
~~~

This conditional statement uses **LWT** to guard row version, carrying higher cost than regular updates. `[applied]=false` means the condition failed; a timeout leaves the **outcome unknown**, never assume false.

Retaining `deleted=true, version=12` lets consumers distinguish a materialized `DELETED` row from a row missing because events have not arrived yet. However, when sensitive personal data must actually be erased, separate minimal tombstone metadata from personal payloads with proper retention.

### 8.5. Java Driver 4: Explicit Read Consistency Level

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

final class CassandraOrderStateReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraOrderStateReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare("""
            SELECT status, version, deleted
            FROM order_state_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<Row> load(String tenantId, UUID orderId) {
        BoundStatement statement = query.bind(tenantId, orderId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);
        return Optional.ofNullable(session.execute(statement).one());
    }
}
~~~

This illustrates reading a partition with Java Driver 4. `Row` should be **mapped to a domain type** in real adapters. `Optional.empty()` means only that the query at `LOCAL_QUORUM` returned no row; it does not prove the record never existed or that projections elsewhere have converged.

When reading `deleted`, check `row.isNull("deleted")` first if schema allows unset columns; avoid primitive `boolean` assumptions treating unset as false. Also ensure datacenter RF can actually satisfy `LOCAL_QUORUM`.

### 8.6. Beware Two Kinds of Data "Resurrection"

Distinguish two resurrection classes:

1. **Storage-layer resurrection:** old records reappear due to mismanaged tombstones, replicas, or repairs.
2. **Application-projection resurrection:** a consumer processes `UPDATED(version=11)` after `DELETED(version=12)` and overwrites the deleted state by skipping version checks.

The first is a storage and operational issue; the second happens **even when Cassandra replication works flawlessly** if read models process events carelessly.

## 9. Neo4j: Missing Node vs. Missing Relationship Are Different

### 9.1. Node Exists Yet Path Pattern Does Not Match

Suppose an order has an `Order` node and optional shipping relationship:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId, s.uid AS shipmentId;
~~~

Returning 0 rows can occur because:

- `Order` does not exist at the read server.
- `Order` exists yet **lacks a `HAS_SHIPMENT` relationship**.
- The relationship was deleted.
- The read server has not caught up with the creating transaction.
- Tenant or property filter mismatches.

Therefore, **empty results from a multi-relationship pattern do not prove the source node was deleted**.

To separate missing relationship from missing node:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
OPTIONAL MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId,
       s.uid AS shipmentId;
~~~

If `Order` exists without a Shipment, a row with `orderId` and `shipmentId=null` is valid. If multiple Shipments exist, multiple rows return; Java ports must model cardinality properly.

### 9.2. Soft Delete and Hard Delete in Graphs

Recording logical deletion:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
SET o.deletedAt = datetime(),
    o.lifecycleState = 'DELETED',
    o.version = o.version + 1
RETURN o.uid AS orderId, o.version AS version;
~~~

This is a simple snippet; under concurrent updates, verify version and locks/transactions appropriately to avoid lost updates. `Order` remains a node, and a query filtering `lifecycleState='ACTIVE'` not finding it **does not prove the node was hard-deleted**.

Physically deleting the node and all connected edges:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
DETACH DELETE o;
~~~

`DETACH DELETE` removes the node and attached relationships, potentially affecting a large subgraph. Never use it when intending only to drop one relationship or property. Enforce deletion permissions, retention/audit rules, and recovery policies.

### 9.3. Bookmarks Help Readers Wait for Related Transactions

In a routed Neo4j cluster, write and read sessions may hit different members. When a reader must observe a newly committed transaction, **bookmarks** pass causal context across sessions per Neo4j Driver semantics.

~~~text
WRITE Session:
  UPDATE Order o-117
  COMMIT -> bookmark B

READ Session using B:
  requires the reader node to have caught up to transaction B
  or wait/timeout per configuration
~~~

Bookmarks do not tell you Redis or Cassandra consumers applied events, nor do they mean "every Neo4j node is synced." Reads without bookmark context routed to a lagging member may return stale data depending on deployment topology/version.

In Java APIs using Neo4j, pass bookmarks through flows needing read-your-writes, or use the driver's bookmark manager where appropriate. Test actual topology, session mode, commits, and timeouts; never substitute `Thread.sleep` for bookmarks.

### 9.4. A `null` Property Is Not a Deleted Node

In Neo4j, `SET o.note = null` removes **the `note` property** from the node per Cypher semantics. The `Order` node and its relationships remain. Thus:

~~~cypher
MATCH (o:Order {uid: $orderId})
WHERE o.note IS NULL
RETURN o.uid;
~~~

does not prove the order was deleted. Likewise, `OPTIONAL MATCH` yielding null in projections does not mean the node or relationship was deleted at the source.

## 10. Java Read Outcome Model: `FOUND`, `ABSENT`, `STALE`, `UNKNOWN`

An adapter returning `Optional<OrderView>` is simple, yet many use cases require stronger evidence. When reading caches or projections, **no row found** and **event not yet processed** must not be conflated.

### 10.1. Designing Typed Outcomes

~~~java
record OrderView(
        String tenantId, String orderId,
        String status, long version) {}

sealed interface OrderLookup
        permits Found, ConfirmedAbsent, NotReady, Unavailable {}

record Found(OrderView value, String source) implements OrderLookup {}

record ConfirmedAbsent(
        String source,
        String explanation) implements OrderLookup {}

record NotReady(
        String source,
        long requiredVersion,
        long observedVersion) implements OrderLookup {}

record Unavailable(String source, String reason)
        implements OrderLookup {}
~~~

Meanings:

- `Found`: read location has the entity and an observed version; still check whether it is fresh enough for the use case.
- `ConfirmedAbsent`: the system **verified absence under a specified contract** (source, scope, consistency, lifecycle state). Never emit this solely from a Redis `GET nil`.
- `NotReady`: the system has **evidence a required version exists at the source**, yet the read model has not reached it.
- `Unavailable`: evidence could not be retrieved due to timeout, node error, or lack of quorum.

`ConfirmedAbsent` **is not an all-time guarantee** that the ID will never exist; it holds only within the checked scope, timestamp, and conditions. `NotReady` also works only when **reliable** version or progress tracking exists, never guessed from a null query.

### 10.2. How Do You Know a Projection Has Not Caught Up?

Suppose the source returns after creation:

~~~json
{
  "orderId": "o-117",
  "version": 8,
  "operationId": "op-9001"
}
~~~

A projection or read service can track:

~~~text
requiredVersion(o-117) = 8
materializedVersion(o-117) = 7

=> evidence that projection has not yet caught up to this change
~~~

For records **never previously present in the projection**, you cannot always read `materializedVersion(o-117)`; then use one of:

- Minimal **per-entity version/tombstone** stored in the read model.
- Consumer **watermarks** tracking progress per partition/stream proving all events before the watermark applied.
- API carrying a **consistency token** from the write and checking whether the read model satisfies it.
- Falling back to **reading the source** or returning "unknown" when evidence is lacking, instead of guessing `ABSENT`.

A single global "last event ID" is not a safe watermark when partitions run in parallel without total global order. Watermarks must bind to **the defined source, partition/stream, commit rule, and event application method**.

### 10.3. Read Paths Governing HTTP Responses

| Situation | Appropriate response if API contract defines it |
| --- | --- |
| Source confirms resource absent at read time | `404 Not Found` or `410 Gone` when deleted status is exposed |
| Cache miss, source reachable | Read source; do not return 404 from cache |
| Read model version older than required | Wait within deadline, fall back to source, or return `202 / syncing` for async workflows |
| Source unreachable, cannot prove absent | `503` or equivalent error; never fake a 404 |
| Soft-deleted, API lists active only | Exclude from list while keeping deletion metadata per permission/retention |
| Token past `expiresAt` though TTL worker hasn't swept | Reject token per business time rules |

`202 Accepted` means the request was accepted for async processing; it is not a blanket code for every replica lag. Response semantics must be explicitly documented per API.

### 10.4. Separating Infrastructure Errors from Non-Existent Data

Never write:

~~~java
// Anti-pattern: collapsing every exception into non-existent data.
try {
    return repository.findById(id);
} catch (Exception ignored) {
    return java.util.Optional.empty();
}
~~~

Timeouts, codec errors, missing quorum, or bad queries must be classified and metered. Turning every exception into `Optional.empty()` can cause the app to **create duplicates**, **delete wrong items**, or **bypass authorization checks**.

## 11. Preventing Data Resurrection Across Multi-Store Sync

### 11.1. Late and Out-of-Order Events

Source emits three events:

~~~text
v10: OrderCreated(o-117)
v11: OrderUpdated(o-117, status=PAID)
v12: OrderDeleted(o-117)
~~~

If a consumer processes them in order:

~~~text
v10 -> v12 -> v11
~~~

and naively runs:

~~~text
on UPDATE: UPSERT object
on DELETE: DELETE object
~~~

then after v12, late event v11 **recreates the deleted data**. This is not internal database replica lag—it is **ordering mishandling in the application projection**.

### 11.2. Using Versions/Tombstones for Idempotent Consumers

A policy:

~~~text
apply(event):
  state = projection.get(event.tenantId, event.entityId)

  if state exists and event.version <= state.lastAppliedVersion:
      ignore event  # stale or already processed

  if event.type == DELETE:
      projection.writeTombstone(
          entityId, lastAppliedVersion=event.version)
  else:
      projection.upsert(
          payload, lastAppliedVersion=event.version)
~~~

**This is pseudocode, not a complete algorithm for all event streams.** Protect **atomicity between the version check and update** with appropriate transactions/CAS. Reading `lastAppliedVersion` and writing unconditionally in concurrent requests still races.

For events carrying **deltas** instead of full snapshots, you cannot blindly skip v11 and apply v12 if v12 depends on v11. Detect **version gaps** (`lastAppliedVersion + 1 < event.version`), wait for missing events, replay, or rebuild from source. If events are self-contained full snapshots, newer versions may apply directly when permitted by contract.

### 11.3. Delete Then Recreate with the Same ID: The ABA Problem

~~~text
Generation 1: entity o-117, version 9 -> DELETED version 10
Generation 2: entity o-117 recreated, version 1
Generation 1 DELETE event arrives late
~~~

Comparing numeric versions alone (`10 > 1`) can cause the consumer to accidentally delete the new entity. Two options:

1. **Never reuse technical IDs** for new entities; assign a new technical ID while keeping business keys per policy.
2. Pair **generation/epoch ID** with version, or keep monotonically increasing versions across the key's entire lifespan.

If recreating with the same business key is allowed, scope old-generation tombstones carefully so stale events never overwrite or delete the new generation.

### 11.4. Do Not Discard Traces Before Knowing No Stale Events Remain

A projection can store a minimal tombstone:

~~~json
{
  "tenantId": "shop-a",
  "entityId": "o-117",
  "generation": "gen-8",
  "lastAppliedVersion": 12,
  "deleted": true
}
~~~

Tombstone cleanup must align with **replay windows**, consumer lag, backup restores, retention durations, and rebuild capability. Dropping tombstones immediately lets late old events look like brand-new creations. When erasing personal data, keep only minimal metadata required for correctness within valid retention limits.

### 11.5. Reconciliation Workflow

Alongside online event handling, maintain a recovery path:

1. Read source by ID or scan controlled ranges.
2. Fetch authoritative lifecycle state and version/generation.
3. Compare against Redis/cache, Cassandra tables, or Neo4j graph.
4. Repair via conditional/idempotent updates.
5. Log and meter discrepancies with bounded retries.
6. After backfill/rebuild, verify watermarks/cursors and deletions.

Never scan Redis/Cassandra/Neo4j and conclude the source lost an entity. Reconciliation exists to **bring derived copies back to source truth**, never to invent a new source of truth from stale copies.

## 12. Consistency and Access Control Across the Data Lifecycle

### 12.1. Revoking Access Requires Sufficiently Fresh Read Paths

Suppose document access revocation is written at the source with `accessVersion=15`. Redis cache still holds `accessVersion=14` and permits access.

If an API checks only the stale cache, users continue reading data after revocation. Therefore:

- Security-critical decisions need **sufficiently fresh sources/auth paths** or strong revocation mechanisms.
- Permission caches need versions, TTLs, and monitorable invalidation.
- Read-after-revocation must define explicit freshness criteria—never guess from TTL alone.
- Never leak existence of another tenant's resources just to distinguish `DELETED` from `NOT_FOUND`.

### 12.2. "Not Found" Is Sometimes an Information-Hiding Policy

An API may intentionally return `404` for both "does not exist" and "unauthorized" to avoid revealing resource existence. That rule belongs to the **security contract**, not internal database truth.

In security logs and domain models, preserve exact classification (under restricted log access). Never let a wrong `tenantId` query or swallowed exception corrupt business meaning.

### 12.3. Backups and Restores Are Part of the Lifecycle

Deleting data from the source does not erase it from backup snapshots. Restoring an old backup can bring back previously deleted data unless deletion events are replayed or lifecycle sync procedures run.

Recovery plans must answer:

- How long are backups retained and who is permitted to restore them?
- After restore, where does the system verify versions/tombstones?
- Must deletion events from backup time to present be replayed?
- Could previously deleted sensitive data surface in test environments?
- Which system is authoritative when backups and projections diverge?

**Durability** is not only preserving data; it is preserving **deletion/revocation state** properly across recovery.

## 13. Observability and Testing: How to Prove the Difference

### 13.1. Metrics to Track

| Group | Metrics | Purpose |
| --- | --- | --- |
| Internal replicas | Replication/apply lag per node or group | Identify which copies are lagging |
| Read freshness | Requested version vs. observed version | Measure stale reads per use case |
| Projections | Consumer lag, watermarks, event age | Separate consumer lag from DB replication |
| Deletions | Time from source delete to cache/projection delete | Measure data-revocation latency |
| TTL | Expired/evicted keys, TTL worker lag | Understand cache misses and physical cleanup |
| Cassandra | Tombstone scans, compaction, repair status | Spot tombstone/repair risks |
| MongoDB | Write concern timeouts, secondary lag, TTL cleanup | Assess ACKs, read routing, and lifecycle |
| Redis | Replication offsets/lag, cache hits/misses, evictions | Separate stale cache from absent data |
| Neo4j | Catch-up latency, bookmark waits, transaction errors | Verify session read-your-writes |
| Reconciliation | Entities repaired from source, version mismatches | Detect resurrection and missed events |

Avoid high-cardinality metric labels like raw order IDs, tenant IDs, cache keys, or event payloads; use operation names, backends, error kinds, and bounded categories. Include correlation IDs in logs without exposing sensitive data.

### 13.2. Minimum Test Matrix

| Scenario | Easily confused observation | Evidence to verify |
| --- | --- | --- |
| Write new source record then read secondary immediately | No row returned | Source wrote; secondary lagging |
| Delete at source then read slow secondary | Row still returned | Source deleted; secondary lag |
| Redis key hits TTL | `GET nil` | Source may still hold entity |
| Redis evicts key under memory pressure | `GET nil` | Must not return 404 from cache |
| Unexpired Redis negative cache while source just created | `NOT_FOUND` sentinel | Requires invalidation or source read |
| MongoDB TTL document past deadline yet uncollected | Document still in DB | Business logic must check `expiresAt` |
| Cassandra `DELETE` while one replica offline | Old node holds value | Tombstones/repair must converge |
| Cassandra TTL or tombstones cleaned | Row not visible | Does not mean all backups are wiped |
| Neo4j `OPTIONAL MATCH` finds no edge | `relationship=null` | Root node may still exist |
| Bookmark read waits for lagging replica | Slow read / timeout | Never misclassify as missing entity |
| `UPDATE v11` arrives after `DELETE v12` | Object recreated | Consumer version/generation checks |
| Restore from old backup | Deleted entity reappears | Deletion replay / reconciliation |
| Query filters wrong tenant | Object missing | Must not leak cross-tenant objects |
| Source timeout | No result | Return source error; never infer not found |

### 13.3. Controlled Experiments

In an authorized test environment:

1. Create an entity with a stable ID and record `version=1`.
2. Throttle or delay one replica/consumer without changing app logic.
3. Create at source, then read from source and read models; record `observedVersion` and timestamps.
4. Soft-delete at `version=2`; read from lagging paths.
5. Restore replica/consumer speed; measure **convergence time**.
6. Replay an old update after deletion to verify tombstones/versions block resurrection.
7. Test negative caches and TTLs, including recreating the same business key.
8. Inject read-path timeouts and verify the API does not translate errors into 404.

Mocked tests validate only **application contracts**; they cannot prove real backend replication, failover, tombstone compaction, or bookmark behavior. Run integration/failure tests with versions, topologies, and configs resembling production.

### 13.4. SLOs for Deleted and Newly Created Data

A contract clearer than "sync fast":

~~~text
Source:
  All critical deletes must satisfy the chosen ACK condition
  or return UNKNOWN with an operation ID for reconciliation.

Read-your-writes:
  GET requests with a consistency token must see the required version
  or return TIMEOUT/NOT_READY per contract.

Projections:
  99% of lifecycle changes materialize within <= 3 seconds.

Access revocation:
  Never serve revoked access from caches lagging past security limits.
~~~

These numbers are **examples of framing SLOs**, not universal targets. Choose thresholds from business needs, real load, and acceptable failure bounds. Critical systems also need **SLO-breach fallback behaviors**, such as falling back to source reads, blocking sensitive actions, or reporting "syncing."

## 14. Case Study: Revoked Device Still Appearing

A Java device-management system:

- MongoDB is the **authoritative profile store** with `tenantId`, `deviceId`, `status`, `version`, `deletedAt`.
- Redis caches device configs and access permissions with a 60-second TTL.
- Cassandra stores telemetry by `tenantId + deviceId + dayBucket` and a summary read table.
- Neo4j models devices assigned to zones and responsible staff.
- Data syncs across systems via an event worker.

Device `pump-07` is logically deleted in MongoDB at `version=19`. The Java API returns success, yet Redis still holds the old config, Cassandra still shows metrics, and Neo4j still shows the device–zone link.

### 14.1. Questions to Solve

1. Does Redis `GET` returning old payload prove the device is still active?
2. If Redis returns `nil`, does that prove the device was deleted in MongoDB?
3. If a MongoDB replica returns `status=ACTIVE` after the source wrote `DELETED`, did the source write necessarily fail?
4. In Cassandra, must historical telemetry always be hard-deleted when the device profile is logically deleted? Who sets retention?
5. A Neo4j query `MATCH (d)-[:LOCATED_IN]->(a)` returns nothing; how do you distinguish missing node vs. missing edge?
6. If `DeviceUpdated(version=18)` arrives after `DeviceDeleted(version=19)`, what must the consumer do?
7. If device control access must be revoked immediately, is reading a 60-second TTL Redis cache sufficient?
8. After restoring an old backup, how do you prevent deleted devices from reappearing?

### 14.2. Solution Guidance

**Question 1:** No. Redis may hold version 18 not yet invalidated. Use the authoritative source / sufficiently fresh path when deciding whether device control is allowed.

**Question 2:** No. `nil` can result from cache miss, TTL, eviction, restart, or replica lag; query the authoritative source to be certain.

**Question 3:** Not necessarily. The secondary may not yet have applied the delete; inspect write concern, read preference, and observed version.

**Question 4:** Not by default. Historical metrics may be kept for auditing or require deletion/anonymization under retention policies. Profile lifecycle and telemetry lifecycle **do not have to match**.

**Question 5:** Query the root node independently or use `OPTIONAL MATCH` for the edge; also check bookmarks/read routing for stale reads.

**Question 6:** Do not apply the stale event; consumers must atomically verify `version`/`generation` and retain tombstones long enough to cover replay windows.

**Question 7:** Not by default. When control operations carry risk, enforce authorization from a source or revocation mechanism with strong freshness rather than relying solely on cache TTL.

**Question 8:** Replay deletion events and/or reconcile from the current lifecycle source, validating versions/generations before serving traffic—never treat an outdated backup as final truth.

### 14.3. Java API Sketch

A device read API:

~~~java
record DeviceVersion(
        String tenantId, String deviceId,
        long generation, long version) {}

enum DeviceLifecycle {
    ACTIVE, DELETED
}

record DeviceSnapshot(
        DeviceVersion identity,
        DeviceLifecycle lifecycle,
        String configJson) {}

interface DeviceAuthoritativePort {
    java.util.Optional<DeviceSnapshot> findById(
            String tenantId, String deviceId);
}

interface DeviceProjectionPort {
    java.util.Optional<DeviceSnapshot> findById(
            String tenantId, String deviceId);
}
~~~

Additional contract points to specify:

- Which read path serves near-real-time UI displays.
- Which read path decides **whether toggling the device is permitted**.
- Which source generates and enforces `generation/version`.
- How projections signal **lagging version** rather than returning `Optional.empty()`.
- How responses differentiate `DELETED`, `ABSENT`, and `UNAVAILABLE` per security policy.

At strict implementation tiers, use typed outcomes like Section 10 instead of plain `Optional` where absence, lag, and errors must be separated.

## 15. Checklist for Distributed Data Lifecycle Design

1. **Define authoritative sources** for each invariant and entity type.
2. **Distinguish never-existed, soft-deleted, hard-deleted, expired, evicted, and not-yet-replicated** in API docs.
3. **Never infer from a cache miss** that the source lacks the record.
4. **Never infer from a stale replica** that a deleted record remains valid.
5. **Choose read paths and consistency levels** per requirement, not only write ACK levels.
6. **Keep stable IDs / operation IDs** to reconcile writes with unknown outcomes.
7. **Track versions/generations or tokens** where catch-up confirmation is needed.
8. **Maintain controlled tombstones/lifecycle metadata** to prevent stale events from recreating deleted data.
9. **Never rely solely on TTL** for security validity or exact erasure timing.
10. **Separate internal replication lag from projection lag** across event consumers.
11. **Apply consumer updates via CAS/transactions**, never check-then-write unconditionally.
12. **Account for retention, backups, audits, and sensitive-data erasure** when picking soft vs. hard delete.
13. **Test creates/deletes with lagging replicas**, retries, out-of-order events, backup restores, and leader changes.
14. **Monitor lag, unknown outcomes, cache eviction, tombstones/repairs, and reconciliation** per operation.
15. **When lacking proof, return UNKNOWN or read the source**, never disguise infrastructure errors as not found.

## Conclusion

**Data genuinely no longer existing** and **data not yet synchronized to the read target** are two distinct states, even though both can yield `null`, `nil`, or empty results. On creation, lagging copies may not yet show the data; on deletion, lagging copies may still serve revoked data. MongoDB requires coordinating write/read concerns and read routing; Redis requires separating cache misses, TTL, eviction, and replication lag; Cassandra requires understanding consistency levels, tombstones, repairs, and TTL lifecycles; Neo4j requires separating nodes/relationships/properties alongside bookmarks for causal reads. In Java applications, clearly specify **source of truth, versions, lifecycle states, required freshness, and reconciliation**, avoiding duplicate entities, preventing resurrection of deleted data, and never turning sync delays into false conclusions about data existence.
