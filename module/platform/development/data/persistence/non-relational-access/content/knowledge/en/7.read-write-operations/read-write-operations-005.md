# Adding, Modifying, or Deleting Fields Without Unintended Data Loss

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing and designing read/write operations for NoSQL document, key-value, wide-column, and graph stores via MongoDB, Redis, Cassandra, and Neo4j; while addressing indexes, consistency, transactions, scalability, and error handling.  
> **Chapter:** Read-Write Operations. This lesson focuses on **partial updates**, distinguishing **unchanged**, **set new value**, and **remove value**, and protecting fields that must not be touched.

Suppose an existing customer profile is:

```json
{
  "id": "u-42",
  "tenantId": "t-01",
  "displayName": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/lan.png"
  },
  "loyaltyPoints": 350,
  "version": 7
}
```

The client wants only to update `profile.city` to `"Đà Nẵng"`. If the backend reads the record, maps it to a DTO containing only `id` and `city`, and then **overwrites the whole document/key/node**, `email`, `avatarUrl`, and `loyaltyPoints` can be lost. Even when updating just one field, without concurrency protection, another request can still accidentally overwrite the change. Safe handling starts by defining **the request's exact intent** and **the scope of updated data**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `PUT`/full replacement, `PATCH`/partial update, and store-specific operations `SET`, `UNSET`, `DELETE`, and `REMOVE`.
2. Handle three states accurately: **field absent from request**, **field holding a value (including empty string, `0`, `false`)**, and **field holding `null` or marked for deletion**.
3. Update permitted fields while preserving unspecified fields, nested structures, indexes, and business invariants.
4. Protect changes against concurrent updates using version conditions, compare-and-set, transactions, or appropriate atomic operations.
5. Apply corresponding techniques for MongoDB, Redis, Cassandra, and Neo4j from Java while knowing each technology's limits.
6. Design backward-compatible field addition/rename/removal migrations; test against data loss, handle timeouts, and detect failures.

## 2. Three Distinct Actions: Keep, Set Value, Remove

A *field* in a JSON document, a field in a Redis Hash, a Cassandra column, and a Neo4j property **do not share identical semantics**. At the business API layer, however, you should model three actions:

| Request | Business-layer meaning | Example with `avatarUrl` |
| --- | --- | --- |
| **KEEP (untouched)** | Client specified no change; existing data must be preserved | Request does not contain `avatarUrl` |
| **SET (assign value)** | Replace current value per schema and authorization checks | `"avatarUrl": "https://..."` |
| **REMOVE (delete field)** | Remove value per policy; may result in missing field or null/tombstone at storage layer | Request explicitly asks to remove `avatarUrl` |

Two pairs must never be conflated: **missing ≠ null**, and **null ≠ 0/false/empty string**. For required fields, a REMOVE action may have to be rejected. If business rules allow storing `null` as a distinct value separate from "absent", you need **four states**: KEEP, SET_VALUE, SET_NULL, and REMOVE, along with storage support to tell them apart.

### 2.1. HTTP PATCH Contracts

There are multiple PATCH conventions; two common formats carry different semantics:

**JSON Merge Patch (RFC 7396):**

```http
PATCH /v1/users/u-42
Content-Type: application/merge-patch+json
If-Match: "7"

{
  "displayName": "Mai",
  "profile": {
    "avatarUrl": null
  }
}
```

With *JSON Merge Patch*, `null` means **delete member**; nested objects are merged recursively, and omitted fields remain unchanged. The example above **preserves `profile.city`**, changes `displayName`, and removes `profile.avatarUrl`. This is the rule of the patch format, not a universal default for every JSON-accepting API. Merge Patch is unsuitable if an API must distinguish "set field to JSON null" from "delete field".

**JSON Patch (RFC 6902):**

```http
PATCH /v1/users/u-42
Content-Type: application/json-patch+json
If-Match: "7"

[
  { "op": "replace", "path": "/displayName", "value": "Mai" },
  { "op": "remove", "path": "/profile/avatarUrl" }
]
```

JSON Patch provides `add`, `remove`, `replace`, `move`, `copy`, and `test` operations over JSON Pointer paths; it can distinguish setting null from removing. When implementing JSON Patch, validate the path allowlist, permissions, array rules, and atomicity of the entire patch; never map client-supplied paths straight to database field names.

A **custom PATCH API** is also fine, provided it documents what `null` means. Never declare `application/merge-patch+json` and then store null as a normal value.

