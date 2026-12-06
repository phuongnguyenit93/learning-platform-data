# Distinguishing Absent Fields, Null, and Default Values

## Learning Objectives

After this lesson, you will be able to:

- Accurately distinguish an **absent/missing field** (*missing/absent*), a **present field with `null`** (*explicit null*), and a **field with a default value** (*default value*).
- Explain why `0`, `false`, empty strings, and empty lists are usually **real values**, not synonymous with missing data.
- Design create, replace, and partial update contracts so they do not accidentally overwrite or delete data.
- Map these states accurately when using Java with MongoDB, Redis, Cassandra, and Neo4j.
- Identify cases where a storage engine **cannot represent all three states**, and choose an explicit encoding accordingly.
- Organize schema evolution, migrations, testing, and error observability without corrupting data semantics.

## 1. Three States That Look Similar but Carry Different Meanings

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access multiple NoSQL models: MongoDB's document model, Redis's key-value model, Cassandra's wide-column model, and Neo4j's graph model. Before choosing a driver, you need to agree on a seemingly simple question: **if an attribute has no value, what is the system trying to express?**

Consider a user profile with an optional `nickname` attribute:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

These three JSON payloads are not equivalent:

1. **Absent:** the document does not contain the `nickname` key; in a partial update request, this usually means **no change requested**.
2. **Present with `null`:** the key is present and its JSON value is `null`; in a PATCH API designed around this convention, the caller may want to **clear/delete the nickname**.
3. **Present with an empty string:** the key is present and its value is `""`; this is a `string`-typed value that may be valid or rejected by business validation, but it is **neither `null` nor an absent key**.

A **default value** is a different concept: the application or schema defines a value to be used when a specific condition occurs, such as `notificationEnabled = true` for a new user. A default value may exist only in memory at read time, or it may have been **physically written** to the data store.

| JSON Representation | State | Possible Meaning in PATCH | Is There Real Data? |
| --- | --- | --- | --- |
| `{}` | Missing field | Keep existing value | No field in payload |
| `{"nickname":null}` | Explicit `null` | Clear nickname if contract allows | Field present, value is null |
| `{"nickname":""}` | Empty string | Set nickname to empty string | Yes |
| `{"retryCount":0}` | Number 0 | Set counter to 0 | Yes |
| `{"enabled":false}` | Boolean false | Disable feature | Yes |
| `{"tags":[]}` | Empty list | Replace list with empty list | Yes |

The contract must **define** the meaning of each state; there is no universal rule that `null` always means "delete." For example, in an incomplete input form, `null` may express "unknown"; in another endpoint, `null` may be disallowed altogether.

### 1.1. Three-State Model in Memory

You can visualize it as:

~~~text
                   Field in payload
                          |
              +-----------+-----------+
              |                       |
           Absent                  Present
              |                       |
           ABSENT            +---------+---------+
                             |                   |
                            null           Non-null value
                             |                   |
                       EXPLICIT_NULL           VALUE
~~~

**Default is not a fourth input state.** It is a **processing rule** that may apply to one or more states depending on the use case. For instance, when creating an account, an absent `enabled` field may cause the application to choose `true`; when updating an account, an absent `enabled` field may preserve the existing value.

## 2. Distinguishing Semantics Across Create, Replace, and Patch

Suppose a profile has three attributes:

- `nickname`: optional, allowed to be cleared.
- `enabled`: required, enabled by default for new users.
- `tags`: list of labels, defaulting to empty **on creation**.

A consistent API design:

| Field in Request | Create | Partial Update (PATCH) | Full Replace (PUT) |
| --- | --- | --- | --- |
| Absent `nickname` | Do not store nickname | Keep old nickname | Apply full-resource policy: usually drops old nickname |
| `nickname: null` | Do not assign nickname or reject, per contract | Clear nickname | Apply contract-permitted meaning of null |
| `nickname: ""` | Check whether empty string is valid | Set empty string if valid | Set empty string if valid |
| Absent `enabled` | Set default `true` | Keep current status | May reject due to missing required field |
| `enabled: null` | Reject as contract violation | Reject because clearing is disallowed | Reject |
| `enabled: false` | Store `false` | Set `false` | Store `false` |
| Absent `tags` | Set `[]` | Keep old list | Specify default or require field |
| `tags: []` | Store empty list | Clear all tags by replacing with `[]` | Store empty list |

