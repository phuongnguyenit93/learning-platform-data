# Create, Replace, Update, and Upsert Have Different Meanings

When a Java application writes data to NoSQL, method names such as `save`, `put`, `insert`, `update`, or `merge` may look similar but carry **different business contracts**. It is necessary to define clearly: whether the record already exists, which fields are allowed to be replaced, what happens if the record is absent, and whether a retry after a timeout can produce side effects.

In the **Read-Write Operations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, this lesson distinguishes four main intents: **create**, **replace/overwrite**, **partial update**, and **upsert (create if absent, update if present)**. The concepts are illustrated using MongoDB, Redis, Cassandra, and Neo4j. The goal is to help Java developers choose the right driver and command, while understanding the limits regarding indexes, consistency, transactions, scalability, and error handling.

## 1. Distinguishing the Four Intents Before Choosing a Command

Suppose the system stores a profile:

```json
{
  "id": "u42",
  "displayName": "Lan",
  "city": "Hà Nội",
  "preferences": { "theme": "dark" },
  "version": 3
}
```

A request carrying `{ "city": "Huế" }` can be interpreted in multiple ways. The following table describes the **intended semantics at the business layer**, without assuming the specific behavior of a database:

| Operation | When the object does not exist | When it already exists | Scope of change |
| --- | --- | --- | --- |
| **Create (`create` / `insert-only`)** | Creates a new object | Rejects because it already exists or returns a clear conditional result | All initial data is created according to the contract |
| **Replace (`replace` / `overwrite`)** | Usually reports not found if designed as *replace-existing*; some systems allow auto-creation | Replaces the entire selected value/document | Fields absent from the replacement data may be **lost** |
| **Partial update (`partial update` / `patch`)** | Usually does nothing or reports not found if auto-creation is not enabled | Only changes the stated fields or parts | Unmentioned fields are usually preserved |
| **Upsert** | **Creates** from the provided data and condition | **Updates or replaces** according to the command | Depends on whether the upsert command is replace-style or update-style |

Example of replace and partial update:

```text
Before: {name: "Lan", city: "Hà Nội", preferences: {theme: "dark"}}

REPLACE {name: "Lan", city: "Huế"}
After:  {name: "Lan", city: "Huế"}                 // preferences lost

PATCH   {city: "Huế"}
After:  {name: "Lan", city: "Huế", preferences: {theme: "dark"}}
```

**Upsert is not synonymous with overwrite.** It describes the behavior when *the object is not found*: instead of rejecting, the system creates a new one. An `UPDATE ... upsert=true` command may only change a few fields, whereas `REPLACE ... upsert=true` may replace the entire existing document.

### 1.1. Also Distinguish Write Conditions and Idempotency

- **Existence condition:** only write if the object *does not yet exist* (`if absent`) or *already exists* (`if present`).
- **Version condition:** only write if `version` still equals the read value; helps prevent two threads from overwriting each other.
- **Idempotent:** executing the same operation multiple times yields the same desired state result, for example setting `city = "Huế"`; unlike `counter += 1`, which has a cumulative effect.
- **Indeterminate outcome:** a Java timeout after sending a command does not tell for certain whether the server wrote or not. A write that appears idempotent in its final state may still emit events, alter TTL, or update timestamps again.

Therefore, API design must describe both the **application condition** and the **result when the condition is not satisfied**; a Java method name alone is not enough.

## 2. MongoDB: Four Behaviors Have Corresponding Primitives

MongoDB stores BSON documents, and a write operation on a **single document** is atomic. The `_id` field uniquely identifies a document within a collection; other uniqueness constraints require an appropriate unique index. Suppose the `users` collection stores:

```javascript
{
  _id: "u42",
  displayName: "Lan",
  city: "Hà Nội",
  preferences: { theme: "dark" },
  version: 3
}
```

### 2.1. `insertOne`: Create-Only Requirement

```javascript
db.users.insertOne({
  _id: "u43",
  displayName: "Minh",
  city: "Huế",
  version: 1
});
```

If `_id: "u43"` already exists, a regular `insertOne` receives a **duplicate key** error; it does not update the old document. For business keys like email, a unique index must be defined if the database is expected to guarantee uniqueness on that field; having the application run `find` then `insert` introduces a race condition risk.