### 2.2. PUT and Replace vs. Field-by-Field Update

Some APIs use `PUT /users/u-42` to replace the entire representation. A payload containing only `displayName` while omitting the rest can wipe out unsent fields if the backend implements replace faithfully per contract. Thus, when clients only know or modify part of an entity, PATCH with an explicit contract is usually preferred.

| Storage operation | Impact | When appropriate |
| --- | --- | --- |
| **Replace whole record/document** | Fields absent from new representation may be lost | Full current snapshot available, full edit permission, and version protection |
| **Update selected fields** | Only selected fields/paths change | Partial edit forms, services with clients on differing versions |
| **Delete field/property/column** | Removes a specific value | User explicitly clears info, controlled migration |
| **Delete record/key/node** | Deletes entire entity | Only when business requires it; must evaluate cascades/relationships and recovery |

## 3. Safety Rules Before Every Modification

An operation should only be accepted after clearly establishing:

1. **Target and tenant:** Which exact record is being updated? `tenantId` should come from the authenticated context, not arbitrary request input.
2. **Permitted field list:** Users may edit `displayName` or `profile.avatarUrl`, but must not edit `role`, `balance`, `version`, or `tenantId`.
3. **Per-field semantics:** How do missing, null, empty string, zero, false, soft-delete, and hard-delete differ?
4. **Validity:** Validate type, length, value range, format, and cross-field constraints before writing.
5. **Concurrency condition:** If two clients edit the same object, should conflicts be detected, merged, or one favored?
6. **Atomic scope:** Are all changes in the request committed together? If spanning multiple stores, what is the coordination strategy?
7. **Outcome evidence:** Are missing record, wrong version, unauthorized, and post-commit timeout differentiated?

Illustrative flow:

```mermaid
flowchart TD
    A["Receive PATCH request"] --> B["Check permissions and tenant"]
    B --> C["Parse KEEP SET REMOVE"]
    C --> D["Validate and allowlist fields"]
    D --> E["Check version or condition"]
    E --> F["Atomic update operation"]
    F --> G{"Write confirmed?"}
    G -->|Yes| H["Return new representation or version"]
    G -->|Conflict| I["409 or 412 and resolution guidance"]
    G -->|Timeout| J["Check requestId and actual state"]
```

## 4. Common Data-Loss Traps

### 4.1. Read-Modify-Replace with an Incomplete DTO

```text
Client A reads:  {name=Lan, city=Hà Nội, points=350, version=7}
Client B edits:  points=400 and commits
Client A sends:  {name=Mai, city=Hà Nội, points=350}
Backend replaces whole record
Result:          points=350  (B's update lost)
```

This is a **lost update**. Use field-targeted updates or enforce a version check in the same write command. Reading `version` first and writing in a separate step leaves a race window; the version condition must be enforced **inside the storage engine**.

### 4.2. Replacing the Parent Object When Only Changing a Child Field

```json
{
  "profile": {
    "city": "Đà Nẵng"
  }
}
```

If MongoDB code runs `$set: {profile: {city: "Đà Nẵng"}}`, the remaining fields inside `profile` are replaced by the new object. To edit only `city`, update **`profile.city`**. Similarly, assigning a new property map in Neo4j or calling `SET` on a whole Redis key can erase parts omitted from the payload.

### 4.3. Auto-Generated Defaults on DTO Deserialization

Some mappers turn missing fields into `null`, `0`, or `false` during DTO deserialization; if that DTO is used for replacement, old data gets overwritten. For PATCH, the parser must preserve **per-field presence in the request**, or use a three-state representation; you cannot inspect Java field values after binding and guess whether the client actually sent them.

### 4.4. Running Update Commands Without Filters

Bulk updates lacking tenant/ID filters or matched-count safeguards can alter thousands of accounts. Migrations and admin tools need dry runs, matched/modified statistics, scope limits, audit logs, and rollback/compensation plans. Never build update operators such as `$set`, `$unset`, `REMOVE`, or key names directly from client input without an allowlist.

## 5. MongoDB: Update Fields/Paths, Avoid Replacing the Whole Document

MongoDB is a document store offering atomic operations **within a single document** via specialized update operators.