Do not apply this table mechanically to every API: it illustrates a **consistent contract**. Document `PUT` especially carefully, because full replacement can drop old attributes if the caller omits them.

### 2.1. Do Not Confuse Two Common PATCH Standards

If an API declares that it uses **JSON Merge Patch** (RFC 7396), `null` in the patch object is used to **remove a member**, making it inconvenient for expressing setting a field to JSON `null` as a distinct value. If you need to distinguish **setting to null** from **removing a member**, **JSON Patch** (RFC 6902) provides explicit operations:

~~~json
[
  {"op": "replace", "path": "/nickname", "value": null}
]
~~~

Compared with:

~~~json
[
  {"op": "remove", "path": "/nickname"}
]
~~~

In JSON Patch, `remove` requires the target path to exist per the specification; error handling when the path is absent must be defined. When building a custom PATCH endpoint outside these two standards, you can still define `null = clear`, provided it is clearly documented in the API contract.

### 2.2. Business Bugs Caused by Losing Presence Information

An input DTO like the following is **insufficient** if you need to distinguish all three states:

~~~java
record EditProfileRequest(String nickname, Boolean enabled) {}
~~~

When a JSON deserializer turns both `{}` and `{"nickname":null}` into `nickname == null`, the application loses whether the caller provided the field. Writing:

~~~java
if (request.nickname() != null) {
    profile.setNickname(request.nickname());
}
~~~

means **you cannot clear `nickname` using `null`**. Conversely, updating unconditionally with `profile.setNickname(request.nickname())` can accidentally wipe `nickname` when the client only meant to change `enabled`.

There is no reliable way to recover the difference between missing and explicit null once both map to the same Java `null` reference. Presence information must be preserved during parsing.

## 3. Java: Representing Presence Before Mapping to the Domain

### 3.1. Java Primitives Have Defaults Too, but Those Defaults Do Not Express Intent

An instance field of type `boolean` defaults to `false`, `int` defaults to `0`, and reference types default to Java `null`. These are Java object initialization rules, **not** rules for user data.

If `enabled` is a primitive `boolean` in a DTO populated by binding without presence tracking, an absent `enabled` field can turn into `false`. If `false` means **disable feature**, the system has altered the data's meaning solely because of DTO structure.

`Optional<T>` is useful for representing **presence or absence of a query result** in Java, yet `Optional.empty()` also fails to distinguish "field missing in JSON" from "field present with null in JSON." For PATCH handling, you need to carry **presence** explicitly.

### 3.2. Reading `JsonNode` to Preserve All Three States

Example using the Jackson tree model (Java 17):

~~~java
import com.fasterxml.jackson.databind.JsonNode;

enum FieldState {
    ABSENT,
    EXPLICIT_NULL,
    VALUE
}

record FieldInput<T>(FieldState state, T value) {
    static <T> FieldInput<T> absent() {
        return new FieldInput<>(FieldState.ABSENT, null);
    }

    static <T> FieldInput<T> explicitNull() {
        return new FieldInput<>(FieldState.EXPLICIT_NULL, null);
    }

    static <T> FieldInput<T> of(T value) {
        if (value == null) {
            throw new IllegalArgumentException("Use explicitNull()");
        }
        return new FieldInput<>(FieldState.VALUE, value);
    }
}

final class ProfilePatchParser {
    private ProfilePatchParser() {}

    static FieldInput<String> nickname(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }
        JsonNode node = root.get("nickname");
        if (node == null) {
            return FieldInput.absent();
        }
        if (node.isNull()) {
            return FieldInput.explicitNull();
        }
        if (!node.isTextual()) {
            throw new IllegalArgumentException(
                    "nickname must be string or null");
        }
        return FieldInput.of(node.textValue());
    }
}
~~~

With `JsonNode`:

- `root.get("nickname") == null` indicates the **field is absent** from the JSON object.
- `root.get("nickname").isNull()` indicates the field is present with **JSON null**.
- `root.get("nickname").isTextual()` indicates a string is present; `""` is still type-valid as a string.
- `root.path("nickname")` returns a *MissingNode* if the field is absent. Never call `path(...).asText()` unconditionally, because coercion/defaulting can mask the original state.
- `root.has("nickname")` checks whether the field is present, even if its value is null; `hasNonNull(...)` is true only when present **and non-null**.

