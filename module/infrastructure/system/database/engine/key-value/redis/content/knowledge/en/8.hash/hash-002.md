# HSET, HGET, HMGET, and HGETALL in Redis Hash

A Redis **Hash** stores multiple **field → value** pairs inside **a single key**. It is well suited when an object has many attributes and the application frequently needs to update or read individual attributes without fetching the entire object and writing it back. The four foundational commands are:

- `HSET`: add or update one or more fields.
- `HGET`: read the value of a single field.
- `HMGET`: read a specified group of fields in the requested order.
- `HGETALL`: retrieve all field–value pairs of a Hash.

This lesson belongs to the **Hash** chapter in the Redis learning module and lays the foundation for key design, caching, TTL, transactions, replication, clustering, Java integration, and performance diagnostics. The focus is not merely memorizing syntax, but choosing the right command based on **the number of fields to read, data transfer cost, and semantics when data is missing or being updated**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **Redis key** from a **Hash field**, and understand how a Hash differs from a String storing JSON.
2. Use `HSET` to create a Hash, add fields, update fields, and interpret its return value accurately.
3. Use `HGET` and recognize the result when a field or key does not exist.
4. Use `HMGET` to read multiple fields, handle `nil` positions, and preserve the mapping between requested fields and returned values.
5. Use `HGETALL` and know when you should avoid fetching an entire Hash.
6. Compare the cost of each command against Hash size and the number of fields needed.
7. Combine these four commands with TTL, key naming conventions, `WRONGTYPE` error handling, and Java client access.

## 2. Data Model: One Key Containing Multiple Fields

For example, an application stores profile data for user `42`:

```text
Redis database
  |
  +-- key: user:42             (type = hash)
         |
         +-- name          -> "Linh"
         +-- email         -> "linh@example.test"
         +-- tier          -> "gold"
         +-- login_count   -> "7"
```

In this example:

- `user:42` is the **key** in the Redis keyspace. You can inspect its type with `TYPE user:42`.
- `name`, `email`, `tier`, `login_count` are **fields**, not independent keys in the keyspace.
- `"Linh"` or `"7"` is the **value** of each field. Essentially, fields and values are handled by Redis as byte strings; the application decides encoding rules, numeric types, and content interpretation.
- A Hash does not enforce a fixed schema: different objects can have different sets of fields. The application must define required fields, valid values, and data versions itself.

Operation diagram:

```mermaid
flowchart LR
    Client["Application / redis-cli"] -->|"HSET user:42 name Linh"| Redis["Redis server"]
    Client -->|"HMGET user:42 name tier"| Redis
    Redis --> Hash["Key: user:42 · Hash"]
    Hash --> Name["name = Linh"]
    Hash --> Tier["tier = gold"]
    Hash --> Count["login_count = 7"]
    Redis -->|"Values per command"| Client
```

Hashes are suited for storing related attributes of an object; they should not be treated like a relational table with `JOIN` queries, automatic indexes on every field, or automatic schema validation.

## 3. Syntax and Result Overview

| Command | Basic syntax | Action | Primary result |
| --- | --- | --- | --- |
| `HSET` | `HSET key field value [field value ...]` | Create, add, or update fields | **Number of newly added fields** (integer); existing updated fields are not counted as new |
| `HGET` | `HGET key field` | Read one field | Field value; `nil` if key/field does not exist |
| `HMGET` | `HMGET key field [field ...]` | Read specified multiple fields | List of values **in exact requested field order**, `nil` in missing positions |
| `HGETALL` | `HGETALL key` | Read all field–value pairs | All field–value pairs; empty result if key does not exist |

These commands operate on **keys of type Hash**. If a key already exists as a String or List, calling these commands on it typically returns a `WRONGTYPE` error. A non-existent key is valid for `HSET` to create a Hash.

### 3.1. Prerequisites for Running Examples

The command snippets use `redis-cli` against a standalone Redis instance serving at `127.0.0.1:6379`. With Docker Compose having a service named `redis`, you can replace `redis-cli` with `docker compose exec redis redis-cli`. If the instance enables ACL/TLS, configure connection and permissions accordingly.

