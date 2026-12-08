# Field–Value Model and Entity Representation

In Redis, a **Hash** is a data type that stores a collection of **field–value** pairs under **a single Redis key**. This organization is well suited for representing the attributes of an entity such as a user, product, shopping cart, configuration, or session state. Instead of creating multiple independent keys for each attribute, an application groups related attributes into a single Hash and reads or updates them using commands such as `HSET`, `HGET`, `HMGET`, `HGETALL`, and others.

This lesson belongs to the **Hash** chapter of the Redis module on key–value data systems. Its goal is to understand the data model accurately, decide when an entity should be represented as a Hash, learn how to operate on it from the Redis CLI and Java, and identify limitations regarding data types, relationships, TTL, concurrent updates, and memory.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between a **Redis key**, a **Hash field**, and a **field value**.
- Represent an identifiable entity with a Redis Hash using clear naming conventions.
- Use fundamental Hash commands to create, read, update, delete, and count attributes.
- Explain the byte-string value storage mechanism and encoding rules for numbers, booleans, timestamps, and nested attributes.
- Choose between a Hash, a JSON-encoded String, multiple separate keys, and a hybrid model based on access patterns.
- Understand whole-key TTL, storing large Hashes, concurrency issues, and scenarios where Redis does not replace a relational database.

## 2. Structure of a Redis Hash

A Redis key has **one data type**. If the key `app:user:1001` has type `hash`, it can contain multiple fields inside it such as `name`, `email`, `status`, and `loginCount`.

```mermaid
flowchart TB
    K["Redis key: app:user:1001"]
    K --> T["Data type: Hash"]
    T --> N["name → Nguyễn An"]
    T --> E["email → an@example.test"]
    T --> S["status → active"]
    T --> C["loginCount → 12"]
    T --> V["schemaVersion → 1"]
```

In the diagram:

| Component | Example | Role |
| --- | --- | --- |
| **Redis key** | `app:user:1001` | Identifies a record stored in the Redis keyspace |
| **Redis type** | `hash` | Determines which commands can be applied to the key |
| **Hash field** | `email` | Name of an attribute inside the Hash |
| **Hash value** | `an@example.test` | Attribute value at the corresponding field |

A Hash contains **multiple unique fields by field name**. Writing to the same field again replaces the old value of that field; it does not create another duplicate-named entry. Other fields remain intact when one field is updated.

A Redis Hash is a **flat, single-level** structure. A Hash value does not automatically become a nested Hash. For example, a field `address` can hold a JSON string, but Redis does not allow `HGET user:1001 address.city` to automatically parse and access an inner JSON field; that is simply a literal field name if you actually name it that way.

### 2.1. Hash Fields Differ from Redis Keys

Compare two ways of storing the same user:

**Approach A — each attribute is a separate Redis key:**

```text
app:user:1001:name         → "Nguyễn An"   (String)
app:user:1001:email        → "an@example.test"
app:user:1001:status       → "active"
app:user:1001:loginCount   → "12"
```

**Approach B — one Redis key containing multiple fields:**

```text
app:user:1001  (Hash)
  ├── name          → "Nguyễn An"
  ├── email         → "an@example.test"
  ├── status        → "active"
  └── loginCount    → "12"
```

In Approach B, `app:user:1001` is the key in Redis; `email` is not an independent Redis key. The command `GET app:user:1001` will return a `WRONGTYPE` error because `GET` is for Strings. To retrieve the email, you must call `HGET app:user:1001 email`.

Approach B is usually sensible when multiple fields describe the same entity and the application needs to operate on individual fields. However, design choices also depend on scale, query patterns, TTL, and consistency.

## 3. Hands-On: Creating a User Entity

This example uses the Redis CLI in a test environment where the key `demo:user:1001` does not yet contain important data. Commands can be sent via `redis-cli` or an equivalent Redis client.

### 3.1. Creating a Hash with HSET

```redis
HSET demo:user:1001 name "Nguyễn An" email "an@example.test" status "active" loginCount "0" schemaVersion "1"
```

The `HSET` command lets you write one or more `field value` pairs at the same time:

```text
HSET key field value [field value ...]
```

If the key does not exist yet, Redis automatically creates the Hash. If a field already exists, Redis overwrites the value of that field. **The return value of HSET is the number of newly added fields**, not the total number of fields processed and not a boolean success code.