The application can use a **stable ID from the request** to handle retries. When the first attempt succeeded in creating the document but the response was lost, the retry may receive a duplicate key error; it must read back by ID and inspect the data/operation ID before concluding that someone else created a duplicate.

### 2.2. `replaceOne`: Replace the Document

```javascript
db.users.replaceOne(
  { _id: "u42" },
  {
    _id: "u42",
    displayName: "Lan",
    city: "Huế",
    version: 4
  }
);
```

If document `u42` exists, old fields other than `_id` that are absent from the replacement, such as `preferences`, are removed. `_id` is an immutable field of an existing document; the replacement must not change `_id` to another value. If the filter does not match, `replaceOne` **does not create** a new document by default. You can specify `upsert: true` if you genuinely want creation when absent.

Replacing is appropriate when the client owns the **entire representation** to be replaced. If the client only submits a form with a few fields, using `replaceOne` can easily delete data belonging to another flow by mistake.

### 2.3. `updateOne` with Operators: Partial Update

```javascript
db.users.updateOne(
  { _id: "u42" },
  {
    $set: { city: "Huế" },
    $unset: { legacyFlag: "" }
  }
);
```

`$set` changes or adds a field; `$unset` removes a field. Unmentioned fields such as `preferences` remain intact. **Setting a field to `null` with `$set` differs from deleting the field with `$unset`**: queries based on field existence may produce different results. The `$inc` operator increments/decrements a numeric value within the same atomic operation, but `+$1` is not safe for blind retries without knowing whether the previous command ran.

If the filter `{ _id: "u404" }` is used and the document does not exist, `updateOne` returns `matchedCount = 0` by default and **does not auto-create the document**.

### 2.4. `upsert: true`: Create If Absent

```javascript
db.users.updateOne(
  { _id: "u45" },
  {
    $set: { displayName: "Hà", city: "Đà Nẵng" },
    $setOnInsert: { createdBy: "registration-service" }
  },
  { upsert: true }
);
```

If `_id: "u45"` does not exist, MongoDB creates a new document based on the matching equality criteria and the update operators; `$setOnInsert` is only applied when the **insert** branch of the upsert occurs. If the document already exists, `$set` updates the specified fields, while `createdBy` is not modified by `$setOnInsert`.

Do not infer from the name *upsert* that a command is safe against all race conditions. If two clients upsert a non-existent key simultaneously, unique indexes and query conditions affect whether one attempt updates, inserts, or receives a duplicate key error. Conflict cases must be handled explicitly at the Java layer.

### 2.5. Conditional Write Using Version

```javascript
db.users.updateOne(
  { _id: "u42", version: 3 },
  {
    $set: { city: "Huế" },
    $inc: { version: 1 }
  }
);
```

At execution time, only the document with `version = 3` is updated. If another thread has already incremented the version, `matchedCount = 0`. This is **optimistic concurrency control**, suitable when an update operation must reject stale state. **Do not mechanically enable `upsert: true`** for a filter containing both `_id` and `version`: when the version mismatches, MongoDB may attempt to insert a document with the same `_id` and hit a duplicate key error instead of returning a version conflict as expected.

## 3. MongoDB Java Driver Examples: Making the Contract Explicit in Code

Suppose `users` is a `MongoCollection<Document>` from the MongoDB Java Sync Driver, with `_id` stored as `String`. Commonly used types include `com.mongodb.client.MongoCollection`, `org.bson.Document`, `com.mongodb.client.model.Filters`, `Updates`, `UpdateOptions`, and `com.mongodb.client.result.UpdateResult`.

```java
// CREATE: create new; duplicate _id is an error, does not modify the old record.
users.insertOne(new Document("_id", "u43")
    .append("displayName", "Minh")
    .append("city", "Huế")
    .append("version", 1));

// REPLACE: replace the entire document, only if it already exists.
UpdateResult replaced = users.replaceOne(
    Filters.eq("_id", "u42"),
    new Document("_id", "u42")
        .append("displayName", "Lan")
        .append("city", "Huế")
        .append("version", 4)
);

// PATCH: only change the city, keep other fields intact.
UpdateResult patched = users.updateOne(
    Filters.eq("_id", "u42"),
    Updates.set("city", "Huế")
);

// UPSERT: update specified fields, or create if absent.
UpdateResult upserted = users.updateOne(
    Filters.eq("_id", "u45"),
    Updates.combine(
        Updates.set("displayName", "Hà"),
        Updates.setOnInsert("createdBy", "registration-service")
    ),
    new UpdateOptions().upsert(true)
);
```