Use a **dedicated practice Redis instance**, because the examples create and modify `demo:hash:*` keys. For reproducible results, use this prefix rather than touching real application keys.

## 4. `HSET` — Creating a Hash and Adding or Updating Fields

### 4.1. Adding a New Field

```bash
redis-cli HSET demo:hash:user:42 name "Linh"
redis-cli TYPE demo:hash:user:42
redis-cli HGET demo:hash:user:42 name
```

Expected output:

```text
HSET ...                 -> (integer) 1
TYPE ...                 -> hash
HGET ... name            -> "Linh"
```

When the key does not exist yet, `HSET` **creates a Hash** and writes the first field. Returning `1` indicates that one new field was added.

### 4.2. Updating an Existing Field

```bash
redis-cli HSET demo:hash:user:42 name "Linh Nguyen"
redis-cli HGET demo:hash:user:42 name
```

The first `HSET` command is expected to return `0`, because `name` already existed and only had its **value updated**; the subsequent `HGET` returns `"Linh Nguyen"`.

This is an important distinction: **`HSET` returning `0` does not mean the operation failed**. Redis may have updated the field successfully, while the count of *newly created* fields is 0.

### 4.3. Adding or Updating Multiple Fields in One Command

```bash
redis-cli HSET demo:hash:user:42 \
  name "Linh" \
  email "linh@example.test" \
  tier "gold" \
  login_count "7"
```