Before constructing the domain object, enforce additional rules: whether `nickname` may be empty, its length limits, allowed characters, and when clearing is permitted.

### 3.3. `Map.get`, Record DTOs, and Primitives All Have Traps

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> values = new HashMap<>();
values.put("nickname", null);

boolean present = values.containsKey("nickname"); // true
Object value = values.get("nickname");             // null
~~~

If you only call `get()` and check for `null`, you cannot tell whether the key is truly absent or present with `null`. Use `containsKey()` when that distinction matters. For `Map` implementations that forbid `null` values, check the contract of that specific map type.

For create DTOs, you may normalize into complete domain values right after validation. For PATCH, keep the `FieldInput` model until you decide whether to **keep, clear, or set** the value.

## 4. MongoDB: Absent Fields and BSON Null Are Two Distinct Storage States

A MongoDB document allows a field to be **omitted** or present with BSON `null`. This lets the document model represent both states, though it also makes it easy to write misleading queries.

### 4.1. Querying the Three Cases

Suppose the `users` collection contains:

~~~javascript
{ _id: 1, tenantId: "shop-a" }
{ _id: 2, tenantId: "shop-a", nickname: null }
{ _id: 3, tenantId: "shop-a", nickname: "" }
{ _id: 4, tenantId: "shop-a", nickname: "An" }
~~~

The following queries have different meanings:

~~~javascript
// Only documents completely missing the nickname field.
db.users.find({
  tenantId: "shop-a",
  nickname: { $exists: false }
});

// Only documents that have the nickname field set to BSON null.
db.users.find({
  tenantId: "shop-a",
  nickname: { $type: "null" }
});

// Both documents missing nickname and documents with nickname: null.
db.users.find({
  tenantId: "shop-a",
  nickname: null
});

// All documents that have the nickname field: null, "", "An", ...
db.users.find({
  tenantId: "shop-a",
  nickname: { $exists: true }
});
~~~

**Key takeaway:** `{ nickname: null }` in a MongoDB equality query matches both **null** and **missing**. If reports or migrations need to separate the two groups, use `$exists` and `$type` appropriately.

### 4.2. Writing Null vs. Removing a Field

~~~javascript
// Write the field as present with null.
db.users.updateOne(
  { _id: 3, tenantId: "shop-a" },
  { $set: { nickname: null } }
);

// Remove the field completely from the document.
db.users.updateOne(
  { _id: 3, tenantId: "shop-a" },
  { $unset: { nickname: "" } }
);

// Apply defaults only when an upsert inserts a new document.
db.users.updateOne(
  { _id: 5, tenantId: "shop-a" },
  {
    $setOnInsert: {
      enabled: true,
      tags: []
    }
  },
  { upsert: true }
);
~~~

`$setOnInsert` does not backfill missing fields across existing documents; it applies only when an upsert actually performs an insert. When using `$setOnInsert`, identity-defining fields must be chosen and managed consistently to avoid creating unintended documents.

MongoDB also provides `$ifNull` in aggregation expressions, which returns a fallback when the input is null or missing:

~~~javascript
db.users.aggregate([
  {
    $project: {
      enabledForDisplay: {
        $ifNull: ["$enabled", true]
      }
    }
  }
]);
~~~

The result `enabledForDisplay = true` is only a **value in the query output**; it does not mean `enabled` is stored on disk. If you need to separate null from missing for data cleanup, do not apply `$ifNull` before checking presence.

### 4.3. Reading with Java `Document` Without Losing Presence

~~~java
import org.bson.Document;

enum StoredPresence {
    MISSING, EXPLICIT_NULL, NON_NULL
}

final class MongoPresence {
    static StoredPresence of(Document doc, String field) {
        if (!doc.containsKey(field)) {
            return StoredPresence.MISSING;
        }
        return doc.get(field) == null
                ? StoredPresence.EXPLICIT_NULL
                : StoredPresence.NON_NULL;
    }
}
~~~

`Document.get(...)` alone cannot distinguish missing from explicit null. If using POJO codecs or Spring Data mapping directly, inspect how the library handles null and missing fields; a DTO with `String nickname` defaulting to null may erase that distinction before business logic sees the result.