| Goal | Operator | Notes |
| --- | --- | --- |
| Add missing field or change value | `$set` | Write using **dotted path** to avoid replacing the parent object |
| Remove field | `$unset` | Differs from `$set: {field: null}`, since null remains a present BSON value |
| Increment counter | `$inc` | Atomic within one document; define numeric type and bounds |
| Rename field | `$rename` | Careful if target field exists; multi-step migration is usually safer |
| Array element ops | `$push`, `$pull`, `$addToSet`, array filters | `$unset` on an array index may replace the element with null rather than shrinking the array |
| Replace whole document | `replaceOne` | Absent fields are dropped from the replacement document; use intentionally |

### 5.1. Java Sync Driver: Update Only Permitted Fields and Increment Version

Suppose the account has `version: 7`, and the request changes the city and removes the avatar:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import org.bson.conversions.Bson;

MongoCollection<Document> users = database.getCollection("users");

Bson selector = Filters.and(
    Filters.eq("_id", userId),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", expectedVersion)
);

Bson update = Updates.combine(
    Updates.set("profile.city", "Đà Nẵng"),
    Updates.unset("profile.avatarUrl"),
    Updates.inc("version", 1)
);

UpdateResult result = users.updateOne(selector, update);

if (result.getMatchedCount() == 0) {
    // Cannot immediately conclude 404 vs. 409:
    // may not exist, wrong tenant, or version changed.
    throw new IllegalStateException("Not found or version conflict");
}
```

`email`, `displayName`, `loyaltyPoints`, and other parts of `profile` are untouched. `$inc` on `version` in the same command prevents two clients from both succeeding from version 7. To distinguish "not found" from "conflict", read back with **enforced authorization** while accepting that data may have changed again in the meantime.

If the client sends a field to delete as `null` under Merge Patch conventions, the backend translates it to `Updates.unset`, **not** `Updates.set("profile.avatarUrl", null)` unless it genuinely intends to keep the field with BSON null.

### 5.2. Rules for Nested Paths and Arrays

- `$set: {"profile.city": "Đà Nẵng"}` changes only the child path; `$set: {"profile": {"city": "Đà Nẵng"}}` replaces the entire `profile` object.
- For array elements, identify items by stable element ID and use `arrayFilters` when needed; updating by array index easily hits the wrong element under concurrent inserts/deletes.
- `$pull` removes array elements by condition, unlike `$unset` at an index. Before replacing an array with a new list, verify whether the user intended full array replacement.
- `upsert: true` can create a new record if the filter does not match. For edits requiring an existing record, keep upsert **disabled**.
- If modifying multiple documents with interdependent invariants, evaluate MongoDB transactions; single-document atomicity does not enforce invariants across multiple documents.

## 6. Redis: Hash Fields, Key-Value, and Atomic Updates

Redis commonly stores application data as **Strings**, **Hashes**, Sorted Sets, or other structures/modules. The term "field" applies directly mainly to **Redis Hashes**; a String key containing JSON is a single blob where `SET` replaces the whole value.

| Case | Redis Operation | Considerations |
| --- | --- | --- |
| Set/change field in hash | `HSET key field value` | Preserves other hash fields |
| Delete hash field | `HDEL key field` | Does not delete whole key unless the hash becomes empty |
| Read one field | `HGET key field` | `nil` can mean missing; null representation must be defined at application layer |
| Replace String key value | `SET key value` | Replaces entire key content; by default clears existing TTL unless appropriate option is passed |
| Delete key | `DEL key` | Deletes entire record, potentially removing data not meant to be deleted |
| Set TTL | `EXPIRE` or suitable TTL option | Expiration can vanish the whole key, not just one field of a basic Hash |

### 6.1. Updating Hashes Within Scope

```redis
HSET user:t-01:u-42 displayName "Lan" city "Hà Nội" points 350 version 7

HSET user:t-01:u-42 city "Đà Nẵng"
HDEL user:t-01:u-42 avatarUrl