In the first example, if all five fields are new, `HSET` returns `5`. If you run the exact same command again when all five fields already exist, `HSET` returns `0`, which is still a valid write.

### 3.2. Checking the Type and Field Count

```redis
TYPE demo:user:1001
HLEN demo:user:1001
```

Expected output:

```text
TYPE demo:user:1001
hash

HLEN demo:user:1001
(integer) 5
```

`HLEN` counts the number of fields currently in the Hash; it **does not count the number of users** and does not reflect total memory usage in bytes. To inspect actual memory usage, you can check `MEMORY USAGE demo:user:1001` in an appropriate environment.

### 3.3. Reading One Field, a Group of Fields, or the Entire Entity

```redis
HGET demo:user:1001 name
HMGET demo:user:1001 name status loginCount
HGETALL demo:user:1001
```

Meaning:

- `HGET` retrieves a single field value.
- `HMGET` retrieves multiple fields in the order requested; missing fields are represented as `nil` in their corresponding positions.
- `HGETALL` retrieves all field–value pairs in the Hash; many Java clients map this to `Map<String, String>`.

Example `HMGET` output:

```text
1) "Nguyễn An"
2) "active"
3) "0"
```

**Do not rely on field ordering in the `HGETALL` response.** A Hash is not a list with business ordering; if you need sorting by a field or by timestamp, the application must implement its own logic or choose an appropriate data structure/index.

### 3.4. Modifying One Field Without Rewriting the Entire Entity

```redis
HSET demo:user:1001 status "suspended"
HGET demo:user:1001 name
HGET demo:user:1001 status
```

Then `status` is `suspended`, while `name` remains `Nguyễn An`. This is an advantage of Hash over a String holding an entire JSON document: updating an independent field generally does not require reading, parsing, and rewriting the whole object.

### 3.5. Adding, Checking, and Deleting Fields

```redis
HSET demo:user:1001 department "engineering"
HEXISTS demo:user:1001 department
HDEL demo:user:1001 department
HEXISTS demo:user:1001 department
HLEN demo:user:1001
```

`HEXISTS` returns `1` if the field exists, `0` if not. `HDEL` returns the number of fields removed. When the **last field** is deleted, Redis does not keep an empty Hash permanently: the Hash key itself disappears.

### 3.6. Distinguishing Three Missing-Data Scenarios

| State | `TYPE key` | `HGET key field` | Meaning |
| --- | --- | --- | --- |
| Key does not exist | `none` | `nil` | No entity exists at that key |
| Hash exists but field is absent | `hash` | `nil` | Entity exists, requested attribute is missing |
| Hash has field with empty string | `hash` | String `""` | Attribute exists with an empty value |

`HGET` returns `nil` in the first two cases, so a `nil` result alone is **not enough to distinguish** between a missing entity and an entity with a missing field. If business logic needs to separate those two states, you must additionally check key existence or store required fields according to schema rules.

## 4. Key Naming Conventions for Entity Modeling

A common pattern:

```text
<application>:<entity-type>:<entity-id>
```

Examples:

```text
shop:user:1001
shop:product:sku-42
shop:order:ord-2026-0099
support:ticket:78421
```

This is an application convention, **not a mandatory Redis syntax**. Colons only help humans and tools identify scope. Key design should follow these principles:

1. **Stable identifiers:** the same entity has the same Redis key within its defined scope.
2. **Namespacing:** avoid collisions across applications, entity types, and environments.
3. **Do not rely on name or email as an ID** if those values can change or contain sensitive data.
4. **Define a multi-tenant strategy:** e.g., `shop:tenant:42:user:1001`, avoiding ID collisions between tenants.
5. **Consider Redis Cluster:** if atomic operations across multiple keys in the same group are needed, appropriate hash tags `{...}` can be used so keys land in the same slot; adding tags arbitrarily can skew load distribution.

If the application needs to find all users with `status=active`, Redis Hash **does not automatically build an inverted index** on field values. A separate key, a Set/Sorted Set, Redis Search (when appropriately deployed), or an indexed source database may be required. Avoid treating a full scan of Hash keys as the default production query strategy.

## 5. Field Data Types and Application Schema

Redis Hash stores **fields and values as byte strings**; at the application level, they are commonly exposed as strings. Redis does not natively manage a `boolean`, `LocalDateTime`, enum, or Java object type per field.

