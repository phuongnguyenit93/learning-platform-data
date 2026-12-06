# Full Record Replacement vs. Partial Update

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **full replacement** from **partial update** in terms of business semantics and storage operations.
- Precisely define how to handle missing fields, `null` values, default values, empty lists, and server-managed attributes.
- Use the corresponding capabilities of MongoDB, Redis, Cassandra, and Neo4j in Java applications while recognizing differences in atomicity and deletion.
- Prevent **lost updates**, overwriting unrelated fields, generating tombstones, stale caches, and duplicate side effects on retry.
- Choose a read/write and testing strategy aligned with consistency, performance, and scalability requirements.

## 1. Two Ways to Update the Same Object

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL stores across document, key-value, wide-column, and graph models using drivers for MongoDB, Redis, Cassandra, and Neo4j. The same requirement to "edit an order" can be implemented very differently depending on the store and API contract design.

Suppose the system stores an order:

~~~json
{
  "id": "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0117",
  "status": "NEW",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"],
  "total": "250000.00",
  "version": 7
}
~~~

The user wants only to change `status` from `NEW` to `CONFIRMED`. There are two ways to express this:

**Full replacement:** sends a complete representation of the entity, including unchanged fields. Example:

~~~json
{
  "id": "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0117",
  "status": "CONFIRMED",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"],
  "total": "250000.00",
  "version": 8
}
~~~

**Partial update:** describes only the fields or operations to change:

~~~json
{
  "status": "CONFIRMED"
}
~~~

Both payloads can reach the same final state when there are no concurrent changes, but **input contracts, data-loss risks, and execution mechanisms differ**.

| Perspective | Full replacement | Partial update |
| --- | --- | --- |
| Intent | Provide the new state of the entire entity/resource | Change only the specified fields or operations |
| Omitted fields | May be removed or set according to replacement rules | Usually preserved |
| Data volume | Often requires reading and sending more fields | Usually sends less data |
| Overwrite risk | High if replacing from a stale copy | Touches fewer fields, though same-field conflicts remain possible |
| Business fit | Snapshot synchronization, full replacement forms | Status transitions, updating a few attributes, adjusting counters |
| Store mechanism | MongoDB `replaceOne`; Redis `SET` whole value; Neo4j replacing property map | MongoDB `$set`/`$unset`; Redis `HSET`/`HDEL`; Cassandra column update; Neo4j `SET +=` |

Key point: **full replacement and partial update are operation semantics, not merely payload size**. An API that sends full JSON but extracts only a few fields to update is still a partial update semantically. Conversely, a full replacement operation may still have to preserve system attributes and invariant constraints per domain policy.

## 2. Defining Semantics at the API Boundary

### 2.1. PUT and PATCH Have Different Contracts

In HTTP, `PUT /orders/{id}` typically carries the semantics of replacing the target resource's state with the submitted representation, within the scope of what the API allows replacing. `PATCH /orders/{id}` sends a set of changes to apply to the current state. You must specify clearly which resource fields are editable and how omitted fields are interpreted.

~~~http
PUT /api/orders/d2c0f959-d9a6-4307-a44e-aa1396d0501c
Content-Type: application/json
If-Match: "7"

{
  "orderNo": "SO-2026-0117",
  "status": "CONFIRMED",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"]
}
~~~

~~~http
PATCH /api/orders/d2c0f959-d9a6-4307-a44e-aa1396d0501c
Content-Type: application/merge-patch+json
If-Match: "7"

{
  "status": "CONFIRMED"
}
~~~

`If-Match` in the example expresses a **version condition** in the API contract; how the ETag is generated and mapped to the database `version` is decided by the server. `PUT` is **idempotent** by HTTP method intent, though that does not make every application side effect harmless when repeated. `PATCH` is not idempotent by default: it depends on the operations inside the patch.

**Important:** a `PUT` request must not be allowed to arbitrarily modify `tenantId`, technical IDs, finalized totals, or server-managed attributes. Resource design and editable-field allowlists must be defined explicitly.

### 2.2. Absent Fields, `null`, and Real Values

Suppose `note = "Giao trong giờ hành chính"`; the API's PATCH policy states:

| PATCH Payload | Meaning |
| --- | --- |
| `{}` | No change |
| `{"note":null}` | Clear/delete note |
| `{"note":""}` | Set note to empty string, if validation allows |
| `{"note":"Gọi trước 10 phút"}` | Assign new text |
| `{"tags":[]}` | Replace tag list with an empty list |
| `{"enabled":false}` | Turn off feature; must not be treated as "missing" |
| `{"retryCount":0}` | Set counter to 0; must not silently fall back to old value |

In **JSON Merge Patch** (RFC 7396), `null` on an object member means **remove that member**. When you need to distinguish "set to JSON null" from "delete member", choose **JSON Patch** (RFC 6902):

~~~json
[
  {"op":"replace","path":"/note","value":null},
  {"op":"remove","path":"/tags/0"}
]
~~~

These two operations have different effects, provided the target paths exist per JSON Patch rules. If building a custom PATCH API instead of a standard format, publish explicit rules for `null`, missing fields, arrays, and operation order.

**Defaults normally apply only on creation.** For instance, `enabled` defaulting to `true` at order creation does not mean a PATCH omitting `enabled` should reset it to `true`. If the source currently has `enabled=false`, a PATCH changing `note` must keep `false`.

### 2.3. Replacing from a Stale Snapshot Can Lose Data

Suppose both A and B read version 7:

~~~text
             Snapshot version 7
            /                  \
           v                    v
A: change note             B: change status
           \                    /
            \                  /
   A replaces all -> version 8
   B replaces old snapshot -> overwrites A's note
~~~

This is a **lost update**. Two requests edit different fields, yet B sends back the whole record read prior to A's update, accidentally restoring the old `note` value.

Partial update avoids overwriting fields absent from the patch, yet **does not eliminate all conflicts**. If A and B both modify `status`, the later request can still overwrite the earlier one. Invariants such as "a delivered order cannot revert to NEW" must be enforced via conditional updates, versions, or transactions.

## 3. Designing Update Commands in Java

### 3.1. Do Not Let a Nullable POJO Lose PATCH Intent

A type like:

~~~java
record PatchOrderRequest(String status, String note) {}
~~~

cannot distinguish `{}` from `{"note":null}` if both deserialize to `note == null`. You cannot tell whether the caller wants to **keep** or **delete** the note.

A representation with all three states:

~~~java
enum ChangeKind {
    UNCHANGED, CLEAR, SET
}

record FieldChange<T>(ChangeKind kind, T value) {
    static <T> FieldChange<T> unchanged() {
        return new FieldChange<>(ChangeKind.UNCHANGED, null);
    }

    static <T> FieldChange<T> clear() {
        return new FieldChange<>(ChangeKind.CLEAR, null);
    }

    static <T> FieldChange<T> set(T value) {
        if (value == null) {
            throw new IllegalArgumentException("Use clear for null");
        }
        return new FieldChange<>(ChangeKind.SET, value);
    }
}

record OrderPatch(
        FieldChange<String> status,
        FieldChange<String> note,
        FieldChange<java.util.List<String>> tags) {}
~~~