An `UpdateResult` must be interpreted **semantically**:

| Value | Interpretation |
| --- | --- |
| `getMatchedCount() == 0` without upsert | No document matched the filter; the ID may be missing or the version condition is no longer true. |
| `getMatchedCount() == 1`, `getModifiedCount() == 0` | The document matched, but the content may already equal the target values; **not synonymous** with an error. |
| `getUpsertedId() != null` | The upsert executed the **insert** branch and returned the new ID. |
| Exception or timeout | Cannot conclude `matchedCount = 0` or that no write effect occurred; reconciliation may be needed. |

To reduce race conditions during concurrent updates, business methods should express explicit conditions and outcomes:

```java
enum ChangeResult { APPLIED, STALE_OR_MISSING }

ChangeResult changeCityIfVersion(
        MongoCollection<Document> users,
        String userId,
        int expectedVersion,
        String newCity) {
    UpdateResult result = users.updateOne(
        Filters.and(Filters.eq("_id", userId),
                    Filters.eq("version", expectedVersion)),
        Updates.combine(Updates.set("city", newCity),
                        Updates.inc("version", 1))
    );
    return result.getMatchedCount() == 1
        ? ChangeResult.APPLIED
        : ChangeResult.STALE_OR_MISSING;
}
```

The illustrative code does **not** catch driver exceptions and turn them into `STALE_OR_MISSING`. If business logic needs to distinguish between a missing record and a wrong version, an additional read/reconciliation policy is needed. In a real system, the `version` type must be consistent, such as `long`, and every write path must follow the version-increment convention.

## 4. Redis: `SET`, Existence Conditions, and Type-Specific Updates

Redis is a key–value datastore, so the meaning of create/replace/update depends on **the data type of the value** and the command invoked. There is no single generic `UPDATE document` command across all types.

### 4.1. `SET`: Creates If Absent and Overwrites If Present by Default

```redis
SET profile:u42 "{\"displayName\":\"Lan\",\"city\":\"Hà Nội\"}"
SET profile:u42 "{\"displayName\":\"Lan\",\"city\":\"Huế\"}"
```

The first call creates the key if absent; the second **replaces the entire string value**. This behavior is close to **upsert-by-replace**. If the old value was a Redis hash/list instead of a string, `SET` also replaces both the value and the data type at that key. Avoid using `SET` to edit just `city` inside a JSON string when there is no corresponding field-update mechanism.

Conditions on **key existence** can be expressed directly in the command:

```redis
SET profile:u43 "..." NX
SET profile:u42 "..." XX KEEPTTL
SET request:op-99 accepted NX EX 900
```

- `NX`: only set if the key does not exist, close to **create-if-absent**.
- `XX`: only set if the key already exists, close to **replace-existing**.
- `KEEPTTL`: retain the existing TTL when writing the new value. Under `SET`'s default behavior, an existing TTL may be cleared if the write command omits `KEEPTTL` or a new expiration option.
- `EX 900`: sets a 900-second expiration; suitable for temporary markers, **does not** by itself guarantee permanent uniqueness.

The `NX`/`XX` condition is checked atomically together with the write of that command itself. However, because Redis has TTLs, eviction, and varying persistence/replication modes, a key currently not existing may mean it **expired**, not necessarily that it was never created.

### 4.2. `HSET` Updates by Field but Still Has Upsert Behavior

```redis
HSET user:u42 displayName "Lan" city "Hà Nội" theme "dark"
HSET user:u42 city "Huế"
HDEL user:u42 theme
HSETNX user:u42 createdBy "registration-service"
```

`HSET` creates the hash if the key does not exist, adds missing fields, or overwrites existing field values. Hence, it resembles a **field-level partial upsert**. `HDEL` deletes individual fields; `HSETNX` adds a field only when that field does not yet exist (and can create the hash key if the key does not exist). `HSET` does not provide a whole-profile `version` condition the way a MongoDB `updateOne` with a version filter does; if multi-field compare-and-set is needed, consider `WATCH`/`MULTI`/`EXEC` or an appropriate script.