| Business attribute | Recommended stored value | Application-side handling |
| --- | --- | --- |
| Name | `"Nguyễn An"` | UTF-8 string per client convention |
| Status | `"active"` / `"suspended"` | Enum validated by the application |
| Login count | `"12"` | Parse as integer; can use `HINCRBY` |
| Exact monetary amount | `"129900"` (smallest currency unit) | Use integer; avoid floating-point errors for money |
| Updated timestamp | `"2026-11-29T08:30:00Z"` | ISO 8601 UTC, parsed into `Instant` |
| Verification flag | `"true"` / `"false"` | Explicit convention, parsed/validated |
| Multi-value tags | JSON string or a separate Set | Choose based on access pattern and lifecycle |

Just because Redis accepts `status = "banana"` or `loginCount = "abc"` does not mean it is valid data. **The application is responsible for the schema**: required fields, types, constraints, defaults, schema versions, and handling missing fields.

### 5.1. A Flat Entity, Not a Deeply Nested Object

Example business entity:

```json
{
  "id": "1001",
  "name": "Nguyễn An",
  "address": {
    "city": "Hà Nội",
    "postalCode": "100000"
  },
  "roles": ["viewer", "editor"]
}
```

There are three common ways to represent this:

**Flatten fields:**

```redis
HSET shop:user:1001 id "1001" name "Nguyễn An" address.city "Hà Nội" address.postalCode "100000"
```

The field `address.city` is **one literal field name**, not a path syntax capable of traversing objects.

**Pack a composite value into one field:**

```redis
HSET shop:user:1001 roles "[\"viewer\",\"editor\"]"
```

Redis does not natively read individual elements inside that JSON string; to change one element, you usually must read/decode/update/rewrite the entire field, or use dedicated JSON data capabilities if your Redis environment supports them.

**Split other structures into related keys:**

```redis
SADD shop:user:1001:roles "viewer" "editor"
```

In this case, the application must keep the relationship between `shop:user:1001` and `shop:user:1001:roles` consistent and manage deletion and TTL across **two different keys**. Hash tags can be leveraged when multiple keys need to be grouped on Redis Cluster.

There is no single right approach for every case. Choose based on read, write, query, and consistency needs rather than cramming all data into one Hash.

### 5.2. Schema Versions and Data Upgrades

When adding a new field to an older Hash, already-stored entities do not automatically gain that field. For example, a new version has `preferredLanguage` while older entities do not.

```redis
HSET shop:user:1001 schemaVersion "2" preferredLanguage "vi"
```

The application can:

- Tolerate absent fields and apply well-defined default values.
- Record a schema version, transform data on read, or run controlled migrations.
- Distinguish between "field does not exist yet" and "field intentionally left empty."
- Avoid losing new fields when an older application version updates an entity.

When multiple application versions run concurrently, write conflicts and schema compatibility should be considered before using `HSET` to write back many fields from previously read data.

## 6. Accessing and Updating Fields on Demand

Hashes are useful because applications can fetch **a subset of attributes** without transferring the entire entity.

| Need | Appropriate command | Characteristics |
| --- | --- | --- |
| Read one attribute | `HGET` | Single field, typically `O(1)` |
| Read a few known attributes | `HMGET` | Response includes only the selected fields |
| Read an entire small entity | `HGETALL` | Returns all field/value pairs; `O(N)` by field count |
| Add or update several fields | `HSET` | `O(1)` average per field |
| Check whether a field is present | `HEXISTS` | No need to read the value |
| Count fields | `HLEN` | Returns number of attributes |
| Delete fields | `HDEL` | Does not delete other fields |
| Iterate a large Hash in batches | `HSCAN` | Cursor-based, must handle possible data changes |

`HKEYS` lists field names and `HVALS` lists field values; both can return huge amounts of data when a Hash is large. `HGETALL` should likewise not be called unconditionally on hot paths if an entity has hundreds of thousands of fields.

### 6.1. A Hash Is an Attribute Group, Not a Query Engine

Suppose there are one million `shop:user:<id>` keys and you need to find all accounts with `status=active`. Redis does not know that fields named `status` across many Hashes form a table with an index. Using `SCAN` to list keys and then `HGET` per key can incur heavy load and high latency.

You need to decide on the data source and indexing strategy:

- A source database (relational, document, etc.) can handle filtering, pagination, and constraints.
- A Redis Set can store lists of IDs by status, provided the application keeps the index properly synchronized.
- Redis Search (when deployed) can index and query Hash fields as configured.