Multi-line syntax with `\` at line endings is for shells that support this line continuation style (such as bash). On PowerShell or other terminals, use a single line:

```text
HSET demo:hash:user:42 name "Linh" email "linh@example.test" tier "gold" login_count "7"
```

Assuming only `name` already existed and the three fields `email`, `tier`, and `login_count` are newly added, the command returns `3`. If all fields already existed, the command still updates their values but returns `0`.

**Multiple field–value pairs in a single `HSET` execute as one atomic Redis command.** Another client will not observe a state where `name` has changed while `tier` from that same command has not yet changed. If the application sends four separate `HSET` commands, other clients can observe intermediate states between commands.

### 4.4. `HSET` Does Not Replace the Entire Hash Object

Suppose the Hash currently holds:

```text
name  = "Linh"
email = "linh@example.test"
tier  = "gold"
```

Run:

```bash
redis-cli HSET demo:hash:user:42 tier "silver"
```

Redis only updates `tier`. Fields `name` and `email` are preserved.

To remove a field that is no longer used, use `HDEL key field`. Writing a new set of fields with `HSET` **does not automatically delete unmentioned old fields**, so `HSET` cannot be treated as a full-Hash replacement under a new schema.

## 5. `HGET` — Reading Exactly One Field

Syntax:

```text
HGET key field
```

Example:

```bash
redis-cli HGET demo:hash:user:42 name
redis-cli HGET demo:hash:user:42 tier
redis-cli HGET demo:hash:user:42 email
```

Redis reads the field directly inside the Hash; the application does not receive the entire Hash. This is the right choice if a screen only needs a single attribute, such as membership `tier`.

### 5.1. Non-Existent Key or Field

```bash
redis-cli HGET demo:hash:user:42 unknown_field
redis-cli HGET demo:hash:missing name
```

Both cases return **nil / null depending on the protocol or client**. `HGET` alone cannot distinguish between "Hash key exists but lacks the field" and "key does not exist."

If business logic needs to know the exact reason, you can check further:

```bash
redis-cli EXISTS demo:hash:user:42
redis-cli HEXISTS demo:hash:user:42 unknown_field
redis-cli TYPE demo:hash:user:42
```

- `EXISTS` checks whether the **key** exists.
- `HEXISTS` checks whether the **field** exists in the Hash.
- `TYPE` determines the data type of the key.

Separate inspection commands may observe state changing between calls. If you need a consistent result for an important decision, design an appropriate atomic operation.

### 5.2. Distinguishing an Empty Field from a Non-Existent Field

```bash
redis-cli HSET demo:hash:user:42 nickname ""
redis-cli HGET demo:hash:user:42 nickname
redis-cli HEXISTS demo:hash:user:42 nickname
```

`nickname` **exists** with an empty string value, unlike `nil` for a missing field. `HEXISTS` returns `1` for this field. In Java or another API, you must distinguish `null` from `""`; blurring them makes it easy to overwrite or treat a valid value as missing data.

## 6. `HMGET` — Reading Selected Multiple Fields

Syntax:

```text
HMGET key field [field ...]
```

Suppose the Hash currently holds:

```text
name = "Linh"
email = "linh@example.test"
tier = "silver"
```

Read two fields:

```bash
redis-cli HMGET demo:hash:user:42 name tier
```

Result in exact requested order:

```text
1) "Linh"
2) "silver"
```

Include a field that does not exist yet:

```bash
redis-cli HMGET demo:hash:user:42 email nickname_not_found name
```

Result:

```text
1) "linh@example.test"
2) (nil)
3) "Linh"
```

**List position is an important contract of `HMGET`.** The first element corresponds to `email`, the second to `nickname_not_found`, and the third to `name`. Applications should not strip `nil` items from the list before zipping by index, as doing so mismatches fields and values.

### 6.1. What If the Key Does Not Exist?

```bash
redis-cli HMGET demo:hash:missing name tier email
```

The command returns three `nil` values, corresponding to the three queried fields. It does **not** return an empty list. This differs from `HGETALL` on a missing key, which returns an empty result.

### 6.2. Why Use `HMGET` Instead of Multiple `HGET` Calls?

If you need `name`, `tier`, and `email`, you could call three separate `HGET` commands. `HMGET` is usually preferable because:

1. **Reduces network round trips**: one command instead of three sequential request–response pairs.
2. **Clear list of fields to read**: results align with the argument order.
3. **Single command execution point**: fields are read within one Redis command; with three independent `HGET` calls, another write could interleave between commands.

The total cost of `HMGET` still depends on **the number of requested fields**, so do not pass thousands of fields unboundedly just to avoid another Redis call. If responses get too large, batch according to latency and client memory requirements.

### 6.3. `HMGET` Returns Values Without Field Names

Redis returns a list of values in order, not full field–value pairs like `HGETALL`. Therefore, client code must know the input field list or use a library API that preserves the field–value mapping.

## 7. `HGETALL` — Fetching the Entire Hash

Syntax:

```text
HGETALL key
```

```bash
redis-cli HGETALL demo:hash:user:42
```

If you ran the earlier examples sequentially, the Hash also has `login_count` and `nickname` (empty string). CLI output in RESP2 mode might look like:

```text
1) "name"
2) "Linh"
3) "tier"
4) "silver"
5) "email"
6) "linh@example.test"
7) "login_count"
8) "7"
9) "nickname"
10) ""
```

This is **an example of an ordering that may appear**, not a stable order. Redis does not guarantee `HGETALL` sorts fields by insertion order, by name, or by schema order.

- In RESP2, fields and values are typically represented as a flat alternating list `field, value, field, value, ...`.
- In RESP3, the response can carry a **map** data type.
- `redis-cli` and libraries such as Lettuce or Jedis can convert the response into field–value pairs or a `Map`. Do not write parsers that rely on a fixed CLI display order.

### 7.1. What Does a Non-Existent Hash Return?

```bash
redis-cli HGETALL demo:hash:missing
```

The result is an **empty collection**, with no field–value pairs. This looks the same as a Hash key whose fields were all deleted: when the last field is removed with `HDEL`, the Hash key ceases to exist. `HGETALL` cannot be used to distinguish prior deletion states.

### 7.2. Only Use `HGETALL` When the Whole Object Is Needed

For example, if a profile page needs all attributes of `user:42` and the Hash typically has only 5–15 short fields, `HGETALL` retrieves all needed data in a single command.

Conversely, if a Hash contains hundreds of thousands of fields or very large values, `HGETALL` can cause Redis to:

- Traverse the entire Hash and construct a huge response.
- Spend significant CPU and time serving a single long command.
- Increase network bandwidth and memory used to receive/decode data on the client side.
- Increase latency for other clients if a command occupies the main command execution thread for too long.

When only three fields are needed, use `HMGET`. When sequential iteration of **a large Hash** is needed for auditing or background processing, consider cursor-based `HSCAN`; `HSCAN` has caveats regarding duplicates and concurrent modifications, so it is not a consistent snapshot.

## 8. Comparing Complexity and Usage Cost

| Command | Typical time complexity | Returned data | Usage recommendation |
| --- | --- | --- | --- |
| `HSET key field value` | O(1) per field–value pair | Integer counting newly added fields | Write/update a specific field |
| `HSET` with N pairs | O(N) by pairs sent | One integer | Update several related fields in one command |
| `HGET key field` | O(1) | One value or nil | Only one attribute needed |
| `HMGET key f1 ... fN` | O(N) by requested fields | N values, possibly containing nil | Known subset of fields needed |
| `HGETALL key` | O(M) by total fields in Hash | M field–value pairs | Small/medium Hash when all fields are needed |

In this table, N is the number of fields **requested or updated**, and M is the total number of fields **currently in the Hash**. Value byte sizes and network overhead still affect real-world latency; O(1) does not mean every `HGET` always takes a fixed constant duration regardless of load or data size.

### 8.1. Application Selection Example

Suppose a Hash has 200 fields, yet the user list view only needs `name` and `tier`.

- `HGETALL` would return **200 fields and 200 values** even though the view uses only two fields.
- Two `HGET` calls return two values, but may cost two sequential round trips.
- `HMGET key name tier` returns **exactly two values in one call** and is usually the most appropriate option.

If a detail view uses 10 fields out of a Hash with only 10–12 fields, `HGETALL` can be simple and reasonable. The decision should be based on **the ratio of needed fields, data size, call frequency, and consistency requirements**, rather than a rigid rule that every Hash must be read with one single command.

## 9. Complete Walkthrough with `redis-cli`

This walkthrough uses the key `demo:hash:profile:1001` on a dedicated lab Redis instance.

### 9.1. Initialize the Object

```bash
redis-cli HSET demo:hash:profile:1001 name "Mai" email "mai@example.test" tier "basic" login_count "0"
redis-cli TYPE demo:hash:profile:1001
redis-cli HLEN demo:hash:profile:1001
```

Assuming the key did not exist, `HSET` returns `4`, `TYPE` returns `hash`, and `HLEN` returns `4`. `HLEN` counts fields inside the Hash, not keys in the database.

### 9.2. Partial Read and Full Read

```bash
redis-cli HGET demo:hash:profile:1001 name
redis-cli HMGET demo:hash:profile:1001 email tier phone
redis-cli HGETALL demo:hash:profile:1001
```

Expected semantics:

- `HGET ... name` returns `"Mai"`.
- `HMGET ... email tier phone` returns `"mai@example.test"`, `"basic"`, `nil`.
- `HGETALL` returns all four pairs; ordering is unspecified.

### 9.3. Update Multiple Fields at Once

```bash
redis-cli HSET demo:hash:profile:1001 tier "premium" email "mai.new@example.test" city "Da Nang"
redis-cli HLEN demo:hash:profile:1001
redis-cli HMGET demo:hash:profile:1001 tier email city
```

Because `tier` and `email` already existed, only `city` is new; `HSET` is expected to return `1`. `HLEN` becomes `5`. `HMGET` returns the three values in order: `premium`, `mai.new@example.test`, `Da Nang`.

### 9.4. Check Field Existence and Delete a Field

```bash
redis-cli HEXISTS demo:hash:profile:1001 city
redis-cli HDEL demo:hash:profile:1001 city
redis-cli HEXISTS demo:hash:profile:1001 city
redis-cli HGET demo:hash:profile:1001 city
redis-cli HGETALL demo:hash:profile:1001
```

Before deletion, `HEXISTS` returns `1`; after `HDEL`, it returns `0` and `HGET` returns `nil`. The remaining fields stay intact.

### 9.5. Clean Up the Lab Key When No Longer Needed

```bash
redis-cli UNLINK demo:hash:profile:1001
```

`UNLINK` removes the key from the keyspace and can reclaim memory in the background for sufficiently complex objects. Delete **only the exact practice keys** created, avoiding `FLUSHDB` or `FLUSHALL` on a shared Redis instance.

## 10. Command-Level Atomicity and Concurrent Updates

Redis executes each standard `HSET`, `HGET`, `HMGET`, and `HGETALL` command as **an atomic operation at the command level** on the instance. However, a sequence of multiple commands from an application **does not automatically become a transaction**.

### 10.1. Multi-Field `HSET` Protects Against Intermediate States Within the Command

Suppose the application needs to change `tier` and `discount_rate` together so the two values always correspond:

```bash
redis-cli HSET demo:hash:account:42 tier "premium" discount_rate "0.10"
```

Both fields are updated in the same command. Another client cannot read a half-updated state **between the two field pairs in this command**.

If replaced by two separate commands:

```bash
redis-cli HSET demo:hash:account:42 tier "premium"
redis-cli HSET demo:hash:account:42 discount_rate "0.10"
```

Another client could call `HMGET` after the first command and before the second, observing `tier = premium` while `discount_rate` still has the old value.

### 10.2. `HMGET` and `HGETALL` Fetch Data in a Single Read

When reading multiple related fields in **one `HMGET`**, they are fetched within a single command; the application avoids another write interleaving between two independent `HGET` calls.

Still, the response can become **stale immediately after Redis returns it** if another client continues updating the data. `HMGET` does not lock the Hash for subsequent application operations.

### 10.3. "Read–Compute–Write" Workflows Need Extra Consideration

Suppose two clients both read `login_count = 7` via `HGET`, add 1 locally, and both call `HSET` with value 8. In this case, **one update can be lost**.

For incrementing numeric fields, prefer the dedicated Redis command:

```bash
redis-cli HSET demo:hash:counter:42 login_count "7"
redis-cli HINCRBY demo:hash:counter:42 login_count 1
redis-cli HINCRBY demo:hash:counter:42 login_count 1
redis-cli HGET demo:hash:counter:42 login_count
```

With no other operations intervening, the final result is `9`. `HINCRBY` performs an atomic integer increment in one command; this example just extends Hash usage, while this lesson focuses on the four basic read/write commands.

For business workflows that need to check conditions and update multiple keys or fields based on current state, `WATCH`/`MULTI`/`EXEC`, Lua scripts, or Redis Functions may be required depending on the scenario.

## 11. TTL, Hash Lifecycle, and Fields

### 11.1. TTL Applies to the Hash Key

A Hash is also **a Redis key**, so a TTL can be set on the entire key:

```bash
redis-cli HSET demo:hash:session:7 user_id "42" device "mobile"
redis-cli EXPIRE demo:hash:session:7 600
redis-cli TTL demo:hash:session:7
```

When the key expires, the entire Hash is no longer readable as a valid key. Calling `HGET` returns `nil`, `HMGET` returns nil per field, and `HGETALL` returns an empty result.

On a Hash key that already has a TTL, standard field-update commands like `HSET` **preserve the key's existing expiration**; they do not automatically extend the TTL whenever a field is modified:

```bash
redis-cli HSET demo:hash:session:7 device "desktop"
redis-cli TTL demo:hash:session:7
```

If the application wants to extend a session lifetime on activity, it needs an explicit renewal policy using `EXPIRE` or an atomic operation appropriate for the business requirement.

### 11.2. Fields Do Not Automatically Have Independent TTLs in the Basic Hash Model

In the basic model, `EXPIRE demo:hash:session:7 600` sets the expiration on the **key**, not specifically on `device` or `user_id`. Newer Redis versions support expiration at the Hash field level via dedicated commands; use these only when your deployed server version and client library support them, and understand how key TTL and field TTL interact.

Do not assume that `HSET`, `HGET`, `HMGET`, or `HGETALL` manage separate expirations per field.

### 11.3. Deleting All Fields Also Affects the Key

When `HDEL` removes the last remaining field, Redis deletes the empty Hash key. Therefore `EXISTS key` can return `0` after all fields are deleted, and `HGETALL key` returns empty; applications should not assume Redis keeps an empty Hash key around forever.

## 12. Errors and Edge Cases to Handle

### 12.1. `WRONGTYPE`: Key Already Holds Another Type

```bash
redis-cli SET demo:hash:wrongtype "plain-string"
redis-cli HSET demo:hash:wrongtype name "Linh"
redis-cli HGET demo:hash:wrongtype name
redis-cli TYPE demo:hash:wrongtype
```

The Hash commands return a `WRONGTYPE` error because `demo:hash:wrongtype` is currently a **String**. `TYPE` returns `string`.

Do not automatically `DEL`/`UNLINK` this key just to make Hash commands succeed in a real application; determine why two business flows share a key name while expecting different types, then fix the naming convention or migration process.

### 12.2. Values with Whitespace and Special Strings

When running in a shell, wrap strings containing spaces in appropriate quotes:

```bash
redis-cli HSET demo:hash:quote display_name "Mai Nguyen" note "Hello Redis"
redis-cli HMGET demo:hash:quote display_name note
```

Redis has no separate `null` type for a Hash field the way Java does. To represent "phone number not provided," applications usually choose **omitting the field** or an explicit value convention; avoid treating the literal string `"null"` as equivalent to a missing field.

### 12.3. Numeric Data Is Still Stored as Value Bytes

```bash
redis-cli HSET demo:hash:profile:11 points "100" active "true"
redis-cli HMGET demo:hash:profile:11 points active
```

`"100"` and `"true"` are merely string representations of data; the client must convert and validate types upon use. `HGET` does not automatically return a Java `Integer` or `Boolean` object. To safely increment integer fields, look at `HINCRBY` instead of `HGET` followed by `HSET`.

### 12.4. Race When a Key Expires Between Two Commands

An application calls `HEXISTS` and sees a field exists, yet moments later `HGET` returns `nil`. This can happen if the key's TTL expires or another client deletes the field between the two commands. Each command is processed individually, so applications must be designed assuming data **can change between calls**.

## 13. Java Lettuce: Using the Right API for One, Multiple, and All Fields

The example below demonstrates connecting to standalone Redis from Java using synchronous Lettuce. The project requires a `lettuce-core` dependency compatible with your Java version. It assumes Redis is running on `127.0.0.1:6379` without authentication in a lab environment.

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Map;

public class RedisHashFourCommands {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> conn =
                     client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            String key = "demo:hash:java:user:42";

            // HSET: write multiple fields in one operation.
            redis.hset(key, Map.of(
                    "name", "Linh",
                    "email", "linh@example.test",
                    "tier", "gold"
            ));

            // HGET: read a single field. Returns null if missing.
            String name = redis.hget(key, "name");
            System.out.println("name = " + name);

            // HMGET: results match the order of requested fields.
            List<KeyValue<String, String>> selected =
                    redis.hmget(key, "email", "phone", "tier");

            for (KeyValue<String, String> item : selected) {
                String value = item.hasValue()
                        ? item.getValue()
                        : "<missing>";
                System.out.println(item.getKey() + " = " + value);
            }

            // HGETALL: can read all fields when the Hash is small.
            Map<String, String> profile = redis.hgetall(key);
            System.out.println("All fields = " + profile);
        } finally {
            client.shutdown();
        }
    }
}
```