**Unique indexes and optional fields:** a standard unique index on a MongoDB field treats documents missing the field and documents with `null` as having the same indexed value, causing collisions across multiple such records. If uniqueness should apply only when a nickname or email is assigned, consider a **partial unique index** filtered by field type or business criteria after checking existing data and your MongoDB version. Do not use `sparse` or `partial` blindly, because the filter expression determines which invariant is enforced.

## 5. Redis: Missing Keys and Payload Nulls Live at Two Different Layers

Core Redis identifies values by key and has no universal Redis value type carrying JSON `null` semantics across all structures.

~~~redis
GET nra:prod:profile:shop-a:u-7
~~~

When a key does not exist or its TTL has expired, `GET` returns **nil**. When a key exists with an empty string value, `GET` returns an **empty string**, not nil:

~~~redis
SET nra:prod:profile:shop-a:u-7 ""
GET nra:prod:profile:shop-a:u-7
~~~

If storing a JSON string:

~~~json
{"nickname": null, "enabled": false}
~~~

Redis sees only the bytes of the value, while **JSON null** is a concept decoded by the application's codec. If using RedisJSON or an extension module that supports JSON types, check that module's semantics for your specific version. Never assume Redis `GET`/`HGET` natively returns an "explicit null" equivalent to BSON null.

### 5.1. Absent Hash Fields

~~~redis
HSET nra:prod:user:shop-a:u-7 enabled false
HEXISTS nra:prod:user:shop-a:u-7 nickname
HGET nra:prod:user:shop-a:u-7 nickname
~~~

`HEXISTS` reports whether a field exists in the hash. `HGET` returns nil when the field is absent, including when the hash key itself does not exist. Core Redis hashes cannot store a field with a distinct null value type; storing the literal string `"null"` is just a **character string** that can collide with real user data.

Under concurrent updates, calling `HEXISTS` followed by `HGET` is two separate operations, and data can change in between. When stronger consistency is needed, consider reading the whole hash in a single command, using Lua, or using a versioned value convention with atomic operations, depending on requirements.

### 5.2. A Cache Miss Does Not Mean the Source Record Is Missing

A well-designed cache should distinguish at least:

- **MISS:** Redis has no key; query the source of truth if the use case requires it.
- **HIT_VALUE:** key exists with a valid payload, even if that payload contains JSON null fields.
- **HIT_NEGATIVE:** the system intentionally cached a "not found" result using a structured sentinel and bounded TTL.
- **FAILURE:** Redis timeout, connection loss, or invalid payload schema; this is an error, not a valid cache miss.

Example negative-cache sentinel:

~~~json
{
  "schemaVersion": 1,
  "kind": "NOT_FOUND"
}
~~~

A normal payload:

~~~json
{
  "schemaVersion": 1,
  "kind": "VALUE",
  "profile": {
    "nickname": null,
    "enabled": false
  }
}
~~~

When the source creates a new record, a negative cache entry can become **stale** until its TTL expires or it is explicitly invalidated. TTL, cache invalidation, and freshness policies must match business requirements.

Do not use a single `Optional.empty()` to represent MISS, HIT_NEGATIVE, and Redis FAILURE when each requires different handling. Use a dedicated result type such as `CacheLookup<T>` with explicit variants, and surface infrastructure failures through categorized exceptions.

## 6. Cassandra: Writing Null Can Delete Data

Cassandra uses a wide-column model with a **columnar schema** for CQL tables, which is not equivalent to MongoDB's ability to store a present attribute with `null` as an ordinary value.

Suppose:

~~~sql
CREATE TABLE users_by_id (
    tenant_id text,
    user_id uuid,
    nickname text,
    enabled boolean,
    PRIMARY KEY ((tenant_id, user_id))
);
~~~

In a CQL row, a column with no value and a deleted column are both observed as **`null` when read**. If you need to store "nickname was explicitly set to null" separately from "user has never had a nickname," add an explicit business state column; do not rely on CQL null as a standalone present value.

### 6.1. `NULL` vs. `UNSET` in Write Operations

Suppose the application only wants to update `enabled` while keeping `nickname` unchanged. When binding a prepared statement, do not bind `nickname` to CQL null:

~~~sql
UPDATE users_by_id
SET nickname = ?, enabled = ?
WHERE tenant_id = ? AND user_id = ?;
~~~

The two ways of binding `nickname` have different meanings:

| Parameter Value in CQL Prepared Statement | Common Effect |
| --- | --- |
| **UNSET** | Performs no update on that column |
| **NULL** | Deletes the column's value, creating a tombstone |
| `"An"` | Writes the value `"An"` |
| `""` | Writes an empty string if the type and data rules allow |

The **UNSET** concept is supported through the driver during variable binding; it is not a literal string `"UNSET"` sent to the database. In the DataStax/Apache Cassandra Java Driver, use the appropriate **unset** API for the parameter index or name in the prepared statement; never equate Java null with unset.

Example CQL statement to explicitly delete a column value:

~~~sql
DELETE nickname
FROM users_by_id
WHERE tenant_id = 'shop-a'
  AND user_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Or use `UPDATE ... SET nickname = null ...` to delete the column under CQL semantics. Deletions create **tombstones**, which affect reads, compaction, garbage collection, and performance—especially if nulls or deletes are repeatedly written to frequently updated columns.

### 6.2. Implications on Read

~~~java
// row was queried via SELECT nickname, enabled ...
String nickname = row.getString("nickname");
Boolean enabled = row.getBoolean("enabled");
~~~

The snippet above is only illustrative; **`Row.getBoolean(...)` in the Java Driver returns a primitive `boolean` and must not be used to infer presence**. To detect a CQL null column, check `row.isNull("enabled")` before reading the boolean value. For `nickname`, `getString(...)` may return `null` when the column has no value.

~~~java
if (row.isNull("enabled")) {
    throw new IllegalStateException(
            "Required enabled column is missing");
}
boolean enabledValue = row.getBoolean("enabled");
~~~

A column **not included in SELECT** is different from a projected column whose value is null; accessing an unselected column can raise a lookup/index error and must not be silently treated as missing data.

### 6.3. When the Business Needs to Distinguish "Unknown" from "Cleared"

If you must preserve all three states separately in Cassandra, model an extra state column:

~~~sql
CREATE TABLE user_nickname_by_id (
    tenant_id text,
    user_id uuid,
    nickname_state text,
    nickname_value text,
    PRIMARY KEY ((tenant_id, user_id))
);
~~~

For example, domain rules might be:

| nickname_state | nickname_value | Meaning |
| --- | --- | --- |
| `UNSPECIFIED` | null/absent | Information never provided |
| `CLEARED` | null/absent | User explicitly cleared it |
| `SET` | valid string | Nickname assigned |

`nickname_state` must be written consistently alongside `nickname_value` in the same partition according to the application's write semantics and concurrency policy. If `SET` has a null value, the mapper must report invalid data. Never use the string `"NULL"` as a sentinel, because it can collide with a valid nickname.

Similarly, a column whose TTL has expired reads back as having no value; the application cannot infer from an empty read that the user never entered data.

## 7. Neo4j: Setting a Property to Null Actually Removes the Property

In Neo4j's property graph model, a node or relationship may **lack a property**; you cannot store a **property with a Cypher `null` value** as a distinct present state on a node.

Example:

~~~cypher
CREATE (u:User {
  tenantId: 'shop-a',
  uid: 'u-7',
  nickname: 'An'
});
~~~

Setting a property to `null` removes the property:

~~~cypher
MATCH (u:User {tenantId: 'shop-a', uid: 'u-7'})
SET u.nickname = null
RETURN u;
~~~

Equivalent for explicitly removing a property:

~~~cypher
MATCH (u:User {tenantId: 'shop-a', uid: 'u-7'})
REMOVE u.nickname
RETURN u;
~~~

Checking for an absent property:

~~~cypher
MATCH (u:User {tenantId: $tenantId})
WHERE u.nickname IS NULL
RETURN u.uid;
~~~

Because a null property cannot be stored as a separate state, `u.nickname IS NULL` only indicates that the property **has no value**, not that the user **explicitly cleared** it. If you need to distinguish the reason, use an auxiliary property like `nicknameState` or an appropriate history node/event.

### 7.1. Be Careful with `OPTIONAL MATCH` and `coalesce`

~~~cypher
MATCH (u:User {tenantId: $tenantId, uid: $uid})
OPTIONAL MATCH (u)-[:MEMBER_OF]->(team:Team)
RETURN u.uid AS userId,
       team.name AS teamName,
       coalesce(team.name, 'No team assigned') AS teamDisplay;