HGETALL user:t-01:u-42
```

`HSET` on one field does not drop other Hash fields. However, two separate `HSET` and `HDEL` commands can be interleaved by another request. If you need a version check and a group of changes applied atomically, use a Lua script or optimistic concurrency with `WATCH`/`MULTI`/`EXEC`.

### 6.2. Java with Lettuce and a Version-Checking Script

An example script checking `version` and updating only an allowlisted field:

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local key = KEYS[1]
    local action = ARGV[2]
    local field = ARGV[3]
    local value = ARGV[4]

    if field ~= 'city' and field ~= 'avatarUrl' then
        return -2
    end
    if action ~= 'set' and action ~= 'delete' then
        return -2
    end
    if redis.call('EXISTS', key) == 0 then
        return -1
    end

    local currentText = redis.call('HGET', key, 'version')
    if currentText == false or currentText ~= ARGV[1] then
        return 0
    end
    local current = tonumber(currentText)
    if current == nil or current < 0
        or current >= 9007199254740991
        or current ~= math.floor(current) then
        return -3
    end

    if action == 'set' then
        redis.call('HSET', key, field, value)
    else
        redis.call('HDEL', key, field)
    end
    redis.call('HINCRBY', key, 'version', 1)
    return 1
    """;

String key = "user:t-01:u-42";
Long result = connection.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] {key},
    "7",
    "set",
    "city",
    "Đà Nẵng"
);

if (result == -1L) {
    throw new IllegalStateException("User does not exist");
}
if (result == 0L) {
    throw new IllegalStateException("Version conflict");
}
if (result == -3L) {
    throw new IllegalStateException("Version out of supported range");
}
if (result != 1L) {
    throw new IllegalArgumentException("Invalid patch");
}
```

`connection` is a managed Lettuce connection. `version` must be initialized as a non-negative integer in canonical decimal string form; the script compares strings first and caps the version below `2^53 - 1` to avoid Lua integer precision loss on increment. **Scripts execute without interleaving from other Redis commands, yet Redis Lua does not perform full rollback if a runtime error occurs after a write command.** Thus production code should validate inputs prior to writing, guard version overflow, cap string sizes, and test error paths. Production scripts should also enforce field-level permissions from the API rather than trusting client-passed field names directly.

**Failover note:** Atomicity during script execution and durability after primary failure are separate guarantees. If the response is lost after the script completes, retrying with the old `expectedVersion` will receive a conflict; the application should read back and compare by `requestId` rather than assuming the write never happened.

### 6.3. Hashes, JSON Blobs, and Redis Cluster

- Storing an entire JSON object in a Redis String and calling `SET` on each edit is a **full replacement**. To merge safely, use concurrency-protected read-modify-write or a structure/module designed for path updates.
- RedisJSON (if installed) provides dedicated path operations, which are **not** built into standard Redis Hashes/Strings. Verify semantics against the actual module/version.
- Redis Cluster requires multi-key operations to obey same-hash-slot command rules; the example above touches **only one key**.
- Basic TTL applies to the Hash key as a whole; deleting a field with `HDEL` is not per-field expiration. If business logic needs per-field TTL, choose features/structures supported by your version and configuration rather than extrapolating from key TTL.

## 7. Cassandra: Column Updates, UNSET, and Tombstones

Cassandra uses a CQL schema. "Adding a field" can mean **adding a column to a table** (schema migration) or **writing a value to an existing column for a row**. Do not conflate these two actions.

| Need | Approach | Effects and Limits |
| --- | --- | --- |
| Add column for new data | `ALTER TABLE ... ADD column type` | Changes schema; requires compatibility checks and migration rollout |
| Set value of regular column | `UPDATE table SET col = ? WHERE ...` | Writes only specified column; requires exact key |
| Remove value of column | `DELETE col FROM table WHERE ...` or deliberate null write | May generate tombstones; impacts reads/compaction |
| Skip a binding in statement | Driver `UNSET` | **Does not write** that column; differs from writing null |
| Delete whole row/partition | `DELETE FROM table WHERE ...` | Differs from deleting one column; needs matching key condition |
| Change column set in schema | Planned migration | Binding a non-existent field does not auto-create a column |

### 7.1. UPDATE Writes Only Specified Columns

Suppose we have:

```sql
CREATE TABLE customer_by_id (
    tenant_id text,
    customer_id text,
    display_name text,
    avatar_url text,
    version bigint,
    PRIMARY KEY ((tenant_id), customer_id)
);
```

Changing display name without touching `avatar_url`:

```sql
UPDATE customer_by_id
SET display_name = 'Mai'
WHERE tenant_id = 't-01'
  AND customer_id = 'u-42';
```

Cassandra writes by column and has semantics different from SQL row transactions. There is no need to re-assign `avatar_url` just to keep it; rewriting the full record can lose concurrent updates, create unnecessary timestamps/cells, or alter TTLs.

### 7.2. Java Driver 4: Version Condition with LWT

