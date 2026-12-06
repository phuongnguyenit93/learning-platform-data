# Overwriting the Entire Object When Only One Field Should Change

A request to change a display name can accidentally wipe out an address, notification preferences, or access permissions if a Java application turns the request payload into the entire new state in the database. This bug occurs when developers confuse **resource replacement** with **partial update**, or read the whole object, mutate it in memory, and write it back after someone else has already updated it.

In the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, this issue must be viewed per storage model: MongoDB operates on documents, Redis may store JSON strings or hashes, Cassandra updates specified columns, and Neo4j updates properties on nodes or relationships. A single Java method named `save` can generate vastly different commands. Safety depends on the actual command sent to the store and the guards protecting it.

## 1. Recognizing the Bug From a Small Request

Suppose a stored profile is:

```json
{
  "userId": "u-42",
  "displayName": "An",
  "email": "an@example.test",
  "preferences": {
    "language": "vi",
    "emailNotifications": true
  },
  "version": 8
}
```

The user sends only:

```json
{
  "displayName": "An Nguyễn"
}
```

If the persistence layer treats this payload as the entire new profile, fields omitted from the request can be deleted. If the app maps the request into an entity with `email = null` and `preferences = null`, another mapper may write those nulls back to the database. Both violate the original intent: changing only `displayName`.

A proper contract must distinguish three independent cases:

| Input State | Intended Meaning to Decide |
|---|---|
| Field absent | Keep the currently stored value unchanged |
| Field present with a new value | Set the new value after validation |
| Field present with `null` | Delete the field, store null, or reject per API contract |

These three meanings cannot be inferred from a single nullable Java property. Under many JSON mappers, both an omitted field and an explicit `null` deserialize to `null` in the DTO.

## 2. Two Mechanisms That Lose Data

### 2.1. Replacing With Incomplete Data

The application skips reading current state, takes partial input, and executes a command replacing the entire document, JSON string, or property map. Missing fields vanish even with a single writer.

A DTO built for a rename screen is not a complete snapshot of a profile. Similarly, a projection query fetching only `displayName` cannot serve as the basis for whole-object replacement.

### 2.2. Writing Back a Stale Snapshot

The application reads the full profile, yet holds that snapshot too long:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Data Store
    participant B as Request B
    A->>DB: Read profile version 8
    B->>DB: Read profile version 8
    A->>DB: Write whole profile: change displayName
    B->>DB: Write whole profile: change language from stale snapshot
    Note over DB: A's new name is overwritten by B's stale value
```

This is a form of lost update. Each write command can be atomic and return success while still producing a business bug. Single-command atomicity does not protect a **read → modify in Java → write** sequence from concurrent writers.

Updating only the target field prevents two requests editing independent fields from overwriting each other. However, two requests both editing `displayName` may still need conflict resolution. Partial updates and concurrency control solve two different problems.

## 3. MongoDB: Distinguish Replacement From Update Operators

### 3.1. `replaceOne` Requires a Complete Replacement Document

The following is dangerous if `replacement` is built from a name-only request:

```java
Document replacement = new Document("displayName", request.displayName());

users.replaceOne(
    Filters.eq("_id", userId),
    replacement
);
```

When a matching document is found, `replaceOne` replaces its contents with the replacement document per MongoDB rules. An existing `_id` is preserved when omitted from the replacement; all other business fields are not automatically retained. Do not mistake replacement for merging fields of two documents.

Framework method names can hide this distinction. Before calling `save`, check whether it emits a replacement, an update operator, or something else—and whether framework versioning is actually enforced.

### 3.2. Updating the Exact Field Path

With the MongoDB Java Sync Driver, renaming can be written as:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = users.updateOne(
    eq("_id", userId),
    set("displayName", newDisplayName)
);

if (result.getMatchedCount() == 0) {
    throw new IllegalStateException("Profile not found");
}
```

This assumes `users` is a `MongoCollection<Document>`, input is validated, and the operation uses an acknowledged write concern. Do not enable `upsert` if business rules only allow updating existing profiles.