~~~

`teamName` may be null either because **no matching Team node was found** or because the Team node exists without a `name` property. Those two situations differ in business meaning. You can also return `team IS NOT NULL AS teamPresent` to distinguish a missing relationship from a node missing its name.

`coalesce` produces a **value in the query result**; it does not write `"No team assigned"` into the graph. If the application requires every team to have a name, enforce that with schema/validation and handle invalid data rather than masking every case with a fallback.

In the Neo4j Java Driver, `Record` and `Value` can represent null query results. However, a null in a projection **does not mean** "a null property is stored." Mappers must understand whether a Cypher query returns a literal value, a property, or an `OPTIONAL MATCH` result.

## 8. Default Rules: At Which Layer and When?

**Defaults** require answering three questions:

1. Who generates the default: domain/application, API mapper, database, or query projection?
2. When does the default apply: only when absent, for both absent and null, only on create, or also when reading legacy records?
3. Is the default persisted durably, and if the rule changes in the future, will old records change meaning?

### 8.1. Write-Time Default

When creating a user, if the request omits `enabled`, the business logic may write `enabled = true`. The database record physically stores `true` in that field or column. If the default rule later changes to `false`, previously stored records retain `true`.

~~~text
Request: { "nickname": "An" }
Create policy: if enabled ABSENT -> true
Stored: { nickname: "An", enabled: true }
~~~

Do not overwrite `enabled: false` with `true`: `false` is an explicit choice from the caller.

### 8.2. Read-Time Fallback

For legacy documents missing `enabled`, a reader may return `enabled = true` to the UI under a compatibility rule, while the underlying record still lacks the field. If an API allows editing and saving back, be careful: writing a DTO containing a fallback value can **materialize the default** unintentionally.

~~~text
Stored v1: { nickname: "An" }
Reader v2: enabledForDisplay = true
Stored v1 still has no enabled field.
~~~

MongoDB `$ifNull` and Cypher `coalesce` can mask both missing fields and null values; when the domain needs to distinguish them, do not apply fallbacks before checking state.

### 8.3. Defaults Scoped to Legacy Records by Schema Version

Suppose version 1 documents did not have `notificationEnabled`, whereas version 2 records require it. A safe reader:

~~~text
If schemaVersion = 1 and notificationEnabled is missing:
    interpret per the documented legacy rule.
If schemaVersion = 2 and notificationEnabled is missing:
    report BAD_DATA; do not assume false.
If notificationEnabled = false:
    preserve false across all allowed versions.
~~~

An explicit version-aware fallback is far safer than calling `getOrDefault("notificationEnabled", false)` on every document: the latter can hide corrupted version 2 records.

### 8.4. When Should a Default Be Materialized?

| Approach | Advantages | Risks |
| --- | --- | --- |
| Write default on create | Records are self-contained; queries/filters have clear meaning | Requires migrating old records if semantics change |
| Read-time fallback | Easy compatibility with legacy records | DB queries, caches, and application logic may disagree |
| Computed field/projection | Does not modify source data | Cannot guarantee uniqueness, indexes, or filters on the default value |
| Backfill via migration | Standardizes old records to the new schema | Requires batching, checkpointing, and protection against overwriting concurrent updates |

If a business query searches for **all users with notifications enabled**, legacy records missing the field—even if defaulted to `true` in Java—may **not match** a database query for `enabled = true`. Align query, projection, and migration semantics before trusting results.

## 9. Implementing Java -> MongoDB PATCH Without Losing the Three States

Here is an end-to-end example connecting the `FieldInput<String>` parsed in Section 3 to a MongoDB update. API contract:

- `nickname` absent: no change.
- `nickname: null`: remove field from document.
- `nickname: "An"`: set new value.
- Empty string: must be validated against application rules before writing.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import java.util.UUID;
import org.bson.Document;
import org.bson.conversions.Bson;

final class ProfilePatchAdapter {
    private final MongoCollection<Document> users;

    ProfilePatchAdapter(MongoCollection<Document> users) {
        this.users = users;
    }