With Lettuce in Java, given an existing `StatefulRedisConnection<String,String> connection`:

```java
RedisCommands<String, String> redis = connection.sync();

String setReply = redis.set("profile:u42", "{\"city\":\"Huế\"}");
Boolean isNewField = redis.hset("user:u42", "city", "Huế");
// set() overwrites the entire value; hset() only changes the 'city' field in the hash.
// For the single-field overload, Lettuce returns whether the field was newly created.
```

**Version note:** Return values and data types of Lettuce overloads depend on the connection type and library version; the example focuses on semantic differences and does not fully represent exception handling, timeouts, or transactions.

### 4.3. An Atomic Command Does Not Mean Multiple Commands Form a Transaction

Suppose an operation both modifies `user:u42` and increments `city:hue:userCount`. If Java sends two independent commands, the first may succeed while the second times out. A sequence of `GET` followed by `SET` also has a race condition between clients. For multi-key operations, transactions/scripts may be used where appropriate within Redis constraints; in Redis Cluster, hash slots of the participating keys must also be checked. Do not describe a group of independent commands as an "atomic upsert" merely because each individual command is atomic.

## 5. Cassandra: `INSERT` and `UPDATE` Are Usually Both Upserts

Cassandra differs from MongoDB and the relational SQL model. In CQL, a regular `INSERT` **does not require the row to be absent**, and a regular `UPDATE` **does not require the row to already exist**. Both commands write the values of the specified columns by primary key; this is commonly called **upsert semantics**.

Example table by access key:

```sql
CREATE TABLE user_profile_by_id (
    tenant_id text,
    user_id text,
    display_name text,
    city text,
    version int,
    PRIMARY KEY ((tenant_id, user_id))
);
```

### 5.1. `INSERT` Is Not Implicitly Create-Only

```sql
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name, city, version)
VALUES ('t1', 'u42', 'Lan', 'Hà Nội', 3);

-- Write again to the same primary key, specifying only display_name:
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name)
VALUES ('t1', 'u42', 'Lan mới');
```

The second `INSERT` overwrites the `display_name` column for the same key. Unspecified columns such as `city` **do not automatically disappear like a replaced MongoDB document**; column values after a write also depend on write timestamps, deletions, and Cassandra reconciliation.

If you need **create-only when absent**, you must specify the condition:

```sql
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name, city, version)
VALUES ('t1', 'u43', 'Minh', 'Huế', 1)
IF NOT EXISTS;
```

This is a conditional operation using a *lightweight transaction* (LWT); the response includes the `[applied]` column. The condition prevents overwriting an existing row, but LWT incurs higher consensus cost than a regular write; latency and contention must be considered.

### 5.2. `UPDATE` Can Also Create a New Row

```sql
UPDATE user_profile_by_id
SET city = 'Đà Nẵng'
WHERE tenant_id = 't1' AND user_id = 'u99';
```

Even if `u99` had no prior row, a regular `UPDATE` can still create data at the specified key. Therefore, **do not use an unconditional `UPDATE` to reliably express "modify existing record only"**. You can add `IF EXISTS` when the requirement is *update-existing*:

```sql
UPDATE user_profile_by_id
SET city = 'Huế'
WHERE tenant_id = 't1' AND user_id = 'u42'
IF EXISTS;
```

If value/version checking is required, use a CQL condition:

```sql
UPDATE user_profile_by_id
SET city = 'Huế', version = 4
WHERE tenant_id = 't1' AND user_id = 'u42'
IF version = 3;
```

This is CAS/LWT; two clients concurrently attempting to update `version = 3` cannot both receive `[applied] = true` for the same conditional data. If a write times out, the outcome may still be **indeterminate** on the Java side, requiring reconciliation before retrying a side-effecting operation.

### 5.3. Do Not Assume Cassandra Has MongoDB-Style Document Replace

Cassandra stores columns by partition/clustering key with timestamps, TTLs, and tombstones; "rewriting the entire Java object" via `INSERT`/`UPDATE` does not automatically delete old columns absent from the DTO. Setting a column to `null` in CQL can create a **tombstone**, rather than simply omitting the column. Deleting many columns and rewriting can incur storage/compaction costs; design must follow access patterns and target read/write workloads.