`getMatchedCount()` tells you whether the filter matched a document. `getModifiedCount()` can be 0 when the new value equals the old value, so never treat zero modified count as “profile not found”.

### 3.3. Replacing a Subdocument Can Still Wipe Sibling Fields

These two commands are not equivalent:

```javascript
// Replaces all of preferences: emailNotifications may be lost.
db.users.updateOne(
  { _id: "u-42" },
  { $set: { preferences: { language: "en" } } }
)

// Modifies only one attribute inside preferences.
db.users.updateOne(
  { _id: "u-42" },
  { $set: { "preferences.language": "en" } }
)
```

In Java, the second corresponds to `set("preferences.language", "en")`. The schema must permit that path: you cannot traverse through a parent field currently holding a scalar or null as if it were a subdocument.

For arrays, replacing the entire array to edit one element carries the same risk. Identify elements stably and use appropriate array update operators, ensuring element filters match only intended targets. Rely on array indices only when ordering and concurrency are controlled.

### 3.4. Add Version Checks When Stale Reads Must Be Detected

If the rename decision depends on state at version 8, include version in the filter and increment it in the same command:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = users.updateOne(
    and(eq("_id", userId), eq("version", expectedVersion)),
    combine(
        set("displayName", newDisplayName),
        inc("version", 1L)
    )
);

