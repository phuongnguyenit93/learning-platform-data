# Not Found, Duplicate Key, and Unmet Update Condition Errors

## 1. A Single "Unsuccessful" Result Can Carry Three Entirely Different Meanings

In Java applications, the following three scenarios regularly appear in the repository layer yet **must never be handled identically**:

1. A user requests order `O-42`, and the queried datastore **does not find** the record.
2. A user creates an order with `orderId=O-42`, while that identifier **already exists** or violates a uniqueness constraint.
3. A user wants to transition an order from `PENDING` to `PAID`, but the condition `status=PENDING AND version=7` **no longer holds** at execution time.

Beyond these three business outcomes, other failures exist: lost connections, timeouts, insufficient permissions, bad schemas, overload, and aborted transactions. Lumping them all into `null`, `false`, `Optional.empty()`, or HTTP 500 makes it impossible to distinguish "a valid request whose condition wasn't met" from "the system does not know whether the command ran."

This lesson belongs to the **Error Handling** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It is framed around Java accessing four NoSQL store families: **MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph)**. We analyze driver result semantics, atomic conditional updates, unique indexes/constraints, distributed consistency, transactions, and how to map outcomes up to the application and API layers.

After this lesson, you will be able to:

- Distinguish **NOT_FOUND**, **DUPLICATE_KEY**, **CONDITION_NOT_MET**, and **UNKNOWN_OUTCOME** across read and write flows.
- Explain why MongoDB `matchedCount=0`, failed Redis `SET NX`, or Cassandra `[applied]=false` are not inherently technical exceptions.
- Use the right primitives in MongoDB, Redis, Cassandra, and Neo4j to **avoid check-then-write race conditions**.
- Design Java port/repository return types and translate them to semantically accurate HTTP statuses or business events.
- Test concurrent writers, post-timeout retries, out-of-sync replicas/caches, and data constraint violations.

## 2. Define the Error Contract Before Choosing a Driver

### 2.1. Core Outcome Matrix

| Outcome | Typical Scenario | Is It an Infrastructure Error? | Response Direction |
|---|---|---|---|
| **NOT_FOUND** | Reading an ID absent from the authoritative source | Usually no | Return empty result / 404 per contract |
| **DUPLICATE_KEY** | Insert violates a unique index/constraint | Usually an expected data conflict | Return conflict or idempotent result if same command |
| **CONDITION_NOT_MET** | Stale version, disallowed status, insufficient stock | Not necessarily | Return conflict / precondition failed / business rejection |
| **ALREADY_APPLIED** | Same idempotency key already succeeded previously | No | Return the previously recorded outcome without re-executing |
| **UNKNOWN_OUTCOME** | Timeout after sending write command; no ACK received | May be infrastructure; server effect unclear | Look up/reconcile by command ID before retrying |
| **UNAVAILABLE / TIMEOUT** | Datastore did not respond within deadline | Yes | Controlled rejection; retry when safe |
| **INVALID_DATA / SCHEMA** | Wrong BSON type read, incompatible field, corrupted payload | Data or integration error | Investigate/migrate; do not pretend it is NOT_FOUND |
| **FORBIDDEN** | Caller lacks read/write permissions | Not "record absent" in every API | Enforce security policy and conceal existence if required |

**Unmet business outcomes** and **technical exceptions** sit on two separate axes. For instance, Redis returning `null` for `GET` when a key does not exist is a normal outcome; the driver throwing an exception due to a TLS handshake failure is a connectivity incident. Collapsing both into `Optional.empty()` discards critical information.

### 2.2. Always Specify "Not Found Where?"

`GET order:O-42` returning empty from Redis only proves **that key is absent from Redis at query time**—it does not prove order `O-42` does not exist in MongoDB. The key may have expired via TTL, been evicted, or not yet been populated by a projection.

Likewise, an asynchronous Cassandra read model or Neo4j projection may not yet have processed an event for a newly created order. If an endpoint must return an **authoritative 404**, rely on the authoritative source or an explicitly documented consistency policy; never infer final absence solely from a lagging replica.

~~~mermaid
flowchart TD
    A["Java API reads Order O-42"] --> B{"Which source is queried?"}
    B -- "Redis cache" --> C{"Cache hit?"}
    C -- "Yes" --> D["Return cached copy if freshness requirement met"]
    C -- "No" --> E["Fallback to authoritative source"]
    B -- "Authoritative source" --> E
    E --> F{"Order exists?"}
    F -- "Yes" --> G["Return Order, optionally repopulate cache"]
    F -- "No" --> H["NOT_FOUND per read policy"]
    E --> I["If timeout/error: UNAVAILABLE, not 404"]
~~~

## 3. NOT_FOUND: Empty Reads Differ from Access Errors

### 3.1. When Is NOT_FOUND a Valid Outcome?

In a lookup-by-ID API, not finding the entity is usually an **expected case**. Repositories should express it with an explicit type:

~~~java
import java.util.Optional;

interface OrderReader {
    // Optional.empty() = not found on the defined read path.
    // I/O exceptions must NOT be turned into Optional.empty().
    Optional<OrderView> findById(String id);
}

record OrderView(String id, String status, long version) {}
~~~

MongoDB Java Sync Driver example:

~~~java
import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

final class MongoOrderReader implements OrderReader {
    private final MongoCollection<Document> collection;