A common mistake is mapping `repository.save(profile)` to an `UPDATE` and expecting it to report "not found". With Cassandra, explicitly specify whether `IF EXISTS`/`IF NOT EXISTS` is used. At the same time, avoid using LWT for all ordinary operations if the application does not need conditional semantics.

### 5.4. Cassandra Java Driver 4.x Example

```java
PreparedStatement insertOnce = cqlSession.prepare("""
    INSERT INTO user_profile_by_id
      (tenant_id, user_id, display_name, version)
    VALUES (?, ?, ?, ?) IF NOT EXISTS
    """);

ResultSet result = cqlSession.execute(
    insertOnce.bind("t1", "u43", "Minh", 1));
Row row = result.one();
boolean created = row != null && row.getBoolean("[applied]");
```

The example uses a Java text block and types from `com.datastax.oss.driver.api.core.cql` (`PreparedStatement`, `ResultSet`, `Row`). `created == false` is a handled conditional outcome; exceptions from timeouts or connection loss must be handled separately. Do not assume the first attempt had no effect just because Java did not receive the result.

## 6. Neo4j: `CREATE`, `MATCH` + `SET`, `MERGE`, and Replacing Properties

In a graph database, it is necessary to distinguish **creating nodes/relationships** from **updating properties of a found object**. Neo4j expresses these in Cypher.

### 6.1. `CREATE`: Create a New Node

```cypher
CREATE (u:User {id: 'u42', displayName: 'Lan', city: 'Hà Nội'});
```

`CREATE` creates a new node matching the specified pattern. Without a unique constraint, re-running the command can create **multiple nodes with the same business `id`**. To enforce ID uniqueness, create the corresponding constraint:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

Once the constraint exists, creating another node with the same `User.id` is rejected rather than automatically turning into an update.

### 6.2. `MATCH` + `SET`: Update a Found Object

```cypher
MATCH (u:User {id: 'u42'})
SET u.city = 'Huế'
RETURN u;
```

If no node matches, no node is modified or created. This is **update-existing** based on the `MATCH` pattern. There are two property-setting syntaxes that are very easy to confuse:

```cypher
MATCH (u:User {id: 'u42'})
SET u += {displayName: 'Lan', city: 'Huế'};

MATCH (u:User {id: 'u42'})
SET u = {id: 'u42', displayName: 'Lan', city: 'Huế'};
```

`SET u += map` **only updates/adds the specified properties**, preserving other properties. `SET u = map` **replaces the entire property set** of the node, removing old properties not present in the map. In Neo4j property maps, setting a property to `null` removes that property. **Both forms only change properties; neither deletes the node, labels, or relationships.**

### 6.3. `MERGE`: Match a Pattern or Create It If Absent

```cypher
MERGE (u:User {id: 'u45'})
ON CREATE SET u.createdAt = datetime()
SET u.displayName = 'Hà', u.city = 'Đà Nẵng'
RETURN u;
```

`MERGE` searches for a node matching `{id: 'u45'}` and creates it only when not found. `ON CREATE SET` runs only on creation; the unconditional `SET` runs on both match and create. This is an **upsert by node pattern**. `MERGE` does not inherently guarantee business uniqueness under all concurrent accesses: a constraint on the identifier key, contract-aligned transaction/retry design, and constraint-violation error handling are required.

Avoid `MERGE`ing a **long graph pattern** with multiple unconstrained nodes just to "upsert a relationship". When the entire pattern does not match, `MERGE` may create unintended new components. Usually, find or `MERGE` the nodes individually by ID, then handle the relationship between the identified nodes:

```cypher
MATCH (a:User {id: $fromId}), (b:User {id: $toId})
MERGE (a)-[r:FOLLOWS]->(b)
ON CREATE SET r.since = datetime()
RETURN r;
```

For relationships requiring uniqueness under concurrent access, consider additional constraints/strategies to guarantee uniqueness; a standalone `MERGE` syntax is not a global deduplication mechanism for every case.

### 6.4. Neo4j Java Driver Example