    boolean patchNickname(
            String tenantId, UUID userId,
            long expectedVersion, FieldInput<String> patch) {

        if (patch.state() == FieldState.ABSENT) {
            return false; // No-op: do not increment version.
        }

        Bson change = switch (patch.state()) {
            case EXPLICIT_NULL -> Updates.unset("nickname");
            case VALUE -> Updates.set("nickname", patch.value());
            case ABSENT -> throw new IllegalStateException("Handled above");
        };

        Bson filter = Filters.and(
                Filters.eq("_id", userId.toString()),
                Filters.eq("tenantId", tenantId),
                Filters.eq("version", expectedVersion));

        UpdateResult result = users.updateOne(
                filter,
                Updates.combine(change, Updates.inc("version", 1L)));

        return result.getMatchedCount() == 1L;
    }
}
~~~

This example assumes `_id` is stored as a UUID string, `version` is an integer, and validation/authorization happened at the application layer. **Returning `false` when `getMatchedCount() == 0` is not enough to identify the reason**: the record may not exist, the tenant may not match, or the version may have changed. The service must inspect/reconcile per contract to return `404`, `403/404` per information-disclosure policy, or `409` for an optimistic-locking conflict. Never blindly treat every non-match as "not found."

A multi-field PATCH API can collect non-ABSENT updates into a list for `Updates.combine(...)`. If every field is ABSENT, explicitly decide whether to treat it as a no-op or reject an empty request. When multiple updates target **the same document**, MongoDB provides single-document atomicity; that does not turn updates across Redis, Cassandra, or Neo4j into a cross-store transaction.

## 10. Schema Evolution, Legacy Data, and Concurrency

### 10.1. Why Migrations Must Preserve True State

A legacy dataset might contain:

~~~json
{"id":"u1"}
{"id":"u2","nickname":null}
{"id":"u3","nickname":""}
{"id":"u4","nickname":"An"}
~~~

If a migration sets `nickname = "Anonymous"` across missing, null, and empty values, it collapses all three initial states. Afterward, you can no longer tell whether `u2` actively cleared their nickname, `u3` intentionally saved an empty value, or `u1` never entered one.

Before migrating, align on the goal:

- For **display fallback**: adjust only the mapper/projection and leave stored data untouched.
- For **standardizing source data**: specify which states get backfilled and record the version.
- For **removing invalid nulls**: classify nulls caused by legacy bugs, write errors, or valid business semantics.

Recommended process: audit data across missing/null/value, define the policy, run an idempotent backfill, handle concurrent updates, verify counts before and after, and only then tighten validation or constraints.

### 10.2. Concurrent Updates to the Same Field

Suppose two requests read the same profile version:

~~~text
Version 12: nickname = "An"
Request A: nickname = null   (clear)
Request B: nickname = "Bình" (change)
~~~

Without concurrency control, whichever write arrives last wins. If the business cannot tolerate lost updates, use `version`/compare-and-set or store-appropriate transaction/conditional primitives:

- **MongoDB:** filter by `_id`, `tenantId`, and `version`, then `$inc` version in the same document update.
- **Redis:** check and write version via transaction/Lua or a suitable command design; separate `GET` then `SET` has a race condition.
- **Cassandra:** LWT/CAS with conditions properly modeled around keys and acceptable cost.
- **Neo4j:** transaction with version properties and matching write conditions.

Null and missing states also matter in **synchronization events**. If an event emits only `nickname: null` and the consumer cannot tell whether that means "clear" or "not included in change," projections can drift. Event schemas should use explicit operations, a `fieldMask`, or `ABSENT/SET/CLEAR` states per contract.

### 10.3. Caches and Replicas Can Interpret Defaults Differently

For example, MongoDB omits `enabled`; a Java reader falls back to `true`, while Redis stores JSON serialized with null-omitting settings. If a codec turns a fallback into a stored value, the cache may return `enabled = true` while a direct MongoDB query for `enabled: true` excludes the document.

When designing read models, define where defaults apply and who owns synchronization. Never use a cache as the authoritative source for schema or authorization rules; read cached data under an explicit contract with an invalidation strategy during migrations.

## 11. Testing Semantically Meaningful States

A test suite should cover **at least the three core states** plus values commonly confused with absence:

| Scenario | Expectation |
| --- | --- |
| PATCH `{}` | Field unchanged; no field-modification event emitted if no-op |
| PATCH `{"nickname":null}` | Field removed / cleared state recorded per contract |
| PATCH `{"nickname":""}` | Empty value stored or transparently rejected by validation |
| PATCH `{"enabled":false}` | Stores false; does not replace with default true |
| PATCH `{"retryCount":0}` | Stores 0; not treated as missing |
| Create missing `enabled` | Writes business-defined default |
| Create `enabled:null` | Rejected if required field is non-nullable |
| MongoDB `{field:null}` | Recognizes query matches both null and missing |
| Redis GET expired key | Cache miss; does not conclude source record is missing |
| Redis value JSON field null | Distinguishes null inside payload from missing key |
| Cassandra bind UNSET vs. NULL | UNSET leaves column unchanged; NULL deletes column |
| Neo4j SET property = null | Property is removed |
| Schema v1 record missing field | Applies v1 compatibility rule |
| Schema v2 record missing required field | Reports data error; does not mask with default |
| Two PATCHes with same version | One update succeeds; the other is detected as a conflict |

Mapper unit tests can run with sample payloads. However, the semantics of `$exists`, `$type`, Redis TTL, Cassandra tombstones/LWT, and Cypher property removal must be verified against the real database and driver; mocks do not fully prove those guarantees.

**Operational observability:** track rates of records missing required fields, mapping errors by schema version, conditional update failures, and migration lag. Do not log full payloads containing personal data just to diagnose missing/null fields; log field names, presence state, schema version, and correlation IDs in line with security policies.

## 12. Design Exercise

A Java application manages devices across multiple factories, with records containing `tenantId`, `deviceId`, `displayName`, `isEnabled`, `thresholdC`, and `tags`.

Business contract:

- `displayName` is optional; omitted on update means keep unchanged, null means clear.
- `isEnabled` is required; omitted on create defaults to `true`, but PATCH null is rejected.
- `thresholdC` is a decimal number where `0` is a valid value; an unconfigured threshold means missing information, not `0`.
- `tags` is a list: `[]` clears all tags, whereas omitting the field leaves tags unchanged.
- MongoDB holds the source data, Redis caches device status, Cassandra stores measurements, and Neo4j stores relationships between devices and zones.

**Solve the following questions:**

1. For the three PATCH payloads `{}`, `{"displayName":null}`, and `{"displayName":""}`, which three states must the Java mapper produce?
2. On create with `{"isEnabled":false,"thresholdC":0}`, why must the application neither apply the `true` default nor treat the threshold as unconfigured?
3. For MongoDB, should you use `$set` or `$unset` to clear `displayName`? Which queries separate missing from null?
4. If Redis does not have the cache key, can the application conclude the device does not exist? When a JSON payload has `displayName:null`, how does that differ from a cache miss?
5. When updating Cassandra, what is the difference between `UNSET` and `NULL` for a column that already holds a value?
6. After running `SET d.displayName = null` in Neo4j, does the property still exist? If you need to record that the user cleared the name, where must it be represented?
7. If multiple PATCH requests target the same device concurrently, what mechanism prevents overwriting newer values with data from an older version?

**Solution hints:**

- Keep `FieldInput` with the three states `ABSENT`, `EXPLICIT_NULL`, and `VALUE`; do not bind PATCH requests directly into a POJO with plain nullable fields.
- `false`, `0`, `""`, and `[]` are present values; validate each according to its field semantics.
- MongoDB uses `$unset` to remove a field and `$set: {field:null}` to store BSON null; use `$exists:false` and `$type:"null"` to distinguish them.
- An absent Redis key is a cache miss; JSON null is part of a payload when a value exists. Use an explicit sentinel/versioned structure if negative caching is needed.
- Cassandra `UNSET` skips updating the column; CQL `NULL` deletes the value and can create a tombstone.
- Neo4j `SET property = null` removes the property; if a "cleared" state must be persisted, use a state property or audit event.
- Use version/conditional updates for optimistic locking; when syncing across stores, emit events with explicit SET/CLEAR semantics and idempotent consumers.

## Conclusion

An **absent field** means there is no data at that position; an **explicit null** is a signal present in JSON/BSON that other stores may represent via deletion or absence; a **default value** is an application or schema policy that may be computed on read or physically written. In a Java application accessing MongoDB, Redis, Cassandra, and Neo4j, you must preserve these three meanings from API to adapter and know each driver's exact semantics. Getting this right ensures PATCH operations, migrations, caching, queries, error handling, and multi-store synchronization never alter business data by accident.