    MongoOrderReader(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    @Override
    public Optional<OrderView> findById(String id) {
        Document doc = collection.find(eq("_id", id)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderView(
            doc.getString("_id"),
            doc.getString("status"),
            doc.getLong("version")
        ));
    }
}
~~~

This illustrative snippet assumes documents have `status` as a String and `version` stored as BSON int64. If legacy data stores int32 or lacks the field, `getLong` may fail or behave unexpectedly; production adapters need schema validation/migration or proper codec mapping. **Never catch a type-cast error and return empty**.

### 3.2. Empty Reads Across the Four Stores

| Store | Expression When ID/Key Is Absent | What to Distinguish |
|---|---|---|
| **MongoDB** | `find(...).first()` returns `null`; Spring Data `findById` may return `Optional.empty()` per API | Not found under the active read concern/preference is not a timeout |
| **Redis** | `GET`, `HGET` may return `nil`/null; `EXISTS`/`HEXISTS` checks presence | TTL, eviction, unpopulated cache, key vs hash-field absence |
| **Cassandra** | `SELECT ... WHERE partition_key=?` with no rows typically returns `null` from `.one()` | Read consistency, TTL/tombstones, schema/partition, and freshness |
| **Neo4j** | `MATCH` finding no node returns **0 rows** | `OPTIONAL MATCH` may preserve the base row with null properties on the optional node |

Cypher example:

~~~cypher
MATCH (o:Order {id: $id})
RETURN o.id AS id, o.status AS status;
~~~

When no node matches, `Result` contains zero records. **Do not call `single()` and treat the "not enough records" exception as database corruption** if absence is valid; check `hasNext()` and return `Optional.empty()`.

With an optional relationship:

~~~cypher
MATCH (o:Order {id: $id})
OPTIONAL MATCH (o)-[:SHIP_TO]->(a:Address)
RETURN o.id AS id, a.city AS city;
~~~

A record with `city=null` **does not mean the Order wasn't found**. It can mean the Order exists without a matching Address.

### 3.3. Delete Not Found: 404 or 204?

A `DELETE /resources/{id}` endpoint may adopt an **idempotent delete** contract: if the resource already does not exist, return `204 No Content` to confirm the desired end state (absence) is achieved. Another API might return `404` to distinguish "never existed." Either is valid when clearly documented in the contract.

**Idempotency of state** does not mean every side effect of a delete is safe to repeat—such as sending emails or deleting object storage without an ownership check. Manage command IDs, events, and audits when those side effects matter.

## 4. DUPLICATE_KEY: A Constraint Conflict, Not "Already Found"

### 4.1. Uniqueness Must Be Enforced at the Storage Layer

Flawed pattern:

~~~text
Request A: SELECT/GET order O-42 -> absent
Request B: SELECT/GET order O-42 -> absent
Request A: INSERT O-42 -> succeeds
Request B: INSERT O-42 -> ?
~~~

Without an in-database constraint or conditional command, two concurrent requests can insert conflicting records. Checking beforehand in Java only enables early feedback in simple cases; **it does not prevent race conditions**.

~~~mermaid
sequenceDiagram
    participant A as Create A
    participant DB as Store with unique constraint
    participant B as Create B
    A->>DB: Check O-42 exists?
    DB-->>A: No
    B->>DB: Check O-42 exists?
    DB-->>B: No
    A->>DB: INSERT O-42
    DB-->>A: CREATED
    B->>DB: INSERT O-42
    DB-->>B: DUPLICATE_KEY / NOT_APPLIED
~~~

**Uniqueness definitions need full scope:** unique across the whole collection? unique within a tenant? unique normalized email? unique `(customerId, externalOrderId)` pair? If the rule is wrong from the start, constraints may block valid data or let invalid duplicates through.

### 4.2. MongoDB: `_id` and Unique Indexes

MongoDB `_id` is unique within a collection. To guarantee `externalOrderId` appears at most once per tenant, create a compound unique index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true, name: "tenant_external_order_unique" }
)
~~~

An `insertOne` violating a unique index typically raises a MongoDB duplicate key error (code 11000). With the MongoDB Sync Driver:

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

final class MongoOrderCreator {
    private final MongoCollection<Document> orders;