```java
try (org.neo4j.driver.Session session = neo4jDriver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MERGE (u:User {id: $id})
            ON CREATE SET u.createdAt = datetime()
            SET u.displayName = $name, u.city = $city
            """,
            java.util.Map.of(
                "id", "u45", "name", "Hà", "city", "Đà Nẵng")
        ).consume();
        return null;
    });
}
```

`executeWrite` uses a managed transaction, and the callback may be re-invoked by the driver when retrying transient errors. Only place retry-safe Neo4j operations inside the callback; do not call payment gateways, send emails, or publish external events inside the callback. `MERGE` with an existing ID can re-update `displayName` and `city`; setting `createdAt` happens only when a new node is created.

## 7. Comparing the Same Requirement Across Four Datastores

Consider the business operations "register user `u42`", "change city", and "rewrite the entire profile". The mapping should follow **intent**, not similar-looking command names:

| Intent | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Create only if absent | `insertOne` with unique `_id` | `SET ... NX` by key, or `HSETNX` by field if appropriate | `INSERT ... IF NOT EXISTS` (LWT) | `CREATE` with unique constraint on ID, handle duplicate error |
| Replace entire value | `replaceOne` without upsert | `SET` replaces value at key; `XX` if replacing existing key only | No default equivalent row replace; must specify old-column handling | `MATCH ... SET n = map` replaces property set, keeps node/edges |
| Modify fields only | `updateOne` + `$set`/`$unset` | `HSET`/`HDEL` or type-specific command | `UPDATE` specified columns; by default can create data at a new key | `MATCH ... SET n.field` or `SET n += map` |
| Create if missing, update if present | `updateOne`/`replaceOne` with `upsert:true` | Default `SET`; `HSET` by field | `INSERT`/`UPDATE` usually already have upsert semantics | `MERGE` by pattern then `SET` |
| Version condition | Version filter + single-document atomic update | `WATCH` or appropriate script/transaction | `UPDATE ... IF version = ?` (LWT) | Condition inside transaction, using constraint/lock or suitable concurrency control |

This is a comparison table of **core semantics**, which does not imply the operations achieve identical durability, latency, or fault tolerance. For instance: Redis `SET NX` with TTL can hold a temporary marker; Cassandra `IF NOT EXISTS` is an LWT with higher cost than a regular write; MongoDB `insertOne` requires an appropriate unique index; Neo4j `MERGE` requires ID and pattern control to avoid unintended data creation.

## 8. How Consistency, Transactions, and Distribution Affect Command Choice

### 8.1. Atomicity of One Unit Differs from Atomicity of the Entire Business Flow

For example, the business operation "create order, deduct inventory, write history, and invalidate cache" may involve multiple documents, keys, or even multiple databases. A successful `insertOne`, `SET`, `UPDATE ... IF`, or `MERGE` **does not prove** that the entire sequence of operations succeeded.

```mermaid
flowchart TD
    A["Receive request with stable operationId"] --> B{"What is the write intent?"}
    B -->|Create-only| C["Check uniqueness at the datastore"]
    B -->|Replace/patch| D["Choose field scope and version condition"]
    B -->|Upsert| E["Define create branch and update branch"]
    C --> F["Execute one operation within atomic boundary"]
    D --> F
    E --> F
    F --> G{"Deterministic response?"}
    G -->|Success| H["Return result per contract"]
    G -->|Not applied| I["Return conflict/not found per intent"]
    G -->|Timeout with unknown outcome| J["Look up operationId or reconcile"]
```

MongoDB supports multi-document transactions within supported deployment topologies; Neo4j has graph transactions; Redis has transactions/scripts with their respective guarantees and limits; Cassandra has its own write/conditional model and batching, and **`BATCH` should not be treated as a general-purpose relational transaction**. When updating across database engines, a single source of truth, outbox, or retryable/compensating coordination workflow is typically needed.

### 8.2. Identifier Keys and Indexes Must Support Write Conditions

`createIfAbsent(email)` is only meaningful if the email is **normalized per business rules** and constrained to be unique within the required scope (for example, `tenantId + normalizedEmail`). If two requests both check and then insert without a uniqueness/conditional mechanism at the datastore, both may see "absent" and both write.