When two clients updating the same profile must be detected, e.g.:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement updateName = session.prepare(
    "UPDATE customer_by_id " +
    "SET display_name = ?, version = ? " +
    "WHERE tenant_id = ? AND customer_id = ? " +
    "IF version = ?"
);

long oldVersion = 7L;
Row casResult = session.execute(
    updateName.bind(
        "Mai", oldVersion + 1,
        "t-01", "u-42", oldVersion
    )
).one();

boolean applied = casResult != null
    && casResult.getBoolean("[applied]");

if (!applied) {
    // Check absent record or version mismatch;
    // do not overwrite data just updated by another client.
}
```

`session` is an initialized `CqlSession`. `IF version = ?` uses a **lightweight transaction (LWT)**, which costs more than a normal write; measure latency/throughput and evaluate topology, consistency level, and serial consistency. The table must have partition/clustering keys suited to the operation; LWT does not provide RDBMS-style multi-partition atomic transactions.

### 7.3. Missing Bindings, NULL, and DELETE

In the Java Driver, when a statement parameter is **UNSET**, the server skips writing the column bound to that parameter. When **binding null** to a regular column in an update or running `DELETE col`, Cassandra records the deletion as a **tombstone**. Tombstones are part of consistency/replication and carry read, storage, and compaction costs; design bulk deletion workflows carefully.

Suppose you need to clear the avatar and bump version in one conditional write:

```sql
UPDATE customer_by_id
SET avatar_url = null,
    version = 8
WHERE tenant_id = 't-01'
  AND customer_id = 'u-42'
IF version = 7;
```

This statement **clears the column's value**, rather than dropping the column from the schema. Never use null to represent "the client omitted this field". Fields absent from a PATCH must be omitted at statement-construction/binding time to avoid unintended tombstones.

**TTL is another way data disappears:** If a value is written with a TTL, the cell expires per Cassandra rules. When updating a field again or mixing different TTL options, check actual expiration times; do not treat "updating one column" as refreshing an intact snapshot of the row.

### 7.4. Dropping Fields in Cassandra Migrations

A safe sequence is normally: update applications to stop reading the old column → backfill/migrate retained data → stop writing the old column → audit dependent queries → only then consider dropping the column/schema. Running `ALTER TABLE DROP` carries version-specific constraints and caveats; study migration strategies and backups before running against live data.

## 8. Neo4j: SET, REMOVE, and Preserving Properties on a Node

Neo4j represents data via nodes, relationships, and **properties**. Single-property assignments have different semantics from replacing the whole property set.

| Cypher | Meaning |
| --- | --- |
| `SET n.city = 'Đà Nẵng'` | Sets only the `city` property |
| `REMOVE n.avatarUrl` | Removes the `avatarUrl` property |
| `SET n.avatarUrl = null` | Removes the property per Neo4j semantics: properties cannot store null as a present value |
| `SET n += $patch` | Adds/overwrites properties in the map; others preserved; null values in the map remove those properties |
| `SET n = $properties` | Replaces the node's entire property set with the new map; properties absent from the map are removed |
| `DELETE n` / `DETACH DELETE n` | Deletes the node, not a property; must check relationship constraints |

### 8.1. Java Neo4j Driver: Updating One Property with Version

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String cypher = """
    MATCH (u:User {tenantId: $tenantId, id: $userId})
    WHERE u.version = $expectedVersion
    SET u.city = $city,
        u.version = u.version + 1
    RETURN u.version AS newVersion
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    Long newVersion = neoSession.executeWrite(tx -> {
        var records = tx.run(cypher, Map.of(
            "tenantId", "t-01",
            "userId", "u-42",
            "expectedVersion", 7L,
            "city", "Đà Nẵng"
        )).list();

        if (records.isEmpty()) {
            return null; // Record did not match or version conflicted.
        }
        return records.get(0).get("newVersion").asLong();
    });

    if (newVersion == null) {
        throw new IllegalStateException("Not found or version conflict");
    }
}
```

`neo4jDriver` is pre-initialized and reused across the application. `MATCH` requires the node to already exist; `MERGE` can create a new node, so use it only when you truly want upsert under proper constraints. Enforce uniqueness constraints on identifiers within the designed scope, because if `MATCH` matches multiple nodes, one statement could update multiple nodes.

**When removing a property:** Replace `SET u.city = $city` with `REMOVE u.city` inside the same transaction while still incrementing version. If `$city = null` in a `SET` clause, Neo4j deletes the property; applications should use explicit REMOVE commands/intents rather than accidentally deleting when a mapper produces null.