Things to keep in mind when moving from `redis-cli` to Java:

- The `hget` API can return `null` for missing fields, so do not invoke methods on the returned value before checking.
- Lettuce's `hmget` returns a list of `KeyValue` objects, preserving the association between field and value; `hasValue()` indicates whether a value is present.
- `hgetall` returns a `Map`; do not assume the map's iteration order reflects how Redis stores fields. If the UI requires a specific order, sort in the application according to your own rules.
- The String codec in this example suits plain text. For binary data, JSON, or complex objects, pick an appropriate codec/serialization strategy and manage data versioning.
- In Redis Cluster, a Hash key still resides in one hash slot on the node owning that key; a single `HGETALL key` command does not automatically distribute fields of **the same key** across multiple shards.

If you need to read the same few fields across **many user keys**, a single `HMGET` command only accepts **one Hash key**. Consider client-side pipelining/async/batching to reduce round trips, or design a data structure tailored to multi-key reads; do not append multiple keys into `HMGET`'s field list.

## 14. Data Modeling: Choosing Hash or String?

Suppose a user has `name`, `tier`, `city`, `email`, and `last_login`:

| Need | Recommendation | Reason |
| --- | --- | --- |
| Frequently edit `tier` or `city` individually | One Hash `user:42` | `HSET` updates a field, `HGET` reads a field |
| List screen needs only `name` and `tier` | `HMGET user:42 name tier` | Avoids returning remaining fields |
| Detail screen needs almost all fields of a small Hash | `HGETALL user:42` | One command fetches the whole object |
| Store an entire JSON document and always read/write the whole document | A String holding JSON may fit | Simpler if individual field updates are not needed |
| Find users by `tier=gold` | Additional index/query mechanism needed | Hashes do not automatically provide global secondary indexes on field values |
| Need to update an integer inside a field | `HINCRBY` | Avoids read–modify–write races |
| Want each attribute to have a very different lifecycle | Consider splitting keys or supported field-expiry mechanisms | Standard Hash key-level TTL applies to the whole object |