For document databases, indexes on lookup conditions affect update and upsert write performance; when sharding, the shard key must be evaluated to avoid unnecessary scatter-gather queries/writes. For Cassandra, the primary/partition key determines the unit and routing of LWT; a hot key can cause contention and high latency. For Redis, a hot key receiving continuous conditional writes becomes a contention point; for Neo4j, `MERGE` on unselective patterns or high fan-out graphs can cause substantial work and locking.

### 8.3. Write Frequency, TTL, and Data Modeling

Partial updates usually save network transfer compared to replacing an entire document, though they still incur index-maintenance and contention costs. `replaceOne` on a large document can increase write volume; `SET` on a large value can increase bandwidth and reset TTL; deleting/rewriting many columns in Cassandra can generate tombstones; Neo4j's `SET n = map` can accidentally drop properties managed by another flow.

You should design which data portions **share the same lifecycle and ownership**, and only allow write APIs to replace those portions. A DTO used for a read screen is not necessarily a safe representation for performing a full overwrite.

## 9. Retries, Idempotency, and Reading Outcomes After an Interruption

In distributed systems, Java can lose connection **after the server has already applied the command**. A retry must be based on *intent* and *outcome verifiability*.

| Command / Case | What is the issue with retrying after timeout? | Safer design |
| --- | --- | --- |
| MongoDB `insertOne` with same `_id` | First attempt may have succeeded; retry hits duplicate key | Use stable ID/operation ID; read back and match against executed intent. |
| MongoDB `$set` with same value | Single field state may look identical, but version and side events may differ | Include version condition or operation ID when required by business logic. |
| MongoDB `$inc` | Increments twice if first attempt already wrote | Deduplicate operations within the same business boundary. |
| Redis `SET key value EX ...` | Rewriting may reset expiration time or overwrite newer data | Choose TTL and `NX`/`XX` conditions; check version/token when needed. |
| Redis `INCR`/`LPUSH` | Rewriting produces duplicate side effects | Persist operation ID and ensure non-reapplication by design. |
| Unconditional Cassandra `INSERT`/`UPDATE` | Writing identical values may look idempotent, but timestamps, TTLs, and concurrent writes still interact | Determine true statement idempotency; use keys and LWT conditions when needed. |
| Cassandra LWT `IF NOT EXISTS` | Retry gets `[applied]=false` even though the first attempt succeeded | Read back by key and verify owner/operation ID. |
| Neo4j `CREATE` | Can create duplicate nodes/edges if uniqueness is missing | Constraint + `MERGE`/operation ID as needed; retry within proper transaction scope. |
| Neo4j `MERGE` | Can re-match, yet accompanying side effects still repeat | Do not place external side effects inside managed transaction callbacks. |

An **idempotency key** is a stable identifier for a business operation and must not be regenerated on every retry. For critical operations, `operationId`, payload hash, and outcome can be stored in a durable store with a uniqueness constraint. If an ID is resent with a different payload, return a conflict error rather than silently applying a different intent.

Distinguish a **confirmed non-applied outcome** (e.g., `version` condition mismatch) from an **indeterminate outcome due to timeout**. `matchedCount = 0`, `[applied] = false`, or `SET NX` failing to set are meaningful outcomes **only when a valid response was received**. If no response was received, do not assume those outcomes.

## 10. Naming Java APIs to Express the Contract

An ambiguous interface like the following hides many risks:

```java
interface GenericStore<T> {
    void save(T item); // Create? Overwrite? Patch? Upsert?
}
```

The interface can be designed around **business intent**:

```java
enum CreateDecision { CREATED, ALREADY_EXISTS }
enum ChangeDecision { APPLIED, NOT_FOUND, VERSION_CONFLICT }

interface UserProfileWriter {
    CreateDecision createIfAbsent(UserProfile profile);

    ChangeDecision replaceIfVersion(
        String userId, long expectedVersion, UserProfile replacement);

    ChangeDecision updateCityIfVersion(
        String userId, long expectedVersion, String city);

    UserProfile upsertPreferences(
        String userId, PreferencesPatch patch);
}
```