### 8.2. Replacing the Whole Map Is a Different Operation

```cypher
MATCH (u:User {id: $id})
SET u += {city: 'Đà Nẵng'}
RETURN u
```

The command above only adds/changes `city`. In contrast:

```cypher
MATCH (u:User {id: $id})
SET u = {city: 'Đà Nẵng'}
RETURN u
```

The second command **strips away all other properties**, including `id`, unless a constraint blocks it. Never implement a PATCH API with `SET n = $payload`. For relationship properties, similar rules apply, plus you must identify the exact edge being modified.

## 9. Comparing Operations Across Stores

| Goal | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Add/change existing field | `$set` path | `HSET` hash field | `UPDATE SET col=?` | `SET n.field=value` |
| Delete field | `$unset` | `HDEL` | `DELETE col` or write null (tombstone) | `REMOVE n.field` or assign null |
| Leave unsent fields unchanged | Omit operator for field | Do not invoke command on that field | Omit column or use proper UNSET binding | Omit property from `SET`/map |
| Risk of overwriting whole record | `replaceOne`, `$set` parent object | `SET` full key, writing JSON blob | Building statement writing all columns from DTO | `SET n = $properties` |
| Concurrent contention | Conditional filter + version or transaction | Lua/WATCH/MULTI | LWT `IF ...` when CAS is needed | Transaction + version condition |
| Removing many values | `$unset`/transaction, schema migration | Selective `HDEL`/`DEL` | Tombstones/DELETE impact performance | REMOVE/SET null; relationships handled separately |
| Schema evolution path | Flexible schema, yet needs validation/migration | Key/hash conventions, serialization version | CQL schema requires migration | Flexible properties, constraints/indexes |

There is no single generic "update field" operator with identical semantics across all four stores. The Java layer should define a **domain command** such as `ChangeDisplayName` or `RemoveAvatar` and translate it to each store's native operations with validation and concurrency control.

## 10. Designing PATCH Handling in Java

### 10.1. Preserving the Difference Between Missing and Null

Suppose the API contract defines: `displayName` is required and cannot be removed; `avatarUrl` is optional, and JSON `null` means delete. Use Jackson `JsonNode` to check **presence** before reading values:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Iterator;
import java.util.Set;

enum ChangeKind { KEEP, SET, REMOVE }
record FieldChange(ChangeKind kind, String value) {}

static FieldChange readTextPatch(
    JsonNode root, String field, boolean nullable
) {
    if (!root.has(field)) {
        return new FieldChange(ChangeKind.KEEP, null);
    }

    JsonNode node = root.get(field);
    if (node.isNull()) {
        if (!nullable) {
            throw new IllegalArgumentException(
                "Field cannot be removed: " + field
            );
        }
        return new FieldChange(ChangeKind.REMOVE, null);
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException(
            "Field must be a string: " + field
        );
    }
    return new FieldChange(ChangeKind.SET, node.textValue());
}

static void validateKeys(JsonNode patch) {
    if (!patch.isObject()) {
        throw new IllegalArgumentException("Expected JSON object");
    }
    Set<String> allowed = Set.of("displayName", "avatarUrl");
    Iterator<String> names = patch.fieldNames();
    while (names.hasNext()) {
        String name = names.next();
        if (!allowed.contains(name)) {
            throw new IllegalArgumentException(
                "Unsupported field: " + name
            );
        }
    }
}

// After validateKeys(patch):
// FieldChange name = readTextPatch(patch, "displayName", false);
// FieldChange avatar = readTextPatch(patch, "avatarUrl", true);
```

For nested Merge Patch, the parser must traverse the tree with recursive merge semantics; the example above is a **flat PATCH API with explicit conventions**, not a full RFC 7396 implementation. After parsing, still validate empty strings, URL/name lengths, permissions, and version before calling the driver.

For booleans or numbers, never use `if (value)` as a "was it sent?" check: `false` and `0` are meaningful values and must be SET when explicitly sent by the client.

### 10.2. Translating Domain Commands into Storage Operations

A processing flow should preserve intent:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as NoSQL store
    C->>A: PATCH + expectedVersion + requestId
    A->>A: Parse KEEP/SET/REMOVE and allowlist
    A->>A: Validate permissions, types, and invariants
    A->>D: Conditional update on ID, tenant, and version
    alt update succeeds
        D-->>A: new version
        A-->>C: 200/204, new ETag
    else version mismatch
        D-->>A: condition not matched
        A-->>C: 409/412 per contract
    else timeout after send
        A->>D: Query requestId/state
        A-->>C: verified outcome or indeterminate status
    end
```