**Do not use `HGETALL` just because a Hash is viewed as an "object."** Choose the command based on how many fields are needed; adding new fields over multiple feature iterations can turn a once-cheap `HGETALL` into an expensive operation.

### 14.1. Maintainable Key and Field Naming

Example:

```text
key: user:42
fields: name, email, tier, created_at, last_login
```

Establish conventions for:

- Key prefixes indicating entity type and ID, e.g., `user:42`.
- Consistent field casing, e.g., `created_at` rather than mixing in `createdAt`.
- Clear timestamp formats (Unix milliseconds, seconds, or ISO 8601), preventing two services from interpreting them differently.
- How optional fields are represented: omitting the field when absent versus using an explicit default value.
- Key TTL policies and migrations when changing schemas.
- Bounds on Hash size, field count, and queryability so a single Hash does not grow unboundedly.

## 15. Common Pitfalls

| Symptom | Common cause | How to handle |
| --- | --- | --- |
| `HSET` returns `0`, mistaken for a write failure | Field already existed and was updated | Understand `HSET` returns **newly added field count**; verify with `HGET` if needed |
| `HGET` returns nil | Key does not exist or field is absent | Distinguish via `EXISTS`, `HEXISTS`, and business requirements |
| `HMGET` returns nil in the middle of the list | One requested field does not exist | Preserve list positions; do not strip nils before indexing |
| `HMGET` on a non-existent key returns multiple nils | Returns one nil entry per queried field | Do not treat a list of nils as a connection error |
| `HGETALL` returns fields in a "strange" order | Field order is not guaranteed | Convert to a map or sort in the application |
| `HGETALL` causes oversized responses | Hash has too many fields/values | Use `HMGET` for needed fields or `HSCAN` in batches |
| `WRONGTYPE` | Key holds a String/List/other type | Resolve key naming conflicts; inspect with `TYPE` |
| Calling `SET` on a key name meant for a Hash | `SET` writes a String value replacing the key | Unify design; avoid reusing the same key for two types |
| After `HSET` on a field, TTL is not extended | `HSET` does not automatically reset key TTL | Re-apply `EXPIRE` if business logic requires it |
| Two clients `HGET` then `HSET` the same counter | Race condition causing lost updates | Use `HINCRBY` or an appropriate atomic operation |
| `HSET` does not remove old fields | `HSET` only updates named fields | Use `HDEL` or an explicit migration process |
| Reading `HGETALL`, processing slowly, data changed meanwhile | No ongoing snapshot lock after response | Design version/condition checks for subsequent operations |