This is an **illustrative contract**, not a standard interface across all drivers. For `replaceIfVersion`, the adapter must ensure fields owned by other flows are not lost; for `upsertPreferences`, default fields upon creation, patch-merge rules, and return values must be defined. Infrastructure failures such as timeouts, connection failures, or indeterminate write outcomes **must not be converted into `ALREADY_EXISTS` or `NOT_FOUND`** just to keep the return type simple.

In a REST API, intents can be mapped as follows:

| Need | API Example | Typical Response |
| --- | --- | --- |
| Create new | `POST /users` | `201 Created`; returns conflict when a unique key already exists per policy. |
| Replace full resource representation | `PUT /users/u42` | Succeeds on replace; **creating when absent** must be explicitly specified in the API. |
| Partial update | `PATCH /users/u42` | Only updates allowed fields; rejects stale versions with `409` or `412` depending on precondition mechanism. |
| Upsert | A clearly defined operation or endpoint | Cannot be inferred solely from HTTP method name; both create and update branches must be specified. |

HTTP methods and database commands do not map 1-to-1. `PUT` has idempotent semantics for resource state according to HTTP, but if the server implicitly runs `INCR`, emits a new event, or overwrites timestamps on every submission, the application must revisit its contract and side effects.

## 11. Practice Exercise: Learning Progress

A Java learning platform stores learner progress. Each record has key `(userId, lessonId)` and fields `state`, `completedAt`, `attemptCount`, `version`. Required APIs:

1. **Initial creation:** When a learner opens a lesson for the first time, create `IN_PROGRESS` if no progress exists; never reset `COMPLETED` back to `IN_PROGRESS`.
2. **Completion update:** Transition `IN_PROGRESS` to `COMPLETED` if `version` still matches, record `completedAt`, and increment version.
3. **Attempt recording:** Increment `attemptCount` on each genuine submission, but a retry after a timeout must not count twice.
4. **Display:** A Redis cache stores summary progress; on cache miss, data must be fetched from the authoritative source.
5. **Relationship exploration:** Neo4j stores `User` and `Lesson` nodes; if a `COMPLETED` relationship is needed, update the graph from events and prevent duplicates by design.

Answer: Which operations are create-only, update-only, or upsert? Is full `replace` appropriate? For each store—MongoDB, Redis, Cassandra, and Neo4j—which primitive should be used? What must happen when a write succeeds but the response is lost?

**Reference guidance:** For authoritative progress in MongoDB, use a stable `_id` (or unique index on the key pair), `insertOne`/create-if-absent for initial opening, and `updateOne` with `state` and `version` conditions to mark completion. In Cassandra, `INSERT` normally upserts, so `IF NOT EXISTS` is needed if overwriting is forbidden; `UPDATE ... IF version = ...` provides CAS with LWT cost. In Redis, `SET` suits summary caching with TTL/invalidation, while `INCR` cannot be blindly retried. In Neo4j, use unique constraints on node IDs and `MERGE` the relationship on a constrained pattern, ensuring proper event ID/version handling if synced asynchronously. Attempts require a **distinct operation ID and persisted processed-marker** to distinguish new submissions from retries; increment the count only once per business attempt.

## 12. Checklist Before Implementing a Write Operation

Before implementing a Java method that invokes a NoSQL driver, confirm these questions:

1. **Intent:** Create-only, replace-existing, patch-existing, or upsert? What happens if the record is absent?
2. **Scope:** Writing an entire object, a few fields, a Redis key, a row/partition, or a node/relationship? Will unmentioned fields be deleted?
3. **Conditions:** Which IDs are unique? Do `version`, prior state, permissions, and existence conditions need to be checked right at the datastore?
4. **Responses:** How to distinguish created, already exists, modified, unchanged, missing record, conflict, and infrastructure error?
5. **Retries:** Is there an idempotency key? What happens when the response is lost after the server writes? How to look up and reconcile?
6. **System:** Do indexes, partition/shard keys, transactions, TTL, consistency levels, and failover recovery fit the write path?

**Rule of practice:** choose commands by the **business guarantees to preserve**, not by familiar command names. `insert` in Cassandra can be an upsert; `SET` in Redis usually overwrites; `replaceOne` in MongoDB can drop unsent fields; `MERGE` in Neo4j matches or creates a graph pattern. Making these differences explicit in Java contracts helps prevent data loss, duplicate updates, overwrite bugs, and mishandling during system disruptions.