Example parsing `note` from Jackson `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

static FieldChange<String> parseNote(JsonNode payload) {
    if (payload == null || !payload.isObject()) {
        throw new IllegalArgumentException("Object expected");
    }
    JsonNode node = payload.get("note");
    if (node == null) {
        return FieldChange.unchanged();
    }
    if (node.isNull()) {
        return FieldChange.clear();
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException("note must be a string or null");
    }
    return FieldChange.set(node.textValue());
}
~~~

`JsonNode.get(...) == null` means **the member is absent**; `isNull()` is an explicit JSON null. An empty string is still `SET("")`. Because `status` is required, validation can **forbid CLEAR** even while allowing CLEAR on `note`.

### 3.2. Intent-Oriented Port Instead of Generic `save`

~~~java
import java.time.Instant;
import java.util.UUID;

record TenantId(String value) {}
record OrderId(UUID value) {}

record OrderSnapshot(
        OrderId id, TenantId tenant,
        String status, String note, long version,
        Instant updatedAt) {}

sealed interface UpdateOutcome
        permits UpdateApplied, UpdateNotMatched {}

record UpdateApplied(long newVersion) implements UpdateOutcome {}
record UpdateNotMatched() implements UpdateOutcome {}

interface OrderCommandPort {
    UpdateOutcome replaceEditableFields(
            TenantId tenant,
            OrderId id,
            long expectedVersion,
            OrderSnapshot replacement);

    UpdateOutcome patch(
            TenantId tenant,
            OrderId id,
            long expectedVersion,
            OrderPatch changes);
}
~~~

The interface uses Java 17 to illustrate the contract. `UpdateNotMatched` intentionally **avoids concluding** that the record does not exist, because a 0-row update could mean wrong tenant, wrong ID, or stale version. The application service must classify it as not found, forbidden, or conflict according to security policies and the API contract.

In practice, `replacement` should be a **DTO containing only replaceable fields**, not a verbatim copy of all stored fields. `UpdateApplied` reflects a conditional update succeeding, while returned data can come from `findOneAndUpdate` or a read path with matching consistency requirements.

## 4. MongoDB: `replaceOne` and `updateOne` Differ Fundamentally

MongoDB documents illustrate this difference most starkly.

### 4.1. `replaceOne`: Replace the Entire Replaceable Document

Suppose the source document is:

~~~javascript
{
  _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  tenantId: "shop-a",
  status: "NEW",
  note: "Giao trong giờ hành chính",
  tags: ["priority"],
  version: NumberLong(7)
}
~~~

Operation:

~~~javascript
db.orders.replaceOne(
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    status: "CONFIRMED",
    tags: ["priority"],
    version: NumberLong(8)
  }
);
~~~

After replacement succeeds, the new document **no longer has the `note` field**, because it was omitted from the replacement. Understand this behavior before passing a client-received DTO directly as a replacement. `_id` is immutable in MongoDB: an existing `_id` cannot be changed via replacement. Internal fields such as `tenantId`, `createdAt`, and `version` must be preserved or reconstructed under strict control.

`replaceOne` accepts `upsert:true`, but editing flows should normally **keep upsert disabled** to avoid creating unintended new entities when the filter does not match. Replacing the whole document can also drop new fields added by another service version if the replacement was built from an older schema.

### 4.2. `updateOne`: Apply Only the Requested Operators

~~~javascript
db.orders.updateOne(
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

`note` and `tags` remain unchanged because they do not appear in the update operators. Key operators to know:

| Operator | Purpose | Caveat |
| --- | --- | --- |
| `$set` | Assign value to field/path | `$set: {note:null}` **stores BSON null**, does not remove the field |
| `$unset` | Remove field completely from document | Differs from setting `null` |
| `$inc` | Increment/decrement numeric value | Retrying may add multiple times without an idempotency check |
| `$addToSet` | Add element to array if no equivalent element exists | Does not enforce complex business ordering or object-key uniqueness |
| `$push` | Append element to array | Retries can introduce duplicates |
| `$pull` | Remove elements matching a condition | Condition must be precise when elements are subdocuments |
| `$setOnInsert` | Set values only when upsert actually inserts | Not applied to already-existing documents |

An update **on a single MongoDB document is atomic**. However, reading first and sending an update later is not automatically safe under contention. Place `version`, prior status, or business preconditions inside **the filter of the write operation itself**.

### 4.3. Implementing PATCH with the MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderPatchAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderPatchAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    UpdateResult patch(
            TenantId tenant, OrderId id,
            long expectedVersion, OrderPatch patch) {

        List<Bson> changes = new ArrayList<>();

        if (patch.status().kind() == ChangeKind.CLEAR) {
            throw new IllegalArgumentException("status cannot be cleared");
        }
        if (patch.status().kind() == ChangeKind.SET) {
            changes.add(Updates.set("status", patch.status().value()));
        }
        switch (patch.note().kind()) {
            case CLEAR -> changes.add(Updates.unset("note"));
            case SET -> changes.add(Updates.set("note", patch.note().value()));
            case UNCHANGED -> {}
        }
        switch (patch.tags().kind()) {
            case CLEAR -> changes.add(Updates.set("tags", List.of()));
            case SET -> changes.add(Updates.set("tags", patch.tags().value()));
            case UNCHANGED -> {}
        }
        if (changes.isEmpty()) {
            throw new IllegalArgumentException("Empty patch");
        }

        changes.add(Updates.inc("version", 1L));

        Bson filter = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()),
                Filters.eq("version", expectedVersion));
        return orders.updateOne(filter, Updates.combine(changes));
    }
}
~~~

This snippet assumes `_id` is a UUID stored **as a string**, `version` is an appropriate integer type, and all `FieldChange` values have been parsed and validated. `UpdateResult.getMatchedCount() == 0` indicates the filter did not match; it cannot by itself distinguish missing ID, wrong tenant, or stale version. `getModifiedCount() == 0` is not inherently an error either: setting identical values may leave content unchanged, though this example increments `version`.

For full replacement in Java, the driver provides `replaceOne(filter, replacement)`. Construct the replacement with **all fields that must be preserved**, enforcing immutable `_id` and the new version; never pass unvalidated request JSON directly as the replacement.

### 4.4. Updating Nested Documents and Arrays

Suppose:

~~~javascript
{
  shipping: {
    address: "Tầng 2",
    method: "STANDARD"
  }
}
~~~

Two distinct operations:

~~~javascript
// Change only one nested field; preserve shipping.method.
{ $set: { "shipping.address": "Tầng 3" } }

// Replace the entire shipping object; shipping.method is lost.
{ $set: { shipping: { address: "Tầng 3" } } }
~~~

When PATCHing an array, decide whether to **replace the whole array**, add/remove by element ID, or update by position. Updating by array index can hit the wrong element if ordering changes; use conditions/array filters where appropriate. Do not treat every array as a "map" that can automatically be merged field by field.

## 5. Redis: `SET` Overwrites the Value, `HSET` Updates Fields Only

Redis supports multiple data structures. What constitutes a "record" depends on how the application encodes its data.

### 5.1. Redis String Containing JSON: `SET` Is Full Value Replacement

~~~redis
SET nra:prod:orders:shop-a:o-117 "{\"status\":\"NEW\",\"note\":\"Giao trong giờ hành chính\"}" EX 600
~~~

If you want to change only `status`, the String type has no built-in operation to edit an arbitrary JSON field. If the client:

1. `GET`s the whole JSON,
2. decodes and modifies `status`,
3. `SET`s the whole new JSON,

another actor may modify `note` between steps 1 and 3, causing the later `SET` to overwrite their change. This is a **read-modify-write race**.

When concurrency control is genuinely required for read-modify-write, use `WATCH` + `MULTI`/`EXEC`, Lua scripts, or application-managed versioning. In Redis Cluster, multi-key operations must respect hash-slot constraints. You can also model the data as a Redis hash or use a JSON module if path-level updates are central.

### 5.2. Redis Hash: Individual Field Operations

~~~redis
HSET nra:prod:order-hash:shop-a:o-117 status NEW note "Giao trong giờ hành chính"

# Write status only, leaving note untouched.
HSET nra:prod:order-hash:shop-a:o-117 status CONFIRMED

# Delete the note field.
HDEL nra:prod:order-hash:shop-a:o-117 note
~~~

`HSET` on one or more fields in a single command is atomic in Redis for that command; however, **consecutive `HSET`/`HDEL` commands do not form a transaction**. Redis hashes have no distinct `null` type for fields; deleting a field with `HDEL` differs from storing the string `"null"`. Numeric, boolean, or array data requires explicit codecs/encoding conventions.

If you need to update JSON at a specific path using RedisJSON, `JSON.SET` with module-supported JSONPath can be used. That is a module feature whose availability and semantics must be verified against the deployed version; do not confuse it with basic `SET` on Redis strings.

### 5.3. `SET` Changes More Than Value: TTL Matters Too

When `SET` replaces a string key, TTL policy may change depending on command options. For example, plain `SET key value` **clears any existing TTL**, whereas `KEEPTTL` (where supported) preserves the current TTL. With hashes, `HSET` on a field of an existing key normally retains that key's TTL; the key's TTL still applies to the entire hash.

For caches, full-value replacement is acceptable when:

- The data has an **authoritative source** in MongoDB/Cassandra/Neo4j.
- The cache has a TTL and invalidation strategy.
- On cache error or expiration, the application reads back from the source.
- A stale cache is never used to decide financial invariants or access permissions.

Do not treat multiple Redis keys as a single atomic record unless the design has appropriate guarantees. Updating secondary indexes, order-code mappings, and content caches across multiple keys requires dedicated consistency handling.

## 6. Cassandra: Column Updates Have Different Semantics from Replacement

Cassandra is column-schema-based and optimized for partition-key access. `INSERT` and `UPDATE` in CQL typically carry **upsert semantics for the specified values**, rather than "replace the entire row and delete every omitted column".

### 6.1. Example with an ID-Keyed Table

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    order_no text,
    status text,
    note text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Example:

~~~sql
INSERT INTO orders_by_id
    (tenant_id, order_id, order_no, status, note, version)
VALUES (
    'shop-a',
    d2c0f959-d9a6-4307-a44e-aa1396d0501c,
    'SO-2026-0117',
    'NEW',
    'Giao trong giờ hành chính',
    7
);

UPDATE orders_by_id
SET status = 'CONFIRMED'
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c;
~~~

The `UPDATE` specifies only `status`, so it has no reason to delete `note`. Yet Cassandra has no standard "replace row" command equivalent to `MongoDB replaceOne` that removes all columns omitted from a payload. To perform a **full replacement**, you must explicitly identify every column to write and every column to delete, sometimes coordinating multiple operations.

### 6.2. Distinguishing UNSET and NULL in Prepared Statements

Using the Cassandra Java Driver, a prepared statement can bind **UNSET** on variables you do not wish to update. Compare:

| Parameter for `note` column | Behavior |
| --- | --- |
| UNSET | Does not update `note` |
| NULL | Clears column value, generating a tombstone per CQL semantics |
| `"Gọi trước 10 phút"` | Writes new value |
| `""` | Writes empty string if valid under business rules |

Never pass Java `null` in place of **UNSET**: in many binding APIs, null represents CQL NULL. Use the driver version's proper `unset`/builder API.

Example changing `status` and requiring optimistic concurrency with LWT:

~~~sql
UPDATE orders_by_id
SET status = 'CONFIRMED',
    version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c
IF version = 7;
~~~

The result contains the `[applied]` field indicating whether the condition held when the command was processed. **`[applied] = false` is a failed-condition outcome**, distinct from timeout/connection loss. LWT costs more than ordinary writes; do not use it on every column unless there is an invariant to protect.

### 6.3. Deleting to Simulate Replacement Has Real Costs

In Cassandra, writing `NULL` or running `DELETE` can generate **tombstones**. If every row replacement deletes a batch of absent columns, the system can accumulate heavy tombstones, increasing read and compaction overhead. With TTL-bound data, columns can expire and disappear in ways that make the row appear incomplete when read.

Some systems use a "versioned snapshot" pattern under a new key to represent full state rather than deleting/updating old rows; that choice trades storage and requires reading the latest version. No single replacement strategy fits every workload.

**Remember:** a Cassandra update does not create an ACID transaction across multiple partitions/tables equivalent to a multi-document transaction in another store. When synchronizing ID tables, business-key tables, and projections, you need recovery, idempotency, and reconciliation for partial writes.

## 7. Neo4j: Replacing a Property Map vs. Merging Properties

Neo4j manages nodes, relationships, and properties. For a node:

~~~cypher
CREATE (o:Order {
  tenantId: 'shop-a',
  uid: 'o-117',
  status: 'NEW',
  note: 'Giao trong giờ hành chính',
  version: 7
});
~~~

### 7.1. `SET n = map`: Replace the Entire Property Map

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o = {
  tenantId: $tenantId,
  uid: $uid,
  status: 'CONFIRMED',
  version: 8
}
RETURN o;
~~~

`SET o = { ... }` **replaces all properties on the node**, dropping `note` because the new map omits it. This operation **does not delete labels or relationships** on the node, though it can wipe crucial attributes like `uid`, `tenantId`, or timestamps if forgotten from the map. Constraints on required properties may block some invalid changes, yet you should not rely solely on constraints to guard every field.

### 7.2. `SET n += map`: Update Only the Listed Properties

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o += {status: 'CONFIRMED'}
RETURN o;
~~~

`SET o += { ... }` updates only the properties in the map; `note` is preserved. If the map includes a property with value `null`, that property is removed from the node:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o += {note: null}
RETURN o;
~~~

Neo4j does not store standalone null properties like BSON `null`; `SET o.note = null` also deletes the property. If your domain needs to distinguish "never had a note" from "explicitly deleted note", store an extra status or change history.

### 7.3. Updating Relationships Is Different from Updating Properties

Changing `status` or `note` modifies properties. However, "reassigning an order to another employee" may require **deleting the old relationship and creating a new one**:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->(:Employee)
DELETE old
WITH o
MATCH (e:Employee {tenantId: $tenantId, uid: $newEmployeeId})
MERGE (o)-[:ASSIGNED_TO]->(e)
RETURN o.uid;
~~~

This example illustrates a relationship transition, assuming the same tenant and a single-assignee policy. You must enforce authorization, constraints/transactions, and handle cases where the target employee does not exist or concurrent transactions compete. `SET o = map` **does not delete relationships** simply because the new map omits an "assignee" field; those are two separate data constructs.

For concurrent updates, define a version/lock policy within Neo4j transactions and verify it on your driver/database version. Do not assume a separate `MATCH` followed by `SET` automatically provides compare-and-set.

## 8. Comparing Atomicity, Consistency, and Retries Across Four Stores

| Aspect | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Replace entire representation | `replaceOne` on document | `SET` full string value | No default row replace dropping missing columns | `SET n = map` replaces properties |
| Change fields only | `$set`, `$unset`, `$inc` | `HSET`, `HDEL`; JSON module if available | `UPDATE` columns or `INSERT` specified columns | `SET n += map`, `SET n.prop` |
| Null / delete | `$set:null` differs from `$unset` | `GET` nil differs from empty string; `HDEL` deletes field | CQL NULL/delete generates tombstones; UNSET skips update | Null property means removing the property |
| Typical atomic scope | Single document | Single command; script/transaction depending on problem | Updates per partition/LWT semantics | A suitable graph transaction |
| Concurrency protection | Version filter, transaction when needed | WATCH/MULTI, Lua, versioning | LWT `IF` or orchestration design | Transaction, version/locking per driver semantics |
| Notable pitfalls | Duplicate key, matched=0, timeout | Cache miss, lost TTL, read-write race | `[applied]=false`, tombstones, consistency | Constraints, multi-valued relationships, transient errors |

### 8.1. Partial Updates Do Not Automatically Solve All Contention

If two concurrent requests modify **the same `status`**, both may succeed and the later one overwrites the earlier one. There are two strategies:

- **Optimistic concurrency:** each entity carries a `version` or ETag; writes include an `expectedVersion` condition. When the version has changed, return conflict and require reload.
- **Check business preconditions at write time:** e.g., only `NEW → CONFIRMED` via an old-status filter, conditional operation, or proper transaction.

The two strategies can be combined. For counters, using atomic increment operators is better than reading the count, adding in Java, and writing back; yet increments are still not automatically retry-idempotent.

### 8.2. Retries After Timeout Must Account for Indeterminate Write Outcomes

For write commands, a timeout can occur **after the database has applied the operation but before the client receives the response**:

~~~text
Java client         Database
     |    WRITE        |
     |---------------->|
     |        COMMIT   |
     |          X  response lost
     |   timeout       |
~~~

If the client retries `$inc: {attempt:1}`, Redis `INCR`, or `$push` without protection, the effect can be applied **twice**. Replacing the same snapshot with a stable ID is often easier to make idempotent, yet can still fail or misbehave if version, timestamps, or side effects change on replay.

For critical commands, you should:

1. Generate an **idempotency key** scoped by tenant and operation type.
2. Keep the entity ID stable across attempts.
3. Persist the outcome or processing state durably enough to reconcile after timeout.
4. Use bounded retries with backoff and an overall deadline.
5. When the outcome is unknown, query the authoritative source before triggering an irreversible effect.

### 8.3. There Is No Automatic Multi-Store Transaction

An order update might need to write MongoDB, refresh Redis, and emit an event for another read model:

~~~mermaid
flowchart TD
    Request["Java command"] --> Write["MongoDB: source write"]
    Write --> Event["Outbox / CDC"]
    Event --> Worker["Projection worker"]
    Worker --> Cache["Redis: invalidation/cache"]
    Worker --> Other["Other read models"]
    Client["Java query"] --> Cache
    Cache -->|Miss or stale| Write
~~~

A successful MongoDB write does not mean Redis already holds the new value. When business rules require exact **read-after-write** results, establish a policy for reading from the source, versioning the cache, or checking freshness. Outbox/CDC and idempotent workers support resynchronization, though projections typically exhibit some lag.

## 9. Choosing Full Replacement vs. Partial Update Using Practical Criteria

### 9.1. When Full Replacement Makes Sense

- The caller holds the **complete current state** and needs to sync an authoritative snapshot.
- The resource has a moderate field count, stable schema, and a well-published "missing means remove" contract.
- A version/ETag protects against overwriting stale snapshots.
- There is a controlled mechanism to preserve ID, tenant, timestamps, and server-managed fields.
- The task requires synchronizing a complete configuration rather than tweaking arbitrary parameters.

Example: saving a user-edited **display configuration** object as a fully validated snapshot.

### 9.2. When Partial Update Makes Sense

- Users edit only a few fields within a large record.
- Fields have independent edit permissions, e.g., updating `note` should not touch `tags` or `total`.
- Specialized operators are needed, such as incrementing counters, adding set members, or deleting a single field.
- You want to minimize payload size and the number of rewritten fields.
- The datastore supports efficient field updates and provides ways to protect invariants.

Example: changing `status`, updating a processing timestamp, adding a tag, or clearing a note.

### 9.3. What Should Not Be Decided Solely by PUT/PATCH Labels?

Do not assume `PUT` is always safer because it is idempotent or that `PATCH` is always faster because it transfers fewer bytes. Speed and cost depend on storage model, indexes, document size, log amplification, deleted column counts, tombstones, contention, and network. Some partial operations still trigger index updates, write amplification, or internal copy-on-write inside the engine. Measure on realistic workloads.

For data requiring auditing, record the **intent of change** and controlled old/new values. A `"statusChanged"` event can be far clearer than emitting an entire snapshot without indicating which field the user actually edited.

## 10. Designing the API and Adapter Flow in Java

An update flow can be organized as follows:

~~~mermaid
flowchart LR
    Client["PATCH /orders/id"] --> Auth["Auth + tenant"]
    Auth --> Parse["Parse presence"]
    Parse --> Validate["Validate field + transition"]
    Validate --> Port["OrderCommandPort"]
    Port --> Adapter["Backend adapter"]
    Adapter --> Outcome{"Matched?"}
    Outcome -->|Yes| Event["Audit / Outbox"]
    Outcome -->|No| Resolve["Not found / conflict"]
~~~

**Step 1 – Receive request:** from token and security context, identify which orders the actor is allowed to update. Never accept an arbitrary `tenantId` from the payload and trust it as authorized.

**Step 2 – Parse and normalize:** preserve field presence; `null` has explicit semantics, and `false`, `0`, `""`, and `[]` must not silently collapse into missing.

**Step 3 – Validate:** verify editable fields, size limits, status enums, state transition rules, and per-field write permissions. Reject edits to `orderId`, `tenantId`, finalized monetary amounts, or creation timestamps when server-managed.

**Step 4 – Conditional write:** the adapter chooses the mechanism matching the store: `replaceOne`/`updateOne` + version filter; Redis hash/transaction; Cassandra LWT when needed; Neo4j transaction with appropriate predicates and constraints.

**Step 5 – Classify result:** do not confuse `matchedCount == 0` or `[applied] == false` with connection loss. On timeout, treat the outcome as potentially indeterminate.

**Step 6 – Sync and observe:** record business events via safe mechanisms, invalidate caches, and monitor projection lag. If the source write succeeded while cache update failed, provide a recovery path.

### 10.1. Mapping Errors to API Responses

| Situation | Typical response |
| --- | --- |
| PATCH payload has wrong type / attempts to edit forbidden field | 400 or 422 depending on contract |
| No record in authorized scope | 404 |
| Version/ETag mismatch | 412 for HTTP If-Match; or 409 under other contracts |
| Disallowed business state transition | 409 or 422 depending on semantics |
| Datastore timeout or unavailable | Appropriate 503/504 with correlation ID |
| Corrupt schema in source data | Classified system error, never disguised as 404 |

Exact status codes depend on the API; what must be preserved is **separating validation errors, business conflicts, and infrastructure failures**. Never expose raw stack traces, query strings, or another tenant's data in responses.

## 11. Testing and Measurement

| Scenario | Expected outcome |
| --- | --- |
| Full replacement missing optional field | Field is removed/transitioned per contract; server-managed fields preserved |
| PATCH omitting `note` | Old `note` is preserved |
| PATCH `note:null` | Removes `note` per API convention |
| PATCH `note:""` | Sets empty string or validation explicitly rejects |
| PATCH `enabled:false` | Retains `false`; does not apply `true` default |
| PATCH `tags:[]` | Replaces array with `[]`, drops old tags |
| MongoDB `$set` on nested object | Difference from dot notation clearly verified |
| Redis `GET`–`SET` under concurrent writes | Version/transaction control prevents or detects conflict |
| Redis `SET` updating cached key with TTL | TTL matches policy after value replacement |
| Cassandra binding `UNSET` vs. `NULL` | UNSET preserves column; NULL clears column |
| Neo4j `SET n = map` vs. `SET n += map` | Omitted fields removed with `=`, preserved with `+=` |
| Two PATCHes with same version | One succeeds or yields deterministic conflict result |
| Retry after timeout on `$inc` | Does not increment twice if contract requires idempotency |
| Source write succeeds, cache invalidation fails | Source remains accurate, cache recovery mechanism exists |
| Cross-tenant request | Neither modifies data nor leaks the other tenant's state |

**Mapper and validation** tests can run against sample payloads. Properties concerning atomicity, transactions, unique constraints, TTL, LWT, and Cypher must be verified against real database/driver versions; mocks cannot prove all of these behaviors.

Also monitor the ratio of full replacements to partial updates, version-conflict counts, indeterminate timeouts, cache invalidation lag, payload sizes, p95/p99 latencies, and frequently modified fields. For Cassandra, monitor tombstones and partition sizes; for Redis, monitor hot keys and source-read spikes on cache failures.

## 12. Applied Exercise: Device Profile Management

A Java system manages factory devices with source data:

~~~json
{
  "deviceId": "pump-07",
  "tenantId": "factory-a",
  "name": "Máy bơm số 7",
  "status": "ACTIVE",
  "thresholdC": 65,
  "tags": ["critical", "water"],
  "lastInspectionNote": "Kiểm tra bình thường",
  "version": 4
}
~~~

MongoDB holds device profiles, Redis caches status, Cassandra stores time-series measurements, and Neo4j stores device–zone–staff relationships. The operations team requests:

1. Change `thresholdC` to **0** to test the alerting system, keeping all other fields.
2. Delete `lastInspectionNote` because the old note is no longer valid.
3. Replace the entire `tags` set with `["urgent"]`.
4. If two operators edit the threshold simultaneously, neither change must silently overwrite the other.
5. When syncing a full snapshot from the authoritative source, old fields absent from the new snapshot must follow the published replacement rules.
6. If Redis loses connection right after MongoDB updates successfully, how should queries needing the latest data behave?

### Suggested Solution Approach

- For (1), use **partial update** and assign `thresholdC: 0`. Zero is a valid value and must not be treated as a "missing field" or converted to null.
- For (2), if the domain uses "delete property", MongoDB `$unset`, Redis hash `HDEL`, Cassandra CQL NULL/DELETE (watching tombstones), and Neo4j `REMOVE` or `SET prop=null` each have store-specific semantics. If "deleted" must be tracked as a distinct state, add state/audit metadata.
- For (3), **replace the entire array** with `["urgent"]`, avoiding confusion with adding one element to a set.
- For (4), use expected version/ETag and conditional writes to the authoritative source; on conflict, re-read the current state before applying new logic.
- For (5), define an allowlist of snapshot fields, preserve server-managed fields, and verify version and schema before replacing. For Cassandra, explicitly handle each updated/deleted column because CQL lacks MongoDB-style row replacement.
- For (6), read from MongoDB when immediate freshness is required, record cache-error metrics/alerts, and resync via outbox/CDC or retryable invalidation; never treat cache as the single source of truth.

## Conclusion

**Full replacement** fits when the application owns a complete snapshot and has explicitly defined which fields to keep or drop. **Partial update** fits when changing only selected fields or using specialized operators to avoid overwriting unrelated data. With Java and MongoDB, Redis, Cassandra, and Neo4j, you must understand each driver's exact semantics for absent fields, nulls, TTLs, tombstones, relationships, and write conditions. Protecting versions, handling retries idempotently, scoping tenants, and syncing read models keep both update strategies correct under load and concurrency.