## 16. Practice Exercises and Answers

**Exercise 1.** Key `demo:hash:exercise:1` does not exist yet. Run:

```text
HSET demo:hash:exercise:1 name An tier basic
HSET demo:hash:exercise:1 tier gold phone 0900000000
```

**Question:** What do the two `HSET` commands return respectively? How many fields does the Hash have?

**Answer:** The first command returns `2` (two new fields). The second returns `1` (only `phone` is new, while `tier` is updated). The Hash has three fields: `name`, `tier`, and `phone`.

**Exercise 2.** Execute `HMGET demo:hash:exercise:1 email tier name`. In what order are the results returned?

**Answer:** `nil`, `gold`, `An`. Field `email` does not exist yet and still occupies a slot in the list.

**Exercise 3.** If `HGETALL demo:hash:exercise:1` returns `phone` before `name`, is this a bug?

**Answer:** No. `HGETALL` does not promise field ordering. Read it as field–value pairs/a map and sort at the application layer when needed.

**Exercise 4.** Two concurrent requests read `login_count=3`, increment locally, and both `HSET` the value 4. What can happen?

**Answer:** One increment is lost. Use `HINCRBY key login_count 1` for each request to increment atomically.

**Exercise 5.** Hash `user:42` has 500 fields, and a listing API only needs `name` and `tier`. What should you call?