Each approach has its own maintenance cost and consistency trade-offs. Do not update a Hash and an index in two separate steps and assume they will always stay in sync.

### 6.2. Large Hashes and HSCAN

Example of iterating fields with prefix `metric:` in a Hash:

```redis
HSCAN shop:user:1001 0 MATCH metric:* COUNT 100
```

Redis returns the **next cursor** and a batch of field/value pairs. Repeat with the new cursor until the cursor returns to `0`. `COUNT` is a hint, not a strict guarantee on the number of returned items. Depending on internal encoding, a single `HSCAN` call may still return many fields.

If the Hash is modified during iteration, you may see duplicate fields or results that do not represent an immutable snapshot. The application must handle duplicates/drift according to business requirements. `HSCAN` does not replace snapshots or transactions when a consistent multi-step read is required.

## 7. Numeric Updates in a Hash: Entity Counters

A common use case is keeping a counter such as `loginCount` alongside user details.

```redis
HSET demo:user:1001 loginCount "12"
HINCRBY demo:user:1001 loginCount 1
HGET demo:user:1001 loginCount
```

Result after one increment:

```text
HINCRBY demo:user:1001 loginCount 1
(integer) 13
```

`HINCRBY` increments an integer value **atomically at the command level** on Redis; multiple clients incrementing the same field do not have to read the old number and write it back themselves. If the field does not exist yet, its initial value is treated as `0` when incrementing. If the field holds a string that cannot be interpreted as an integer or the operation overflows the supported signed integer range, Redis returns an error.

`HINCRBYFLOAT` supports incrementing by floating-point numbers, but it is not a good choice for monetary calculations requiring exact decimal precision. For currency, prefer integers in the smallest currency unit or an appropriate data design.

**Distinguish between "atomic at the Redis command level" and "once per business action."** If the application sends `HINCRBY` and loses the response, an automatic retry can increment a second time. For approximate statistics counters, minor drift may be acceptable; for payment counts or balances, request IDs/idempotency and a reliable source of truth are required.

## 8. TTL of a Hash Entity

Standard Redis TTL applies at the **Redis key level**. If the key `shop:user:1001` expires, all fields in that Hash expire together. The commands:

```redis
EXPIRE demo:user:1001 1800
TTL demo:user:1001
```

set a time-to-live for the **entire Hash** of 1,800 seconds.

In basic usage:

- `HSET` updating/adding fields in an existing Hash **does not clear the key's TTL**.
- `HDEL` deletes some fields and usually preserves the key's TTL as long as fields remain.
- `DEL` deletes the entire key and all fields.
- `PERSIST` removes the expiration of the entire key, causing `TTL` to return `-1`.
- Overwriting with another type such as `SET demo:user:1001 "text"` replaces the Hash with a String, loses all fields, and usually removes the old TTL unless an appropriate expiration-preserving option is used.

Example:

```redis
HSET demo:user:1001 status "active"
EXPIRE demo:user:1001 600
HSET demo:user:1001 status "suspended"
TTL demo:user:1001
```

If the commands run consecutively and the key still exists, `TTL` is approximately less than or equal to 600 seconds, **not** `-1` merely because `HSET` updated a field.

### 8.1. Do Fields Have Their Own TTL?

Do not assume that setting a TTL for a field can be done with `EXPIRE hash:key field seconds`: `EXPIRE` takes a **Redis key**, not a field name.

Redis **7.4 and later** added per-field expiration commands for Hashes (such as `HEXPIRE`, `HPEXPIRE`, `HTTL`, `HPTTL`), with version-specific syntax and behavior. If using these features, verify whether your server and client library support them. The `TTL`/`PTTL` commands still query **the expiration of the whole key**. This lesson focuses on the common Hash model and key-level TTL.

### 8.2. Lifecycle of Related Components

If roles are represented in a separate Set key `shop:user:1001:roles` and primary attributes in the Hash `shop:user:1001`, the two keys **do not automatically share a TTL**. You must design synchronized deletion, matching expirations, or cleanup mechanisms for related data. Using Hashes does not automatically provide foreign-key integrity.

## 9. Atomicity, Overwrites, and Concurrent Actors

Redis executes each command such as `HSET` or `HINCRBY` atomically with respect to other commands. A single `HSET key field1 value1 field2 value2` updates those fields in **one command**, preventing another client from seeing an intermediate state of that `HSET` call.

However, a "read, decide, then write" sequence does not automatically become atomic:

```text
Application A: HGET user:1001 status  -> "active"
Application B: HSET user:1001 status "suspended"
Application A: HSET user:1001 status "active"

Final result: "active" even though B suspended the account.
```

This is an example of a **lost update / stale state overwrite**. The Hash data type does not automatically enforce business state-transition conditions.

Approaches depending on the case:

1. **Use built-in atomic update commands** such as `HINCRBY` instead of `HGET` + `HSET` for incrementing numbers.
2. **Combine multiple fields in a single HSET** when changes must always become visible together.
3. **Use `WATCH` / `MULTI` / `EXEC`** for version-based or conditional updates; re-read and retry in a controlled manner on conflict.
4. **Use a Lua script or Redis Function** to check current state and update in one server-side operation; in Redis Cluster, involved keys must obey the same-hash-slot constraint.
5. **Define the primary data source** and transactional boundaries in the right place when data involves balances, orders, or critical access permissions.

A Hash has no **system-wide unique constraint** on an `email` field across users, no foreign keys, and no automatic record versioning. If business rules require those constraints, storing a standalone Hash alone is not sufficient.

### 9.1. Creating a Hash and Setting TTL in the Same Execution Scope

If an entity must have an expiration, sending two separate commands:

```redis
HSET session:1001 userId "1001" status "active"
EXPIRE session:1001 1800
```

leaves a gap between the two calls. If the client disconnects after `HSET` but before `EXPIRE`, the key can exist without an expiration.

You can use a transaction on the same connection:

```redis
MULTI
HSET session:1001 userId "1001" status "active"
EXPIRE session:1001 1800
EXEC
```

Redis runs the queued commands of `EXEC` consecutively without commands from other clients interleaving. Still, Redis transactions **do not roll back all operations if one command fails at execution time**; verify results and type/data edge cases before deploying. If the `EXEC` response is lost, whether it was applied can also be indeterminate on the client side.

## 10. When to Use a Hash vs. Another Approach?

| Storage approach | Suitable when | Limitations to consider |
| --- | --- | --- |
| **One Hash per entity** | Many flat attributes, frequent read/update of a few fields | No automatic field queries/indexes; whole-key TTL; nested data is unnatural |
| **String containing JSON** | Usually reading/writing the whole document; need to preserve nested structure per app convention | Editing one field usually requires rewriting the document or using dedicated JSON features |
| **Multiple String keys per field** | Fields have independent TTLs, permissions, or lifecycles | More keys and round trips; harder to keep entity state consistent |
| **Set / Sorted Set** | Unique members, relationship sets, leaderboards, score-based queries | Does not directly represent arbitrary name–value attribute sets |
| **Primary relational/document database** | Constraints, rich queries, durable business transactions | Different access cost and operational model; Redis can complement it as a cache |

Reasonable design examples:

- **User profile cache:** `cache:user:1001` as a Hash with a whole-key TTL of a few minutes; the primary database stores durable records.
- **Product specifications:** `product:sku-42` containing name, availability, price in the smallest currency unit; requires a sync/invalidation mechanism with the source of truth.
- **Temporary worker state:** `job:78421` with `status`, `attempt`, `updatedAt`, `workerId`; with an appropriate TTL or cleanup mechanism.
- **Feature configuration:** `feature:checkout` holding multiple flags/values; schema and update workflow must be controlled.

An example that is unsuitable with Hash alone: an application needs to "fetch the 20 most recent orders per user ordered by time." Hashes store details of **each order**, while time ordering and pagination may require a dedicated Sorted Set/index or a database with suitable querying.

## 11. Memory and Performance of Hashes

Redis has internal encodings optimized for small Hashes; in modern versions, Hashes with few fields and short values are typically stored in a packed format such as **listpack**, depending on configuration thresholds and version. When a Hash grows larger or values become longer, Redis may switch to another internal organization. This is an implementation detail for performance optimization, not a business contract that the application should depend on.

Practical points:

- A compact Hash of many small fields can save overhead compared to many independent Redis keys.
- A huge Hash produces large responses for `HGETALL`, `HKEYS`, or `HVALS`; network transfer cost, client-side memory, and latency increase.
- `HGET`/`HSET` generally have near `O(1)` average cost per field, though actual performance depends on data size, encoding, load, and memory layout.
- Avoid putting millions of unrelated fields into one key, as this easily creates a hotspot and complicates load distribution and lifecycle management.
- A Redis Hash is **one key** in Redis Cluster, mapped to a single slot/node; individual fields of the same Hash cannot be automatically spread across multiple shards.
- Keep field names short and meaningful; avoid unnecessarily repeating large values, but do not sacrifice readability just to save a few bytes.