The application should check `expectedVersion`/ETag or an appropriately designed condition. A request modifying multiple fields of the same document/hash/node needs **one single conditional update** if the contract promises atomicity; do not split into independent commands and report success when only the last command ran.

### 10.3. Idempotency and Timeouts

If the database commits successfully but the response is lost on the network, Java may hit a timeout and retry. Reading back `version` confirms a change occurred, yet **does not prove which request made it** under concurrent clients. For critical operations, attach a `requestId` or `operationId` to the record/audit log or a durable deduplication mechanism within the same transaction boundary whenever possible.

- For `SET field = constant`, resending may have little effect on the field's value, yet may still increment version, trigger events, and update timestamps again.
- For `$inc`/`HINCRBY`, retrying without idempotency can **increment twice**.
- For REMOVE, retries must distinguish a field removed by the earlier attempt of the same request from a field that was already absent; behavior when removing an absent field must be specified.
- Retry transient errors with bounded attempts and backoff within an overall request deadline; schema, permission, validation, and version-conflict errors will never resolve through endless retries.

## 11. Adding, Renaming, and Removing Fields Across Multi-Version Deployments

Data-structure changes can happen while multiple Java instances and older clients are still running old code. Moving `displayName` to `preferredName` via **expand → migrate → contract** reduces data-loss risk:

1. **Expand:** Add capability to read the new field; define fallback to the old field when unmigrated. In Cassandra, run schema migration adding the column before new code writes to it.
2. **Shift writes:** Write the new field, and if old clients must remain supported, dual-write for a bounded period with consistency checks; do not leave both fields as dual sources of truth long-term.
3. **Backfill:** Migrate historical data in small batches, populating the new field only when absent or guarded by version/timestamp; never overwrite recent user updates.
4. **Verify:** Reconcile record counts, compare values, track error metrics, and monitor whether old clients still read the legacy field.
5. **Contract:** Once all consumers have switched and a restore/rollback plan exists, stop writing and remove the legacy field in a controlled manner. Evaluate impacts on indexes, TTL, tombstones, and analytics pipelines.

Example data during migration:

```json
{
  "id": "u-42",
  "displayName": "Lan",
  "preferredName": "Lan",
  "schemaVersion": 2
}
```

If a user changes their name to "Mai" while backfill is running, the backfill job must not overwrite `preferredName` back to "Lan". Use a "populate only if absent" or version-checked condition in the same operation, followed by a reconciliation pass. Avoid migrations implemented as `read old → replace entire record`.

### 11.1. Difference Between "Remove from API" and "Delete Data"

Removing a field from an API response is not equivalent to physically deleting it from the database. Personal-data erasure requirements must account for primary stores, replicas, caches, event logs, backups, search indexes, and retention lifecycles per policy; a single `$unset` or `HDEL` affects only one place. Distinguish **hiding from UI**, **soft delete**, **dropping a schema field**, and **purging data system-wide**.

## 12. Observing and Testing Preservation Guarantees

Before and after a PATCH, verify both **fields that must change** and **fields that must stay untouched**.

| Test case | Setup | Acceptance criterion |
| --- | --- | --- |
| Change only field A | Send PATCH `city`, record has `email`/`points`/`avatarUrl` | `city` changes; all other fields preserved |
| Add new field | Send `avatarUrl` when record lacks it | Field appears, no old data lost |
| Delete optional field | Send explicit REMOVE/null per contract | Exact field disappears; parent object not deleted |
| Field omitted from request | Omit `displayName` from PATCH | Does not write `null` or empty string to database |
| Special values | Set `false`, `0`, `""` on valid fields | Not confused with missing; validated per business rules |
| Nested JSON | Edit only `profile.city` | `profile.avatarUrl` and sibling keys remain intact |
| Arrays | Delete one element by ID | Does not delete wrong element if indices shifted |
| Concurrent edit of two fields | Two clients edit different fields nearly simultaneously | Clear version/merge contract, no lost update |
| Concurrent edit of same field | Both send version 7 | Two updates cannot both succeed if contract uses CAS |
| Missing ID or wrong tenant | ID exists under another tenant | Does not edit cross-tenant data; avoids excessive disclosure |
| Unknown field | Client attempts to edit `role` or `tenantId` | Request rejected; zero mutations |
| Timeout after commit | Drop response after update | Retry/reconcile does not duplicate counters or events |
| TTL/tombstones | Redis key has TTL; Cassandra column has TTL | Update does not unintentionally drop or retain data parts |
| Concurrent migration | Backfill runs while client updates new field | Backfill never overwrites newer data |
| Bulk migration | Run on subset of tenants | Exact expected records updated; logs and recovery plan exist |