if (result.getMatchedCount() == 0) {
    throw new IllegalStateException(
        "Profile not found or already updated; re-read required"
    );
}
```

The filter condition and mutation on a single document execute atomically. When two requests carry `expectedVersion = 8`, only one matches and bumps version to 9. The other must handle the conflict rather than blindly bumping `expectedVersion` and re-applying stale data.

This only holds across the board if every relevant write path follows the version convention. A background job editing the same data without bumping `version` breaks conflict detection.

## 4. Redis: JSON Strings vs. Hashes Have Different Write Units

### 4.1. `GET` Then `SET` JSON Overwrites the Entire Value

When storing a profile as a JSON string at `user:u-42`, a `SET` replaces the key's entire value. This sequence risks overwriting concurrent updates:

```text
GET user:u-42
→ deserialize to User in Java
→ change displayName
→ serialize entire User
SET user:u-42 <new json>
```

Even if all fields are serialized, the new JSON may still hold stale field values. Beyond payload fields, watch TTL: a plain `SET` replaces the value and clears existing expiration unless configured to preserve or reset TTL explicitly. Renaming a user must not accidentally turn temporary data into permanent data.

If you must keep whole-JSON strings, use optimistic locking with `WATCH`: read the value, compute the new state, and write inside `MULTI`/`EXEC`. If the key changed after `WATCH`, the transaction aborts and the app re-reads. Bound retry counts and keep the whole sequence on the proper connection per client API rules.

Merely placing `GET` and `SET` in one Java thread, or wrapping only `SET` in a transaction, does not guard the window since the earlier read.

### 4.2. Hashes Support Per-Field Updates

When structure and access patterns fit, store independent attributes in a hash:

```redis
HSET user:u-42 displayName "An" email "an@example.test" language "vi"
HSET user:u-42 displayName "An Nguyễn"
```

The second command preserves `email` and `language`. Use `HDEL` when business logic requires removing a field, rather than deleting and recreating the whole hash.

Caveats:

- `HSET` updates fields yet also creates the key if absent. If only existing profiles may be edited, guard existence atomically alongside the write.
- A hash is a flat field/value map; dots in field names do not create nested trees. If `preferences` is a JSON string inside one hash field, replacing that field still overwrites all nested preferences.
- Storing multiple fields in a hash does not automatically provide version control. Concurrent edits to the same field still need conflict rules if required.
- When combining version checks and writes in Lua or transactions, validate inputs and data types upfront. Execution atomicity does not mean Redis rolls back prior writes on runtime errors.

For invariants spanning multiple attributes—e.g., `status` and `approvedBy` must change together—design a single guarded atomic operation instead of separate commands.

## 5. Cassandra: Do Not Confuse Per-Column Upserts With Whole-Row Replacement

Cassandra behaves differently from MongoDB. An `INSERT` naming only certain columns does not automatically delete unmentioned columns. Plain `INSERT` and `UPDATE` have upsert semantics for the specified cells.

Risk usually enters via Java: a mapper generates statements listing every column and binds `null` for fields omitted in the request, or the app recalculates a collection from a stale read and reassigns the whole collection.

### 5.1. Specify Only Columns That Changed

Given an illustrative table:

```sql
CREATE TABLE user_profile (
    user_id text PRIMARY KEY,
    display_name text,
    email text,
    language text,
    version bigint
);
```

Updating the name:

```sql
UPDATE user_profile
SET display_name = ?
WHERE user_id = ?;
```

This does not require reading or rewriting `email` and `language`. However, due to upsert semantics, it can create a row for a nonexistent key. If business rules require the row to exist, consider `IF EXISTS` and weigh lightweight transaction overhead.

In native protocol/drivers supporting `UNSET`, unset values express omitting a column from binding in suitable statements. That differs from `null`: writing `null` to a column normally clears the value and generates a tombstone. Never map absent Java properties to `null` bind parameters when the request meant to leave those columns untouched.

### 5.2. Version Checks Must Sit Inside a Conditional Write

A conflict-detecting update pattern:

```sql
UPDATE user_profile
SET display_name = ?, version = ?
WHERE user_id = ?
IF version = ?;
```

The application passes the new version and expected version, then inspects `[applied]`. Simply assigning `version` in `SET` without an `IF` condition does not stop two writers working off stale reads.

This is a lightweight transaction with consensus cost and specific consistency settings. Avoid applying it blindly to independent columns that do not need conflict detection. Conversely, raising consistency levels on normal reads/writes does not turn read–modify–write into compare-and-set.

### 5.3. Collections Also Have Update Scopes

Assigning a whole map, set, or list replaces that collection's contents. To update a single map entry, use key-level map updates or collection operators matching the data type.

Do not pull a large collection into Java, mutate one element, and rewrite the entire collection just for mapper convenience. For frequent concurrent updates, modeling elements as separate rows can clarify write units and prevent oversized collections.

## 6. Neo4j: Replacing a Property Map Differs From Updating Properties

In Cypher, these two forms mean different things:

```cypher
// Replaces the node's property set with the supplied map.
MATCH (u:User {userId: $userId})
SET u = $properties
RETURN u;
```

```cypher
// Sets only the displayName property.
MATCH (u:User {userId: $userId})
SET u.displayName = $displayName
RETURN u;
```

If `$properties` contains only `displayName`, the first form wipes out `email`, `userId`, and every other property on the node. It does not remove node labels or relationships; the replacement scope is the property map.

Cypher also supports map merging via `+=`:

```cypher
MATCH (u:User {userId: $userId})
SET u += $patch
RETURN u;
```

`+=` preserves properties absent from the map while adding or overwriting listed ones. `null` values inside `$patch` remove the corresponding properties. Thus you must still distinguish absent vs. null fields and restrict which properties may be updated.

Never pass arbitrary JSON request keys straight into `$patch`. Callers must not be able to overwrite `userId`, `role`, or internal attributes simply by including them in the payload.

Transactions group graph mutations into one commit unit, yet you still must evaluate how the transaction reads, locks, and writes to guard against stale decisions. Never assume any arbitrary version predicate stops lost updates across all Cypher/transaction structures. When version-based concurrency control is required, design Neo4j-appropriate locking/checks and verify under concurrent writers.

## 7. Designing the Java Layer to Preserve Update Intent

### 7.1. Use Narrowly Scoped Business Commands

A method like this reveals too little:

```java
void save(User user);
```

When a flow only renames a user, a clearer contract is:

```java
record ChangeDisplayName(
    String userId,
    String newDisplayName,
    long expectedVersion
) {}

interface UserProfileRepository {
    ChangeResult changeDisplayName(ChangeDisplayName command);
}