You can use diagnostic commands for inspection:

```redis
TYPE demo:user:1001
HLEN demo:user:1001
MEMORY USAGE demo:user:1001
OBJECT ENCODING demo:user:1001
```

`MEMORY USAGE` and `OBJECT ENCODING` values can vary across versions, configurations, and data. Do not write business logic based on internal encoding names; they are suited for profiling and tuning.

## 12. Integrating Hashes into a Java Application

The following example uses **Lettuce** with Redis running at `localhost:6379` in a test environment. Connection details, authentication, and TLS in real environments must be managed through dedicated security configuration.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;

public final class RedisHashExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:user:1001";

            Map<String, String> fields = Map.of(
                "name", "Nguyễn An",
                "email", "an@example.test",
                "status", "active",
                "loginCount", "0",
                "schemaVersion", "1"
            );

            Long newlyAdded = redis.hset(key, fields);
            String name = redis.hget(key, "name");
            Long nextCount = redis.hincrby(key, "loginCount", 1);
            Map<String, String> snapshot = redis.hgetall(key);

            System.out.println("New fields: " + newlyAdded);
            System.out.println("Name: " + name);
            System.out.println("Login count: " + nextCount);
            System.out.println("Fields: " + snapshot);
        } finally {
            client.shutdown();
        }
    }
}
```

Key notes:

1. `RedisCommands<String, String>` illustrates a string codec pair. For binary data or custom-serialized types, configure an appropriate codec.
2. `redis.hset(key, fields)` returns the number of **newly added** fields, so it can be `0` on subsequent runs.
3. `redis.hgetall(key)` returns the entire Hash, suitable for small entities; if only a few fields are needed, use `hget` or `hmget` to reduce data transfer.
4. `redis.hincrby` updates an integer on the Redis side, suitable for simple counters but does not automatically resolve duplicate sends on retry.
5. `snapshot` is only data read at the time of the command; it does not stay synchronized when Redis changes.

In real projects, reuse clients/connections according to application lifecycle and library guidelines, manage timeouts/reconnects, handle errors, protect credentials, and close resources properly. Do not open a new TCP connection for every single field read.

### 12.1. Mapping a Hash to a Domain Object

A Java class may have strongly typed fields such as `long loginCount`, `Instant updatedAt`, and an enum `UserStatus`. Converting from `Map<String, String>` to an object requires:

- Validating required fields such as `name`, `status`, or `schemaVersion`.
- Handling missing fields, empty values, invalid numbers, and unknown enum values.
- Using consistent time formats and timezones, such as ISO 8601 UTC.
- Maintaining compatibility when updating schemas or reading legacy data.
- Never using unvalidated Redis data to bypass authorization rules.

Although a Redis Hash is very convenient as an entity **representation**, it does not automatically provide validation, mapping, or durable transactions for a Java model.

## 13. Common Design Mistakes

### Mistake 1: Confusing a Hash with Independent Keys

```redis
HSET user:1001 name "An"
GET user:1001
```

`GET` returns `WRONGTYPE` because the key has type `hash`. The right command is `HGET user:1001 name`.

### Mistake 2: Interpreting HSET = 0 as Failure

`HSET` returns the number of **new** fields; if you only update existing fields, returning `0` can still mean success. To verify the final value, read the needed field or monitor command results/error handling.

### Mistake 3: Calling HGETALL for Every Request

The application only needs `status` yet calls `HGETALL` on a Hash with thousands of fields. Use `HGET` or `HMGET` to reduce bandwidth and latency.

### Mistake 4: Using Hashes as a "Table Database" to Search by Field

Creating millions of user Hashes and scanning all of them to filter `status=active`. Hashes are suited for lookup by key; querying by attributes requires an index or another data structure.

### Mistake 5: Writing Inconsistently Formatted Values

One client writes `loginCount = "12"`, another writes `loginCount = "12 lần"`, causing `HINCRBY` to fail. You must enforce a consistent schema and serialization/parsing rules.

### Mistake 6: Read–Modify–Write Overwriting Concurrent Updates

Two services both read the status and write back fields; the later service can overwrite a newer change. Use conditional update checks, versioning, or atomic server-side commands.

### Mistake 7: Forgetting TTL or Assuming Fields Automatically Have TTL

`HSET` does not automatically set an expiration. If the entity is temporary, specify a whole-key TTL and verify update behavior. If per-field expiration is genuinely needed, check your Redis version and corresponding Hash-field expiration commands.

### Mistake 8: Using Hashes as the Source of Truth for Strong Transactional Needs

Redis is highly effective for caching, counters, and fast state, but if business rules demand uniqueness constraints, transaction auditing, and durability across all failures, design an appropriate primary data source, Redis synchronization, and recovery process.

## 14. Practice Exercises and Review Questions

### Exercise 1 — Create and Update a Product

Design a Hash key `shop:product:sku-42` with fields `name`, `priceMinor`, `currency`, `stock`. Create the product with a single `HSET` command, atomically increment `stock` by 5, and then read `priceMinor` and `stock`.

**Reference answer:**

```redis
HSET shop:product:sku-42 name "Bàn phím" priceMinor "129900" currency "VND" stock "10"
HINCRBY shop:product:sku-42 stock 5
HMGET shop:product:sku-42 priceMinor stock
```

The final values are `priceMinor = "129900"`, `stock = "15"` if no other client modified the key. This only illustrates incrementing stock; real sales workflows require preventing negative stock and ensuring order-level idempotency.

### Exercise 2 — Distinguish Key and Field

After `HSET x a 1 b 2`, what does `HLEN x` return? What does `HGET x z` return? What does `TYPE x` return?

**Answer:** `HLEN x` returns `2`, `HGET x z` returns `nil`, `TYPE x` returns `hash`.

### Exercise 3 — HSET Return Value

Hash `h` already has field `a`. What does `HSET h a 2 b 3` return, assuming `b` does not exist yet?

**Answer:** `1` because only one new field (`b`) was added; field `a` was updated and is not counted as a new field.

### Exercise 4 — Choosing a Data Model

An application stores user profiles with 8 small fields, typically queried by ID and occasionally updating status. Should it use a Hash? If it needs to find a list of users by status, what must be added?

**Hint:** A Hash per user ID is a good choice for ID-based access and field updates. Querying by status requires an index/query engine or another data source; a Hash by itself has no inverted index on fields.

### Exercise 5 — TTL and Deleting Fields

Given `HSET h a 1 b 2` followed by `EXPIRE h 600`. After `HDEL h a`, what happens to the TTL of `h`? After `HDEL h b`, what does `EXISTS h` return?

**Answer:** After deleting `a`, key `h` still has field `b` and the whole-key TTL continues running. After deleting the last field `b`, the Hash key no longer exists, so `EXISTS h` returns `0`.

### Exercise 6 — Write Contention

Two processes both read `status=active`, then one sets `suspended` and the other sets `active` back. Why does a standalone `HSET` fail to enforce the state-transition rule?

**Hint:** Each `HSET` is atomic, but the condition "write only if status is still the value we read" is not part of the same command. Use `WATCH`/transaction, a Lua script/Function, or a conditional update mechanism at the primary data source.

## 15. Pre-Production Checklist for Using Hashes

- [ ] Chosen a stable Redis key per entity with a namespace to avoid collisions.
- [ ] Defined required fields, application data types, encoding formats, and default rules.
- [ ] Distinguished missing fields (`nil`) from fields with empty strings.
- [ ] Used `HGET`/`HMGET` when accessing a few fields; avoided unnecessary `HGETALL` on large Hashes.
- [ ] Understood that `HSET` returns the number of newly added fields and `HINCRBY` does not automatically guarantee "once per request."
- [ ] Managed key-level TTL for temporary entities, including update behavior and last-field deletion behavior.
- [ ] Accounted for attribute-based query needs, indexes, and relationships with other keys.
- [ ] Considered concurrent read/modify scenarios and overwrite-protection mechanisms.
- [ ] Not relying on field ordering, internal encoding, or `HSCAN` output as a stable snapshot.
- [ ] Positioned Redis properly as cache, fast state, or data store with business-appropriate durability and security requirements.

**Conclusion:** A Redis Hash represents an entity using **one Redis key containing multiple field–value pairs**. This model is convenient when flat attributes are frequently accessed by ID and updated independently. To make the design reliable, you need application-level schemas, TTL rules, concurrency control, and alternative structures/indexes when the problem demands attribute-based queries or complex relationships.