    MongoOrderCreator(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean create(String tenantId, String orderId) {
        try {
            orders.insertOne(new Document("_id", orderId)
                .append("tenantId", tenantId)
                .append("status", "PENDING")
                .append("version", 1L));
            return true;
        } catch (MongoWriteException ex) {
            if (ex.getError().getCode() == 11000) {
                return false; // Unique constraint violated.
            }
            throw ex; // Never disguise other write failures as duplicate keys.
        }
    }
}
~~~

The example uses `_id = orderId`, meaning IDs must be **globally unique across the collection**. If the app allows the same orderId across multiple tenants, use a different `_id` (e.g., a composite ID) plus a unique index on tenant + external ID; **do not simply add `tenantId` and assume `_id` loses its collection-wide uniqueness**.

With bulk writes or frameworks, errors may be wrapped in different exception types (such as `MongoBulkWriteException` or Spring Data's `DuplicateKeyException`). Adapters must handle **the exact error types emitted by the API in use**, never catching every `RuntimeException` and assuming it is a duplicate.

A unique index on an optional field also needs care: missing fields and null values affect index keys according to MongoDB semantics. If uniqueness applies only to documents matching a criterion, consider a **partial unique index** with an appropriate filter, testing missing/null fields and migrations before enforcing the constraint.

### 4.3. Redis: `SET NX` Is a Conditional Outcome, Not a Duplicate Exception

~~~text
SET order:O-42 "PENDING" NX
~~~

`NX` tells Redis to **set the key only if it does not already exist**. Redis returns either success or non-application; an existing key **is not a MongoDB-style duplicate key exception**.

Java Lettuce example:

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

final class RedisCreateIfAbsent {
    private final RedisCommands<String, String> redis;

    RedisCreateIfAbsent(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    boolean create(String id) {
        String response = redis.set(
            "order:" + id,
            "PENDING",
            SetArgs.Builder.nx()
        );
        return "OK".equals(response);
    }
}
~~~

Normally an unmet `SET NX` returns `nil` (mapped to `null` by Lettuce's sync API), so `false` means **confirmed not created on this call**, not that a connectivity failure occurred. Redis errors must still propagate as exceptions/technical failures.

**Warning:** With TTL or eviction, a previously created key can vanish and later be recreated. Do not use a Redis cache as the **durable uniqueness authority** for payments or orders if the domain requires long-term retention across failovers.

### 4.4. Cassandra: Regular `INSERT` Behaves as an Upsert

In Cassandra, an `INSERT` with the same primary key **does not raise a duplicate key error by default** like relational or MongoDB unique indexes. It updates/overwrites the supplied columns under Cassandra's upsert semantics.

To insert a row **only if the primary key does not yet exist**, use a conditional write:

~~~sql
INSERT INTO orders (order_id, status, version)
VALUES ('O-42', 'PENDING', 1)
IF NOT EXISTS;
~~~

This is a **lightweight transaction (LWT)**; the result includes `[applied]`. `false` is not an infrastructure error, but an **unmet condition**. Cassandra does not support arbitrary unique constraints on non-primary-key columns via a simple Java annotation; enforcing uniqueness on another attribute requires designing dedicated key structures, conditional reservation/lookup tables, or an owning service with proper coordination.

### 4.5. Neo4j: Only a Uniqueness Constraint Defines a Unique Property

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE (o:Order {id: $orderId, status: "PENDING"});
~~~

If another `:Order` node already holds this `id`, `CREATE` raises a **constraint violation**, surfaced as an error by the Neo4j driver. Check the exact error codes and schema constraints for your **driver and database version**, rather than mapping every `ClientException` to 409.

`MERGE (o:Order {id:$orderId})` means "find or create," not "create new or fail on duplicate." Under high concurrency, a proper uniqueness constraint is still mandatory to avoid duplicate nodes. If the API must distinguish **CREATED** from **ALREADY_EXISTS**, design the query/result explicitly rather than inferring from `MERGE` not throwing.

## 5. CONDITION_NOT_MET: A Rejected Conditional Write Is an Expected Outcome

### 5.1. Three Distinct Examples

| Condition | When It Fails | Appropriate Business Outcome |
|---|---|---|
| `version == expectedVersion` | Another writer updated the record | **VERSION_CONFLICT** |
| `status == PENDING` | Order is already PAID/CANCELLED | **INVALID_TRANSITION** or already processed |
| `available >= requested` | Insufficient inventory | **INSUFFICIENT_STOCK**, not necessarily 500 |

These outcomes should not automatically be collapsed into `false` at the application layer. In particular, if a query checks both version and status, **a single `matchedCount=0` value does not reveal which condition failed**.

### 5.2. MongoDB: Filter and Update in One Operation

~~~javascript
db.orders.updateOne(
  {
    _id: "O-42",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
)
~~~

For a single document, MongoDB evaluates the **filter and update** as one atomic document-level operation. If multiple writers start from version 7, the first applied write causes subsequent writers' filters to no longer match.

Java:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoConditionalOrderWriter {
    private final MongoCollection<Document> orders;

    MongoConditionalOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean pay(String id, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", id),
                eq("version", expectedVersion),
                eq("status", "PENDING")
            ),
            combine(
                set("status", "PAID"),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
~~~

Here, `false` means **no document matched all three predicates at execution time**. Possible reasons:

- `_id` does not exist.
- `version` has changed.
- `status` is no longer `PENDING`.

If the API must distinguish 404 from 409, it can **re-read the record from the source** to provide a helpful reason. However, between the update and the re-read, data **can change again**; never treat the re-read as an atomic snapshot tied to the initial write. When exact snapshot classification is required, use a transaction or a query that returns state with verified guarantees.

### 5.3. Checking Inventory Inside the Same Operation

~~~javascript
db.inventory.updateOne(
  { _id: "SKU-A", available: { $gte: 2 } },
  { $inc: { available: -2 } }
)
~~~

This preserves the invariant **never decrement below zero** within one document, provided all authoritative write paths enforce the same rule. Splitting it into `read available → if enough → decrement` allows overselling under concurrency.

If **two SKUs across two documents** must be reserved together, a single `updateOne` cannot guarantee all-or-nothing execution; consider a properly configured MongoDB transaction or a reservation/saga pattern with recovery rules.

### 5.4. `matchedCount` and `modifiedCount` Are Not Interchangeable

| MongoDB Result Field | Meaning | Pitfall to Avoid |
|---|---|---|
| `matchedCount` | Number of documents matching the update filter | Using `0` to definitively claim the ID does not exist |
| `modifiedCount` | Number of documents whose contents changed per command semantics | Treating `0` as an error when `$set` writes the same value |
| `upsertedId` | ID of the inserted document during an upsert, if any | Assuming an upsert is always insert-only |
| Exception | Write error, connectivity, permissions, constraint... | Swallowing it and returning `matchedCount=0` |

A `$set: {status:"PAID"}` on a document already in `PAID` state can yield **matched 1, modified 0**. That differs from `matched 0`. When emitting an event meaning "transitioned from PENDING to PAID," filtering on `status=PENDING` and incrementing version provides stronger proof than checking `modifiedCount` alone.

## 6. Redis: Key Conditions, Sets, and Check-and-Write Scripts

### 6.1. Single Commands with Built-In Conditional Semantics

| Primitive | Unmet Condition Outcome | Meaning |
|---|---|---|
| `SET key value NX` | Does not write if key exists | Single-key create-if-absent |
| `HSETNX key field value` | Does not write if field exists | Hash-field create-if-absent |
| `SADD key member` | Returns 0 if member is already in Set | Unique membership addition |
| `SET key value XX` | Does not write if key is absent | Update-only based on key existence |
| `WATCH` + `MULTI`/`EXEC` | Transaction aborts if watched key changes | Optimistic concurrency over watched keys |

`SADD` returning 0 when a member already exists is **not a duplicate-key error** in every domain; if the goal is "ensure the vip tag is present," repeating it can count as success. If the API means "create a new membership and report whether it changed," 0 may map to `ALREADY_PRESENT`.

### 6.2. Redis Hash CAS Distinguishing Three Cases

Suppose `order:O-42` is a Redis Hash storing `version` and `status`. We want to:

- Return `-1` if **the key does not exist**.
- Return `0` if **the version mismatches**.
- Return `1` if **the update succeeds**.
- Return `-2` if the Hash exists but **is missing the version field**, indicating a schema error.

A Lua script can implement this:

~~~lua
-- KEYS[1] = "order:O-42"
-- ARGV[1] = expectedVersion as integer string
-- ARGV[2] = nextStatus
if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end

local currentVersion = redis.call('HGET', KEYS[1], 'version')
if currentVersion == false then
    return -2
end
if currentVersion ~= ARGV[1] then
    return 0
end

-- Increment with HINCRBY to use Redis integer arithmetic.
redis.call('HINCRBY', KEYS[1], 'version', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[2])
return 1
~~~

A Lua script executes without other client commands interleaving between its steps on the target server, closing the gap between **checking the version** and **writing the status** in that Hash.

**Limitations to understand:**

1. `version` must be a valid integer within Redis limits; if `HINCRBY` encounters a non-integer or overflow, the script raises an error. Never translate this error into "version conflict."
2. Redis scripts **do not roll back prior commands** if a later command inside the script fails. Validate inputs, order operations carefully, and test failure paths. In the example, `HINCRBY` runs before `HSET` so a version-increment error cannot happen after `status` has been overwritten.
3. Updating a Redis Hash in a script does not form a transaction with a source MongoDB record.
4. Redis Cluster imposes hash-slot constraints if a script accesses multiple keys.
5. A timeout after sending the script can still leave **UNKNOWN_OUTCOME** at the client. CAS with the old expectedVersion can help avoid double-applying, yet you must re-read or use a command ID to verify whether the previous call succeeded.

When Redis serves as a **cache**, `key missing` can also stem from expiration or eviction. Never treat it as proof that the order is absent from the authoritative database.

## 7. Cassandra: LWT `[applied]` Is Not a Network State

### 7.1. No Default Duplicate-Key Exception on Regular INSERT

Cassandra normally treats `INSERT` on an existing primary key as an **upsert**. To reject creation when the row already exists:

~~~sql
INSERT INTO orders (order_id, status, version)
VALUES ('O-42', 'PENDING', 1)
IF NOT EXISTS;
~~~

To update only when the version matches:

~~~sql
UPDATE orders
SET status = 'PAID', version = 8
WHERE order_id = 'O-42'
IF version = 7;
~~~

Both statements use **lightweight transactions (LWT)** and return `[applied]`. `false` means the condition was not satisfied on a confirmed operation; it **is not a network exception**. LWT incurs coordination overhead and contention, so do not replace ordinary writes with LWT unless an invariant requires it.

### 7.2. Java Driver 4.x: Reading Conditional Results

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraConditionalCreator {
    private final CqlSession session;
    private final PreparedStatement insert;

    CassandraConditionalCreator(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO orders (order_id, status, version) " +
            "VALUES (?, ?, ?) IF NOT EXISTS"
        );
    }

    boolean create(String orderId) {
        var statement = insert.bind(orderId, "PENDING", 1L)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
        Row row = session.execute(statement).one();
        if (row == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
~~~

This code assumes table `orders(order_id text PRIMARY KEY, status text, version bigint)` exists and the session is configured with the appropriate keyspace and local datacenter. `LOCAL_QUORUM`/`LOCAL_SERIAL` are conditional illustrative choices, **not universal defaults for every topology**.

If the client encounters `UnavailableException`, timeouts, or coordinator failures, **no confirmed LWT result exists** to conclude `[applied]=false`. Once a request is sent, certain errors can leave an uncertain state; verify via an authoritative read and an idempotency protocol before repeating commands with side effects.

### 7.3. Distinguishing Missing Rows from Unmet Conditions

For `UPDATE ... IF version = 7`, if the row does not exist, the condition also fails. `[applied]=false` alone does not tell the caller whether to return **404** or **409**. A subsequent `SELECT` can aid classification, though state may change between operations.

Cassandra LWT enforces conditions within **its supported data scope and protocol**, not across arbitrary partitions or external databases as a general ACID transaction. If uniqueness by `email` is needed when the primary key is `user_id`, design an ownership/unique-reservation structure; do not rely on an unguarded `SELECT WHERE email` followed by `INSERT` to stop races.

## 8. Neo4j: Absent Nodes, Unique Constraints, and Transaction Conflicts

### 8.1. Finding No Node Is Not a Cypher Query Error

~~~cypher
MATCH (o:Order {id: $orderId})
RETURN o.status AS status, o.version AS version;
~~~

When no node matches, Cypher returns **0 records**. A repository/adapter can map this to `Optional.empty()`. Conversely, `Result.single()` throws when there is not exactly one record; that is a consequence of **calling an API expecting one record**, not evidence of database failure.

### 8.2. Unique Constraints and Creation

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE (:Order {
    id: $orderId,
    status: "PENDING",
    version: 1
});
~~~

With the constraint in place, two writers cannot both commit `:Order` nodes with the same `id`. One writer receives a **constraint violation**. The adapter should translate the error to `DUPLICATE_KEY` only when **the specific business constraint guarded by the operation** is violated. Other Cypher errors, permission errors, or transient failures must keep their true classification.

`MERGE` matches an existing node or creates one if absent. When an API requires "create only," using `MERGE` without distinguishing match vs. create branches can cause duplicate requests to appear newly created. Under concurrent creation, uniqueness constraints remain essential.

### 8.3. Conditional Updates: Do Not Over-Infer from Plain `WHERE`

A query such as:

~~~cypher
MATCH (o:Order {id: $orderId})
WHERE o.version = $expectedVersion
SET o.status = $nextStatus, o.version = o.version + 1
RETURN o.version AS newVersion;
~~~

returns 0 records when no node matches the condition at query evaluation time. However, with **concurrent transactions**, verify Neo4j's/the driver's **lock acquisition, read-write ordering, and isolation** for that exact query shape. Never assume a `WHERE o.version` preceding `SET` provides linearizable CAS across all concurrent schedules.

If strict CAS is required, use framework-supported optimistic locking (e.g., persistence-layer versioning), or a transaction with **explicit locking and post-lock version checks** aligned with your version's documentation; test two concurrent writers sharing the same expected version. Never substitute Java `synchronized` when running multiple application instances.

Neo4j driver managed transaction callbacks may retry transient errors. **Never send emails or charge external payment gateways inside the callback** unless those side effects have proper idempotency and coordination; callbacks can execute more than once.

## 9. Comparing Driver Signals and Business Meanings

| Need | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Read non-existent ID | `.first() == null` | Empty `GET`/hash field | `ResultSet.one() == null` | `MATCH` returns 0 rows |
| Create already-existing key | Duplicate key 11000 with unique index/`_id` | `SET NX` does not apply | `INSERT ... IF NOT EXISTS` returns `[applied]=false` | Constraint violation on duplicate unique `CREATE` |
| Add already-present element | `$addToSet` may not modify document | `SADD` returns 0 | Set collection or dedicated model; LWT if guard needed | `MERGE` matches or model relationship constraint |
| Update with stale expectedVersion | `matchedCount=0` when filter mismatches | CAS script/`WATCH` returns condition code | `UPDATE ... IF version` returns `[applied]=false` | Appropriate transaction/optimistic lock logic; 0 rows or exception per API |
| Lagging read-model cases | Depends on read preference/concern | Cache miss/stale, TTL, eviction | Consistency level and projection lag | Routing/bookmarks and projection lag |
| Infrastructure failure | Mongo driver exception | Redis/Lettuce exception | Cassandra driver exception | Neo4j driver exception |

This table shows **signal categories**, not a guarantee that every driver version uses a single exception class. With Spring Data, driver-level exceptions may be **translated into Spring's abstraction exceptions**. Catch and map only types verified through integration testing.

## 10. A Unified Java Result Type Without Losing Semantics

Designing a port at the application boundary decouples domain logic from `matchedCount`, `[applied]`, or `SET NX`, yet **must not erase distinct business states**.

~~~java
// Java 17+, using records and sealed interfaces to express outcomes.
sealed interface ChangeResult {
    record Applied(long newVersion) implements ChangeResult {}
    record NotFound() implements ChangeResult {}
    record VersionConflict(long currentVersion)
        implements ChangeResult {}
    record InvalidTransition(String currentStatus)
        implements ChangeResult {}
}

sealed interface CreateResult {
    record Created(String id) implements CreateResult {}
    record AlreadyExists(String id) implements CreateResult {}
    record AlreadyApplied(String id) implements CreateResult {}
}

interface OrderCommands {
    CreateResult create(String commandId, String orderId);

    ChangeResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}
~~~

**Infrastructure failures must not be stuffed into `NotFound` or `VersionConflict`**. Represent them via categorized exceptions or an `Outcome` union that includes failure variants depending on architectural style. What matters is giving domain code accurate information to decide correctly.

### 10.1. Never Fabricate `currentVersion` When the Driver Doesn't Return It

For example, a MongoDB conditional update only returns `matchedCount=0`. To build `VersionConflict(currentVersion)`, the adapter would have to re-read the document. If that re-read fails or the document changed in between, **never fill in version 0** and present it as verified state.

An alternative design is:

~~~java
sealed interface ConditionalOutcome {
    record Applied(long newVersion)
        implements ConditionalOutcome {}
    record ConditionFailed()
        implements ConditionalOutcome {}
}
~~~

The application can then explicitly re-read to classify when required. This is more honest when the store can only prove **the condition did not match**, not the exact reason why.

### 10.2. Do Not Use `catch (Exception)` to Return Empty Data

~~~java
// Wrong: silently turns timeouts, schema errors, and permission errors into 404.
try {
    return orderReader.findById(orderId);
} catch (RuntimeException ex) {
    return java.util.Optional.empty();
}
~~~

Technical failures must be logged/traced safely and propagated to the error handler. Return `Optional.empty()` only when the query **completed validly** and found no record along the defined read path.

## 11. Translating to HTTP Status Codes and API Contracts

HTTP statuses are an external representation layer, not a substitute for domain outcomes. Reference matrix:

| Scenario | Suggested HTTP Status | Applicability Conditions |
|---|---|---|
| `GET /orders/{id}` absent at source | **404 Not Found** | Caller is authorized to query and read policy supports the conclusion |
| `POST /orders` creates new order | **201 Created** | Resource genuinely created; include `Location` when appropriate |
| `POST` with existing ID and different content | **409 Conflict** | Uniqueness or business-key conflict |
| Repeated same idempotency key, matching payload | **200/201** per idempotent contract | Return stored result; do not execute business logic twice |
| `PUT/PATCH` with stale expectedVersion | **409 Conflict** or **412 Precondition Failed** | 412 is especially suited when clients send HTTP preconditions like `If-Match` |
| Invalid state transition | **409** or appropriate domain error | Distinguish from version conflict via error code |
| Out of stock | **409/422** per contract | Business rejection, not 500 |
| Database timeout/unavailable | **503 Service Unavailable** or suitable error | Write may already have been applied; consider `Retry-After` |
| Caller lacks permission | **403** or **404** if existence must be hidden | Authorization policy must stay consistent without leaking data |

`PATCH` returns `204` on successful updates without a body; for new versions, return an `ETag` or version field. When using `If-Match`, HTTP **412** signals an unmet precondition; **428 Precondition Required** fits when an endpoint mandates a precondition header that the caller omitted.

### 11.1. Machine-Readable Error Payloads

~~~json
{
  "type": "https://api.example.internal/problems/order-version-conflict",
  "title": "Order version conflict",
  "status": 409,
  "code": "ORDER_VERSION_CONFLICT",
  "detail": "The order was updated by another operation.",
  "traceId": "trace-placeholder",
  "retryable": false
}
~~~

This is a **custom-defined template** modeled after Problem Details structure. Never expose raw database errors, connection strings, index keys containing PII, SQL/CQL/Cypher statements, or stack traces in API responses.

**`retryable=false` for the stale request/version** does not stop the user from reloading fresh state and submitting a **new command with the updated version** after re-checking business rules.

### 11.2. Separating Error Codes in Telemetry

~~~text
ORDER_NOT_FOUND
ORDER_ALREADY_EXISTS
ORDER_CONDITION_NOT_MET
ORDER_VERSION_CONFLICT
ORDER_INVALID_TRANSITION
STORE_UNAVAILABLE
WRITE_OUTCOME_UNKNOWN
~~~

A stable error-code taxonomy helps clients far more than forcing them to parse driver `message` strings that vary across releases.

## 12. Post-Write Timeouts: When the Outcome Falls Outside Those Three Groups

### 12.1. Missing ACK Does Not Mean Uncommitted

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as Database
    C->>DB: Create O-42 (commandId=cmd-77)
    DB->>DB: Commit order creation
    DB--xC: Response lost due to timeout
    Note over C: Unknown whether server created it
    C->>DB: Retry same commandId / Query status
    DB-->>C: Previously applied or verification result
~~~

A network/driver timeout can happen **before the server receives the command** or **after the server executes it but the response is lost**. Never arbitrarily return `NOT_FOUND`, `DUPLICATE_KEY`, or `CONDITION_NOT_MET` without proof.

### 12.2. Idempotency Keys and Command Lookup

For `POST /payments` or order creation with side effects, store a stable `commandId` alongside the business mutation inside the **same source transaction**, backed by a matching unique index/constraint.

On a repeated call:

1. If a completed result exists **for the same command and payload**: return the stored result.
2. If the command ID was used with a different payload: reject as a key conflict without producing new side effects.
3. If the command is currently in progress: return pending status or wait within a deadline.
4. If no command exists: execute using an atomic guard in the source store.
5. If verification fails due to system errors: keep `UNKNOWN_OUTCOME` and reconcile.

**Using Redis `SET NX` alone to claim idempotency before writing to MongoDB is not a transaction**: the process can crash after claiming and before creating the order, causing retries to be wrongly blocked. Design recoverable/reconcilable states or store the idempotency record within the same source transaction whenever possible.

### 12.3. Retry Safety by Command Type

| Command | Unconditionally Retryable? | Reason |
|---|---|---|
| Pure read | Usually bounded-retryable on transient errors | No write side effects, though still needs a deadline |
| `SET value` on fixed key | Value-idempotent, subject to side effects/TTL | Must still consider TTL, versions, and concurrent overwrites |
| Mongo `$inc`, Redis `INCR` | **No** | Resending can double-increment |
| Cassandra counter update | **No** if exact counting is required | Addition is not idempotent |
| Create-if-absent | Protected by uniqueness guard, still needs result interpretation | First attempt may have succeeded before timing out |
| CAS by expectedVersion | Prevents re-applying on stale version, yet retry reports conflict | Must distinguish original command from a competing writer |
| Neo4j managed transaction callback | Driver may retry callback per error class | Never place non-idempotent external side effects inside |

Receiving `DUPLICATE_KEY` on a retry **may** prove the first attempt created the resource, or that another caller created the same key. Emit **ALREADY_APPLIED** only after verifying command identity and payload per contract.

## 13. Read Consistency and Concurrency Change How Errors Are Interpreted

### 13.1. "Not Found" on a Replica May Just Be Stale Data

MongoDB read preference may route to a secondary; Cassandra consistency level determines how many replicas respond; Redis replicas/caches can lag; Neo4j graph projections may not have ingested an event yet. On eventual read models, `not found` can mean **not yet synchronized**, not absent from the source.

When an API accepts `minVersion` or a causal context, wait, fall back, or time out per contract—**never return stale data as guaranteed fresh success**.

### 13.2. A Single Re-Read Does Not Eliminate Races

~~~text
T1: UPDATE WHERE version=7 -> matchedCount=0
T2: SELECT order -> version=8, status=PAID
T3: Another writer updates -> version=9, status=SHIPPED
T4: API returns "currentVersion=8"
~~~

The state read at T2 is only an observed snapshot **at T2**, not a guarantee that state stayed frozen until T4. If a client submits a new update based on version 8, that next operation must still use CAS.

### 13.3. A Conditional Result Alone May Not Explain the Cause

Filter example:

~~~text
filter = id=O-42 AND status=PENDING AND version=7
matchedCount = 0
~~~

You cannot tell whether:

- The ID does not exist.
- Status became `CANCELLED`.
- Version became 8 while status stayed `PENDING`.
- The record was deleted and recreated recently.

When an API needs a very specific code, re-reading + domain inspection improves UX; for financial actions or strict safety invariants, adopt a transaction/conditional design or command-status model that avoids over-claiming.

### 13.4. Indexes and Unique Constraints Determine Behavior

In MongoDB and Neo4j, **without a unique constraint** or with a mis-scoped index, "duplicates" might not be rejected at all. Cassandra's primary key defines row uniqueness per key, yet regular inserts upsert; Redis `NX` guards single-key existence but does not enforce uniqueness across multiple keys or expired TTLs.

Always design indexes and constraints before deciding how to catch errors and report conflicts.

## 14. Reliability of Exception Translation

### 14.1. Catch Specific Errors; Do Not Classify by Message Strings

Rely on **exception types, stable error codes, or command results** documented by the driver/framework—never string-match `"duplicate key"` or `"timeout"`, since messages can change.

MongoDB example:

~~~java
catch (com.mongodb.MongoWriteException e) {
    if (e.getError().getCode() == 11000) {
        // Unique constraint conflict.
        // May need to inspect which constraint/key was violated.
    } else {
        throw e;
    }
}
~~~

This snippet is **one catch fragment** illustrating classification; under Spring Data, the error may already be translated to `DuplicateKeyException`. Bulk operations throw different exception types. Cassandra LWT `[applied]=false` is a **result**, with no exception to catch; Redis `SET NX` behaves similarly.

### 14.2. Do Not Retry Every "Conflict"

A version conflict often means another caller legitimately modified the record, not a transient infrastructure glitch. Retrying with the stale version will keep failing and add load.

A deadlock or transient transaction error may allow retrying the **entire transaction per driver guidance**, provided external side effects are decoupled. Uniqueness errors caused by users submitting duplicate data are not cured by retries unless the command is verified as a replay of an earlier submission.

### 14.3. Error Security Boundaries

Never disclose that another user's email, account number, or resource exists if privacy policies require concealment. APIs can return generic messages while internal logs capture **PII-free error codes** and correlation IDs under access control.

Never log `connectionString` values with credentials, raw exceptions carrying sensitive values, full key/index values, or payment payloads. Mapping 403 to 404 to hide resource existence is an **authorization policy**, not an excuse to swap database errors out of convenience.

## 15. Integrating with Outbox and Events to Avoid Duplicate Business Actions

A state-changing command can simultaneously write an **outbox event inside the source transaction**. If the command is rejected due to a version conflict, **`OrderPaid` must not be emitted** as if it committed.

~~~mermaid
flowchart TD
    A["Command PayOrder O-42"] --> B{"CAS on status/version"}
    B -- "APPLIED" --> C["Commit Order + Outbox event"]
    B -- "CONDITION_NOT_MET" --> D["Do not emit OrderPaid; return conflict"]
    B -- "Exception/timeout" --> E["Inspect outcome by commandId"]
    C --> F["Relay publishes event at least once"]
    F --> G["Consumer deduplicates and updates projection"]
~~~

When a transaction spans `orders` and `outbox`, both must commit together under a supported topology/configuration. Redis/Cassandra/Neo4j consumers may lag behind and receive duplicate events. **Never return 404 from Redis just because a projection key hasn't appeared yet** for a committed source order.

For `OrderStatusChanged(version=8)`, a latest-state consumer applies updates atomically only when the incoming version is newer for that aggregate; timeline consumers preserving all valid events must deduplicate by event ID rather than discarding out-of-order events.

## 16. Testing the Three States and Misleading Edge Cases

### 16.1. Integration Matrix

| Scenario | Expected Outcome | What to Observe |
|---|---|---|
| Read never-created ID at source | NOT_FOUND | Driver returns empty, no exception |
| Redis key expired by TTL while MongoDB retains record | Cache miss, fallback succeeds | No false 404 |
| Two clients concurrently create same ID | One create applies, one gets conflict/condition failed | Unique index/NX/LWT/constraint actually enforces guard |
| Cassandra regular insert twice with same key | No default duplicate error | Verify upsert semantics |
| Two clients with same expectedVersion=7 | Only one conditional update applies per invariant | No lost update |
| Order already `PAID`, client requests `PENDING→PAID` | INVALID_TRANSITION/ALREADY_APPLIED per command identity | No duplicate payment/event |
| `$set` with identical existing value | matched 1, possibly modified 0 | Not mistaken for not found |
| MongoDB driver disconnects during insert | Technical/unknown outcome | Never silently converted to duplicate or not found |
| Cassandra LWT returns `[applied]=false` | Condition not met | Not logged as a network error |
| Neo4j has constraint and two writers run `CREATE` | One writer rejected by constraint | No duplicate nodes created |
| Cache/replica returns stale data | Follow read policy, fallback, or signal stale | No false RYW promises |
| MongoDB missing field/wrong type | Schema/data error or migration | Never converted into `Optional.empty` |

### 16.2. Testing Concurrency Properly

A purely sequential test:

~~~text
create O-42 -> success
create O-42 -> duplicate
~~~

**does not prove** race protection. Add tests where two writers wait at a barrier, fire concurrent creates/updates, and verify the final record count and outcome history. With multiple app instances, run tests across distinct connections; a `synchronized` block in one JVM will not protect other instances.

If you test Neo4j or MongoDB races on a single-node setup, do not assume failover/clustered deployments share identical properties. Add tests matching real topology, read concerns, transactions/sessions, and retry policies.

### 16.3. Testing Unknown Outcomes with Fault Injection

Inject faults **after the server may have committed but before the client receives the ACK** in a controlled test environment. Verify:

- The client preserves `UNKNOWN_OUTCOME`, never returning 404.
- Retrying with the same `commandId` causes no second write effect.
- The command outcome remains lookup-able after a restart.
- Outbox events and read models generate no duplicate side effects.
- Retry counts, timeouts, conflicts, and recovery times are observable.

This tests reliability design; it complements—rather than replaces—performance and functional tests.

## 17. Observability, Alerting, and Operational Workflows

### 17.1. Essential Metrics

| Metric | Purpose |
|---|---|
| `read_not_found_total` | Rate of not-found queries, separated by cache vs. source |
| `unique_conflict_total` | Key conflicts by operation/constraint |
| `conditional_not_applied_total` | Rate of unapplied CAS/LWT operations |
| `idempotent_replay_total` | Repeated commands recognized and replayed |
| `unknown_write_outcome_total` | Writes with uncertain outcomes due to timeouts |
| `store_timeout_total` | Connectivity or deadline failures, kept separate from not found |
| `repository_latency_p95/p99` | Detecting contention and store bottlenecks |
| `projection_lag_p95/p99` | Separating "absent from cache" from "not yet synced" |

Use only bounded-cardinality metric labels: `database`, `operation`, `result`, and `constraint` when constraint names are static. Never put `orderId`, `userId`, or emails into metric tags.

### 17.2. When 404s or Conflicts Spike Unexpectedly

A spike in `NOT_FOUND` can stem from routing errors, wrong-tenant queries, cache evictions, projection lag, or clients requesting invalid IDs. Do not jump to concluding data loss.

A spike in duplicates can come from post-timeout client retries, broken idempotency keys, or bot replay. A spike in `CONDITION_NOT_MET` may reflect genuine contention (multiple actors editing the same order), stale UI versions, or flawed state-transition logic.

Investigation steps:

1. Separate **source reads** from **cache/read-model reads**.
2. Inspect command/event IDs and traces without exposing PII.
3. Compare inbound request volume, retries, timeouts, and error distributions.
4. Check indexes/constraints, replica lag, connection pools, and transaction contention.
5. Reproduce races/timeouts in a controlled environment with test data.

## 18. Applied Exercise: Ordering Under Concurrent Load

**Context:** A Java service handles 2,000 requests/sec. MongoDB is the authoritative order store; Redis caches orders; Cassandra stores timelines; Neo4j maintains `Customer-BOUGHT-Product` relationships. Two users may submit order creation requests with the same `externalOrderId`. Another user may attempt payment with a stale version; some requests time out over the network.

**Tasks:**

1. Define `NOT_FOUND`, `DUPLICATE_KEY`, and `CONDITION_NOT_MET` against the **authoritative source**, not the cache.
2. Design a unique index on `tenantId + externalOrderId` in MongoDB. If the same `externalOrderId` is permitted across two tenants, how should `_id` be structured?
3. Write an `updateOne` checking `status=PENDING`, `version=4`, updating to `PAID` and incrementing version. Explain `matchedCount=0`.
4. When `GET order` on Redis returns empty while MongoDB holds the record, which API status should be returned and why?
5. With Redis `SET NX`, distinguish an existing-key result from a connection timeout.
6. In Cassandra, explain why regular `INSERT` does not report duplicates; show how to use `IF NOT EXISTS` and read `[applied]`.
7. In Neo4j, add an Order identity constraint and describe how two transactions running `CREATE` with the same ID are handled.
8. Design an idempotency strategy for `PayOrder(commandId=cmd-77)`: after a timeout, what must be checked before retrying?
9. Choose HTTP status codes for not found, duplicate, stale version, and unavailable; specify when 412 applies.
10. Draft a test matrix covering **concurrent creation, version contention, cache miss, post-commit timeout, and duplicate events**.

### Suggested Solution Approach

- MongoDB decides whether an order exists and is paid; a Redis miss triggers fallback/cache refresh. Never return `404` based solely on Redis.
- `_id` can be a tenant-scoped composite key or another globally unique ID; `{tenantId:1,externalOrderId:1}` with `unique:true` guards the business key.
- MongoDB condition: `{_id:id,status:"PENDING",version:4}` with update `{$set:{status:"PAID"},$inc:{version:1}}`. `matchedCount=0` does not distinguish missing ID from failed predicate.
- Redis `SET NX` returns non-applied when the key exists; connectivity errors throw exceptions rather than returning that same outcome.
- Cassandra `IF NOT EXISTS` returns `[applied]=false` when the row exists, whereas timeouts after sending LWT must be treated as uncertain outcomes.
- Neo4j uniqueness constraints prevent duplicate nodes; only matching constraint violations map to duplicate business keys.
- After a payment timeout, look up `commandId` at the source/payment provider instead of initiating a new payment attempt.
- API can use **404**, **409**, **412** when `If-Match` fails, and **503** when a store is unavailable; domain error codes in responses must be explicit.

## 19. Implementation Checklist

1. **Authoritative source:** Which store/read policy establishes `NOT_FOUND`?
2. **Unique constraints:** Are tenant scoping, primary keys, and optional fields configured accurately?
3. **Creation path:** Have unguarded check-then-insert patterns been eliminated?
4. **Conditional writes:** Are filters/conditions in the **exact same command** as the update?
5. **Driver results:** Are non-applied results separated from network/schema/permission exceptions?
6. **Accurate classification:** Do matched counts or LWT applied flags provide enough proof to distinguish 404 from 409?
7. **Idempotency:** Are stable command IDs and payload checks enforced on retry?
8. **Unknown outcomes:** After timeouts, does the system look up/reconcile instead of blindly retrying?
9. **Cache/replicas:** Are cache misses and stale reads handled per the consistency contract?
10. **HTTP:** Are 404, 409, 412, and 503 cleanly separated with secure error responses?
11. **Observability:** Are not-found, duplicate, condition-failed, retry, p99, and projection-lag metrics tracked?
12. **Concurrency tests:** Have dual writers, failovers, and lost post-commit ACKs been tested?

## 20. Key Takeaways

**Not found** describes observing absent data along a read path; **duplicate key** describes violating a uniqueness constraint on write; **unmet update condition** describes a precondition that failed when the operation ran. These are three distinct states, and **timeouts or infrastructure errors must never be disguised as any of the three**.

When Java applications access **MongoDB, Redis, Cassandra, and Neo4j**, leverage each engine's native primitives: unique indexes/constraints, `SET NX`, LWT, CAS/versioning, and transactions where appropriate. Design ports and adapters to translate results faithfully, protect invariants with **atomic check-and-write operations**, preserve idempotency across retries, and declare read consistency explicitly. A reliable API must **return the true reason, never duplicate business effects, and recover cleanly when commit state is uncertain**.