In logs/metrics, record `operationId`, tenant in policy-compliant form, allowed field names, operation type, before/after versions, matched/modified counts, errors, and duration. Never log sensitive field values, tokens, or passwords. Use query/tombstone/latency metrics to spot post-deployment regressions.

## 13. Practice Exercise: Customer Profile Updates

**Context:** A Java application manages customer profiles, caching, and a contact graph. The primary profile store is MongoDB, a cache lives in a Redis Hash, edit history is in Cassandra, and relationship nodes live in Neo4j.

Define three business commands:

```text
ChangeDisplayName(userId, newName, expectedVersion, requestId)
SetAvatarUrl(userId, newUrl, expectedVersion, requestId)
RemoveAvatarUrl(userId, expectedVersion, requestId)
```

Requirements:

1. **Data contract:** Define which fields are editable vs. protected; handle missing, explicit null, empty string, and tenant permissions.
2. **MongoDB:** Write `updateOne` using `$set`/`$unset` with dotted paths, filtering by `tenantId + _id + version`. Prove that updating `profile.city` does not lose `profile.avatarUrl`.
3. **Redis:** Design the Hash cache and Lua/CAS to update a single field by version; decide whether cache invalidation is required after MongoDB commit. Do not assume both stores commit atomically together.
4. **Cassandra:** Store event history with a unique event key or idempotency mechanism. If updating an existing column, distinguish skipping a binding from writing null/tombstones.
5. **Neo4j:** Write `SET` and `REMOVE` on the exact node, guarding version and tenant, avoiding `SET n = $map` when modifying a single property.
6. **Concurrency test:** Two concurrent requests sharing `expectedVersion` must behave per contract; one must not silently overwrite the other.
7. **Timeout test:** Simulate response loss after MongoDB commits, then retry with the same `requestId`. Propose how to determine the command was already applied to avoid emitting duplicate events.
8. **Migration:** Add `preferredName` and remove `displayName` once old code is retired. Outline each step, backfill condition, and reconciliation method.

**Evaluation rubric:** Simply calling `$set`, `HSET`, or `SET` is insufficient. Solutions must explicitly present keep/remove contracts, record-matching conditions, lost-update prevention, cache-sync ordering, and tests proving unrelated fields are preserved.

## 14. Pre-Production Checklist for PATCH Operations

- [ ] Distinguish KEEP, SET, REMOVE, and SET_NULL (if needed) from requests prior to DTO mapping.
- [ ] Explicitly specify `PUT`, Merge Patch, JSON Patch, or custom PATCH semantics.
- [ ] Enforce field/path allowlist, schema validation, authorization, and tenant isolation.
- [ ] Use field/path-level updates when business logic changes only part of a record; avoid accidental full replacement.
- [ ] Specify version/CAS conditions or concurrency conflict resolution explicitly.
- [ ] Understand null/missing semantics in MongoDB, Redis Hash/String, Cassandra, and Neo4j.
- [ ] Control arrays/collections, TTL, tombstones, upsert, and deletion side effects.
- [ ] Implement idempotency, `requestId`, and handling for indeterminate writes on timeout.
- [ ] Plan field add/rename/remove migrations with compatibility, backfill, verification, and rollback.
- [ ] Test both **fields that must change** and **fields that must stay**, multiple client versions, and concurrent updates.
- [ ] Monitor affected record counts, concurrency errors, performance, audit logs, and sensitive-data hygiene.

**Completion criteria:** Adding, changing, or deleting fields is properly designed when it **affects only requested fields**, **loses zero remaining values**, **preserves business invariants under concurrency**, and **provides verifiable outcomes across retries, failovers, and migrations**. Given the distinct native mechanisms of MongoDB, Redis, Cassandra, and Neo4j, the Java application must translate the same business intent into the operation suited to each storage engine.