enum ChangeResult {
    UPDATED,
    NOT_FOUND_OR_CONFLICT
}
```

This is an illustrative contract; repositories need not all share identical return enums. The key is that the storage layer knows exactly which fields change and which preconditions must hold—without accepting an entire entity just to update one value.

Do not report `NOT_FOUND` when your evidence is solely that the combined ID-and-version filter matched nothing. An extra query can disambiguate if needed, bearing in mind concurrent changes can happen between checks.

### 7.2. Model Field Presence Explicitly

For multi-field patch APIs, use a representation that distinguishes:

```text
ABSENT          → do not write field
PRESENT(value)  → validate and write value
PRESENT(null)   → handle per field's delete/null policy
```

Use custom wrapper types, JSON trees, or framework-supported patch types. `Optional<T>` alone fails to solve this if deserialization collapses absent fields and explicit `null` into the same state.

From that explicit model, build updates restricted to an allowlist of editable fields. Avoid utilities that copy every property from request to entity and save the whole entity. For dynamic document paths or graph property names, validate both field names and per-field authorization.

### 7.3. Pick an Appropriate Versioning Granularity

A single profile-wide version is simple, yet can trigger conflicts between independent edits like changing an avatar vs. language. You can accept that conflict for simplicity, or split aggregates/version units when fields are genuinely independent.

Never split versions merely to reduce conflicts when invariants span multiple fields. Fields that must stay consistent together belong under the same update condition and atomic unit.

## 8. Errors, Retries, and Responses Must Preserve Semantics

When a write times out, the app may not know whether the database applied it. Handling depends on the update type:

| Update Operation | Retry Considerations |
|---|---|
| Set a field to a concrete value | Usually value-repeatable, yet still consider versions and interleaved changes |
| Increment counters or append items | Blind retries can apply multiple times |
| Write with `expectedVersion` | Retry may fail to match because the prior attempt already succeeded |
| Whole replacement from stale snapshot | Retry risks overwriting even newer changes |

Never catch every exception and re-invoke `save` with the same stale entity. Use driver retries where suitable for the operation type; add request IDs or deduplication when business rules require knowing whether a command already ran.

Conflict responses should lead to re-reading fresh state and re-deciding. For user edits, prompt the user to reconcile changes. For automated jobs, retry only after recomputing from fresh data with bounded retries.

## 9. Scenarios to Verify

These test cases separate a properly scoped update from an implementation that only works single-threaded:

1. **Preserve out-of-scope fields:** change `displayName` and assert `email`, permissions, and other settings remain intact.
2. **Preserve sibling nested fields:** change `preferences.language` and assert `preferences.emailNotifications` is not lost.
3. **Sparse DTO:** a request omitting `email` must not clear `email` unless explicitly specified by contract.
4. **Intentional null:** absent, null, and empty string follow three distinct defined rules.
5. **Concurrent edits to different fields:** interleave two updates deliberately and assert both persist or follow version conflict policy.
6. **Concurrent edits with same version:** under optimistic locking, exactly one succeeds and the other gets a conflict.
7. **Missing entity:** updates must not silently create entities when upsert is disallowed.
8. **Disallowed attributes:** payloads containing `role`, identifier keys, or internal fields are rejected or ignored per explicit contract.
9. **Storage metadata:** verify Redis TTLs, Cassandra null/unset behavior, and version/audit fields are not inadvertently altered.
10. **Ambiguous timeout outcomes:** no duplicate effects and no blind overwrites from stale snapshots.

To reproduce lost updates, synchronize two clients or transactions right after reading. Sequential single-threaded tests almost never expose this bug.

## 10. When Is Whole-Object Replacement the Right Choice?

Full replacement makes sense when callers own and supply **the entire authoritative state** of an object—for example, replacing a small configuration managed as a complete resource. Even then, explicitly specify:

- Which fields belong to the replaceable resource vs. system-managed metadata.
- Whether omitting a field intentionally deletes it or fails validation.
- Which version or condition guards against stale-snapshot overwrites.
- Behavior for missing targets, TTLs, and identifier keys.
- Whether data size and read/write overhead remain acceptable.

When a requirement only asks to update a single field, preserve that intent all the way from request, DTO, and repository down to the driver command. Scoped updates curb data loss; proper concurrency conditions protect decisions made from read state.