**Answer:** `HMGET user:42 name tier`. It returns only two values and reduces response payload compared to `HGETALL`.

**Exercise 6.** Key `session:42` is a Hash with 30 seconds of TTL remaining. Calling `HSET session:42 device desktop` — does the key automatically get a fresh 30-second TTL from the update time?

**Answer:** No. Standard `HSET` keeps the key's existing deadline; extending it requires a separate TTL update policy.

**Exercise 7.** `HGET user:missing name` returns nil; what does `HGETALL user:missing` return?

**Answer:** `HGETALL` returns an empty result. With `HMGET user:missing name tier`, the result contains **two nils** corresponding to the two queried fields.

**Exercise 8.** One service adds a `city` field using `HSET`, and another service calls `HGETALL`. How do you prevent the second service from misinterpreting the new field?

**Answer:** Agree on schema/version conventions and optional-field handling in the application. Redis Hash does not validate schemas automatically; clients should ignore or handle unknown fields according to clear rules.

## 17. Key Takeaways

- **A Hash is one key containing multiple field–value pairs.** Fields are not independent Redis keys.
- **`HSET` creates or updates fields**; its return value is the **number of new fields**, so `0` can still mean a successful update.
- **`HGET` reads one field** and returns nil when the key or field is missing.
- **`HMGET` reads a group of fields in the exact requested order**; each missing field has its own nil slot.
- **`HGETALL` reads the entire Hash**; convenient for small Hashes when all fields are genuinely needed, but cost grows with Hash size and field order is not guaranteed.
- Each command is atomic at the command level; multiple independent commands are not automatically atomic. For incrementing numeric fields, use `HINCRBY` instead of `HGET` followed by `HSET`.
- **TTL normally attaches to the Hash key**; `HSET` does not automatically refresh the deadline. Check version-specific field expiry rules when your application truly needs per-field expiration.
- When designing APIs or Java clients, **prefer reading only the needed fields** and distinguish missing fields, empty strings, default values, and type errors.

Mastering these four commands helps you build effective object models on Redis, reduce round trips, control response sizes, and prepare for subsequent lessons on Hash updates, TTL, caching, transactions, Java clients, and performance tuning.
