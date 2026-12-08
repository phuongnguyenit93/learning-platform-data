# HSETNX, HEXISTS, HDEL, and HLEN in Redis Hash

## 1. Lesson Objectives

In Redis, a **Hash** is a data type that organizes multiple **field–value** pairs under a single key. Hashes are well suited for storing attributes of an object, session state, small configuration sets, or mapping multiple identifiers to their corresponding values. When implementing a Java application using Redis as a cache or temporary state store, developers often have to answer four questions:

1. How do we **add a field only if it does not already exist**, avoiding overwriting an already-set value?
2. How do we **check whether a field exists**?
3. How do we **delete one or more fields** without accidentally deleting the entire Hash?
4. How do we **count the number of fields currently present** in a Hash?

The four corresponding commands are `HSETNX`, `HEXISTS`, `HDEL`, and `HLEN`. They operate on **fields located inside a Redis key of type Hash**. This lesson belongs to the **Hash** chapter of the Redis module, so it focuses on command behavior, edge cases, atomicity, TTL, and how to invoke them in Java.

**After this lesson**, you will be able to execute and explain the results of all four commands, distinguish them from `HSET`/`HGET`/`DEL`, design safe field-initialization workflows under concurrent clients, and recognize cases that require a more complex atomic operation.

## 2. Reviewing the Hash Model: Key, Field, and Value

Example of a user profile:

```text
Key: prod:shop:profile:u42                Redis type: hash
    |
    +-- field: name        -> value: "An"
    +-- field: city        -> value: "Da Nang"
    +-- field: status      -> value: "active"
    +-- field: loginCount  -> value: "3"
```

This is **one Redis key** with four fields. A Redis Hash does not create four separate keys. `HLEN` counts these four fields; `HEXISTS` checks one field; `HDEL` removes selected fields; `HSETNX` adds a field only if it does not exist yet.

| Concept | Example | Note |
| --- | --- | --- |
| Key | `prod:shop:profile:u42` | Key name in the Redis keyspace; data type is `hash` |
| Field | `name`, `city`, `status` | Identifier inside the Hash; each field is unique within the same Hash |
| Value | `"An"`, `"active"`, `"3"` | Data attached to the field, stored by Redis as a byte string |
| Field count | `4` | `HLEN` counts fields, not keys or bytes |

Redis Hash stores fields and values as byte strings, which can even hold binary data. Having `"3"` in `loginCount` does not turn the Hash into a numeric type; dedicated commands such as `HINCRBY` are what interpret that value as an integer.

Create sample data in the Redis CLI:

```redis
HSET demo:hash:profile:u42 name "An" city "Da Nang" status "active"
TYPE demo:hash:profile:u42
HGETALL demo:hash:profile:u42
```

If the key is brand new, `HSET` returns `3` because three new fields were added. `TYPE` returns `hash`. `HGETALL` displays field–value pairs; do not rely on the returned order of a Hash to infer business ordering.

> **Operation scope:** In the four commands covered here, the `key` parameter refers to the entire Hash, while `field` refers to a single attribute. These commands do not validate profile schemas, authenticate users, or enforce relationships between different Hashes.

## 3. Comparison Table of the Four Commands

| Command | Syntax | Purpose | Return value | Typical complexity |
| --- | --- | --- | --- | --- |
| `HSETNX` | `HSETNX key field value` | Add field only if it does not exist | `1` if added; `0` if field already exists | O(1) |
| `HEXISTS` | `HEXISTS key field` | Check field existence | `1` if present; `0` if absent | O(1) |
| `HDEL` | `HDEL key field [field ...]` | Delete one or more fields | Number of fields actually removed | O(N), N is the number of specified fields |
| `HLEN` | `HLEN key` | Count total existing fields | Non-negative integer | O(1) |

These complexities describe command-level asymptotics. Actual cost also depends on field count, data size, internal encoding, server load, and network connection. All four commands operate on **a single Hash key**, so they do not require other keys to share the same hash slot when running on Redis Cluster.

## 4. HSETNX: Add a Field Only If It Does Not Exist

### 4.1. Syntax and Behavior

```redis
HSETNX key field value
```

`HSETNX` stands for "Hash SET if Not eXists." The `NX` condition applies to the **field inside the Hash**, not the existence of the whole key:

- If **the key does not exist yet**, Redis creates a new Hash, adds the field, and returns `1`.
- If **the key is already a Hash but the field does not exist**, Redis adds the field and returns `1`.
- If **the field already exists**, Redis preserves the old value and returns `0`.
- If the key exists with a **non-Hash type**, Redis returns a `WRONGTYPE` error.

Example:

```redis
DEL demo:hash:init
HSETNX demo:hash:init status "pending"
HSETNX demo:hash:init status "approved"
HGET demo:hash:init status
HLEN demo:hash:init
```

The two `HSETNX` commands return `1` and `0` respectively; `HGET` still returns `pending`; `HLEN` is `1`. The second call does not replace `pending` with `approved`.

### 4.2. An Empty Field Still Counts as Existing

`HSETNX` checks **field presence**, not whether the value is empty, zero, or `"null"`:

```redis
HSET demo:hash:init note ""
HEXISTS demo:hash:init note
HSETNX demo:hash:init note "first-value"
HGET demo:hash:init note
```

`HEXISTS` returns `1`; `HSETNX` returns `0`; `HGET` returns an empty value. A field holding an empty string is completely different from a **non-existent field**.

If an application wants to "assign only when value is empty or field is absent," standalone `HSETNX` cannot satisfy that. In that case, an atomic conditional update workflow—such as a Lua script or appropriate transaction—is needed.

### 4.3. Why Is HSETNX Better Than HEXISTS Followed by HSET?

Suppose two services want to initialize the `createdBy` field for the same Hash:

```text
Client A: HEXISTS key createdBy -> 0
Client B: HEXISTS key createdBy -> 0
Client A: HSET key createdBy "service-A"
Client B: HSET key createdBy "service-B"
```

Client B overwrites the value that Client A just inserted. Having `HEXISTS` and `HSET` as two separate commands does not guarantee the condition still holds when the write executes.

Replace with:

```redis
HSETNX demo:hash:order:o77 createdBy "service-A"
```

If both clients invoke `HSETNX` concurrently with different values, **only one call can add the field when the field initially did not exist**; the other call receives `0`. Each Redis command is atomic on that key. This is appropriate for **initializing a field once**, such as `firstSeenAt`, `createdBy`, or a timestamp not previously set.

**Do not overgeneralize:** a single successful `HSETNX` does not make an entire multi-step workflow atomic. If after adding the field the application also has to write to a database, publish an event, or update another key, those steps need their own consistency/recovery strategy.

### 4.4. Comparing HSET and HSETNX

| Case | `HSET key field value` | `HSETNX key field value` |
| --- | --- | --- |
| Key does not exist | Creates Hash, adds field | Creates Hash, adds field |
| Field does not exist | Adds field | Adds field |
| Field already exists | **Overwrites value** | **Keeps existing value** |
| Return value | Number of **newly added** fields; updating existing fields does not increase this | `1` when added, `0` when already present |
| Write multiple fields in one command | Yes: `HSET key f1 v1 f2 v2` | No: syntax accepts only one field/value pair |

`HSETNX` is not a variant of `SET key value NX`: `SET ... NX` checks the **Redis key**; `HSETNX` checks the **field inside a Hash**.

## 5. HEXISTS: Check Whether a Field Exists

### 5.1. Syntax

```redis
HEXISTS key field
```

Redis returns:

- `1` if the key is a Hash and contains the queried field.
- `0` if the Hash lacks that field **or the key does not exist**.
- A `WRONGTYPE` error if the key exists with another type.

Example:

```redis
HSET demo:hash:user:u42 name "An" status "active"
HEXISTS demo:hash:user:u42 name
HEXISTS demo:hash:user:u42 phone
HEXISTS demo:hash:missing name
```

The results are `1`, `0`, and `0` respectively. A value of `0` alone does not tell you whether **the Hash lacks the field** or **the Redis key is completely absent**. If business logic needs to distinguish the two, the application can check `EXISTS key` or `TYPE key`, keeping in mind that data may change between commands.

### 5.2. HEXISTS Does Not Read the Value

Suppose field `balance` currently holds `"0"`:

```redis
HSET demo:hash:wallet:u42 balance "0"
HEXISTS demo:hash:wallet:u42 balance
HGET demo:hash:wallet:u42 balance
```

`HEXISTS` returns `1`, while `HGET` returns the string `"0"`. Only use `HEXISTS` when the question is **presence vs. absence**; do not use it to infer a non-empty value, access permission, or positive balance.

### 5.3. When Is Checking First Sufficient?

`HEXISTS` is useful for read-only branching logic or state inspection:

- The UI needs to know whether a user has set an `avatarUrl` field yet.
- Checking whether a cached Hash includes an `etag` field.
- Operational tools verifying whether a configuration field exists.

However, if the goal is **conditional writing**, prefer `HSETNX` or a conditional command/script instead of `HEXISTS` followed by `HSET`. In multi-client systems, Hash state can change immediately after `HEXISTS` returns.

## 6. HDEL: Delete One or More Fields

### 6.1. Syntax and Return Value

```redis
HDEL key field [field ...]
```

`HDEL` deletes the specified fields within **one Hash**. The result is the **number of fields actually removed**, not the number of field names passed in.

```redis
HSET demo:hash:account:u42 name "An" city "Da Nang" phone "012345"
HDEL demo:hash:account:u42 phone nickname
HGETALL demo:hash:account:u42
HLEN demo:hash:account:u42
```

If the Hash previously contained only `name`, `city`, and `phone`, `HDEL` returns `1`: `phone` is removed, whereas `nickname` never existed. The two remaining fields stay intact; `HLEN` returns `2`.

Important cases:

- If the key does not exist yet, `HDEL` returns `0`.
- If none of the specified fields exist, it returns `0`.
- If multiple fields exist, it returns the count of successfully deleted fields.
- If the key exists as a String, Set, List, or other type, Redis reports `WRONGTYPE`.

### 6.2. Deleting the Last Field Makes the Hash Disappear

Redis does not keep an empty Hash as an existing key. When the last field is deleted, **the entire Hash key is removed**.

```redis
HSET demo:hash:one-field status "pending"
HLEN demo:hash:one-field
HDEL demo:hash:one-field status
EXISTS demo:hash:one-field
TYPE demo:hash:one-field
HLEN demo:hash:one-field
```

Results in order: `1` (field), `1` (deleted), `0` (key gone), `none`, and `0`. This affects TTL: when the key disappears, the key's expiration also disappears; if `HSETNX` later recreates a Hash with the same name, it is a brand-new key and does not inherit the old TTL.

### 6.3. Distinguishing HDEL and DEL

```redis
HDEL demo:hash:user:u42 phone
DEL demo:hash:user:u42
```

- `HDEL` removes **the `phone` field**, preserving other fields if any remain.
- `DEL` removes **the entire Redis key**, meaning every field/value inside the Hash.

If the goal is "remove one attribute from a profile," use `HDEL`; if the goal is "delete the entire cached profile," use `DEL` after confirming the appropriate scope.

### 6.4. HDEL and Concurrency

If you only need to know whether a field was deleted, **the return value of `HDEL` already provides that information**. There is no need to call `HEXISTS` beforehand:

```redis
HDEL demo:hash:account:u42 obsoleteField
```

Returning `1` means the field actually existed and was removed by this operation; `0` means no field was deleted. Two clients deleting the same field concurrently will not cause the field to be "deleted twice"; one client can receive `1` and the other `0`.

If the requirement is "delete only when the current value equals an expected value," standalone `HDEL` has no value-comparison condition. Reading `HGET` and then calling `HDEL` suffers from a race condition; an atomic check-and-delete via a script or controlled transaction is required.

## 7. HLEN: Count Fields in a Hash

### 7.1. Syntax

```redis
HLEN key
```

`HLEN` returns the number of fields in the Hash at the moment the command executes:

- Hash with 5 fields → `5`.
- Key does not exist → `0`.
- Key exists with another type → `WRONGTYPE` error.

```redis
HSET demo:hash:profile:count name "An" city "Da Nang" status "active"
HLEN demo:hash:profile:count
HSET demo:hash:profile:count status "inactive"
HLEN demo:hash:profile:count
HDEL demo:hash:profile:count city
HLEN demo:hash:profile:count
```

The `HLEN` results are `3`, `3`, and `2`. Overwriting a field with `HSET` does not increase the field count; only adding new fields increases `HLEN`.

### 7.2. HLEN Is Not Data Size in Bytes

A Hash containing 2 fields, each with a multi-kilobyte value, still has `HLEN = 2`. Conversely, a Hash with thousands of short fields has a large `HLEN` yet does not tell you exact total memory consumed.

Distinguish:

| Need | Appropriate tool |
| --- | --- |
| Count fields currently in a Hash | `HLEN` |
| Check a specific field | `HEXISTS` |
| Read all fields and values (use caution on large Hashes) | `HGETALL` |
| Iterate a large Hash incrementally | `HSCAN` |
| Estimate memory usage of a key for diagnostics | `MEMORY USAGE key` (if permitted by environment) |

`HLEN` has O(1) complexity without needing to iterate and count all fields on the client side. However, the result is point-in-time; you cannot use `HLEN` followed by a write in another command to enforce a field-count limit when concurrent clients are present.

### 7.3. Counting Fields Is Not Always Counting Entities

If a Hash stores products as `productId → payload`, `HLEN` may correspond to the number of products. But if the Hash also stores metadata fields like `__version` or `__updatedAt`, the field count is no longer the product count.

In data modeling, you must determine whether **each field represents exactly one countable entity**. Do not infer the business meaning of `HLEN` solely from the key name.

## 8. Missing Key, Missing Field, and Wrong Type Scenarios

Here is a set of edge cases to test when writing applications or test suites:

| Initial state | `HSETNX key f v` | `HEXISTS key f` | `HDEL key f` | `HLEN key` |
| --- | --- | --- | --- | --- |
| Key **does not exist** | Creates Hash, adds field, returns `1` | `0` | `0` | `0` |
| Hash exists, **field f absent** | Adds field, returns `1` | `0` | `0` | Current field count |
| Hash exists, **field f present** | Does not overwrite, returns `0` | `1` | `1` and deletes field | Current field count |
| Key exists, type is `string` | `WRONGTYPE` | `WRONGTYPE` | `WRONGTYPE` | `WRONGTYPE` |

**Note on the table:** each cell describes **an independent command run against the stated initial state**, not sequential execution from left to right. Because `HSETNX` and `HDEL` can mutate the Hash, results of subsequent commands depend on the new state.

Example testing a type error:

```redis
SET demo:hash:wrongtype "plain-string"
TYPE demo:hash:wrongtype
HLEN demo:hash:wrongtype
```

`TYPE` returns `string`, while `HLEN` reports a data type error. When encountering `WRONGTYPE`, inspect key namespace design and write sources rather than automatically converting or overwriting data whose owner is unclear.

## 9. TTL, Hash Lifecycle, and Impact of Field Deletion

In Redis, `HSETNX`, `HEXISTS`, `HDEL`, and `HLEN` **are not used to set TTLs**. For key-level TTL, applications can use `EXPIRE`/`PEXPIRE` to set an expiration on **the entire Hash**:

```redis
HSET demo:hash:session:s77 status "active"
EXPIRE demo:hash:session:s77 600
TTL demo:hash:session:s77

HSETNX demo:hash:session:s77 device "mobile"
TTL demo:hash:session:s77

HDEL demo:hash:session:s77 status
TTL demo:hash:session:s77
```

In this example, after adding `device` or deleting `status`, the key-level TTL remains intact because the Hash still has field `device`. If you also delete `device`:

```redis
HDEL demo:hash:session:s77 device
EXISTS demo:hash:session:s77
TTL demo:hash:session:s77
```

`EXISTS` returns `0` and `TTL` returns `-2` because the Hash ran out of fields and the key was deleted. If you now call `HSETNX` with the old key, it creates a brand-new Hash with no TTL by default.

**Version capability distinction:** Redis starting from version 7.4 supports expiration commands for **individual hash fields** (such as `HEXPIRE` and `HPEXPIRE`). That is a separate mechanism from the four commands covered here. When implementing field-level TTL, verify the Redis and client versions as well as the specific semantics of those commands. Do not assume `EXPIRE key 600` sets independent lifetimes per field.

When managing caches, sessions, or temporary data:

1. Decide whether the Hash requires key-level TTL or field-level TTL according to requirements.
2. Set TTL consistently within the initialization workflow; sending `HSETNX` then `EXPIRE` separately can leave a key without a TTL if the client fails between the two commands.
3. Once the last field is deleted, treat the key as gone and all prior TTL as lost.
4. Check `TTL`/`PTTL` when diagnosing: `-1` means the key exists without expiration; `-2` means the key does not exist.
5. Do not use `HSETNX` as a substitute for distributed locking; Redis locks have requirements around ownership, lease duration, and release conditions beyond "field absent."

## 10. Practical Uses: Initializing State and Deleting Attributes

### 10.1. Initializing a Default Field in a Profile

A `shop` service wants `preferredLanguage` to default to `vi` if the user has not chosen one yet:

```redis
HSETNX prod:shop:profile:u42 preferredLanguage "vi"
HGET prod:shop:profile:u42 preferredLanguage
```

If the field does not exist yet, Redis adds the default value. If the user previously saved `"en"`, `"en"` is preserved.

**Authorization note:** the key name must embed the authenticated/authorized user identifier; `HSETNX` does not enforce who is allowed to edit a profile. If you want to initialize defaults for multiple fields conditionally in one transaction, additional design is needed because `HSETNX` handles only one field per command.

### 10.2. Removing Expired Cache Attributes

Suppose a product cache has three fields:

```redis
HSET prod:shop:catalog:product:p104 title "Ao thun" price "250000" oldBadge "HOT"
HLEN prod:shop:catalog:product:p104
HDEL prod:shop:catalog:product:p104 oldBadge
HEXISTS prod:shop:catalog:product:p104 oldBadge
HLEN prod:shop:catalog:product:p104
```

Key outcomes: before deletion there are 3 fields; `HDEL` returns `1`; `HEXISTS` returns `0`; after deletion `HLEN` returns `2`. Both `title` and `price` remain intact.

### 10.3. Counting Fields Marked as Processed

A Hash can use fields as request IDs and values as statuses:

```redis
HSETNX demo:hash:processed-batch req-101 "received"
HSETNX demo:hash:processed-batch req-102 "received"
HLEN demo:hash:processed-batch
```

`HLEN` returns `2`. Calling `HSETNX` again for `req-101` returns `0` and does not increase the field count.

However, **saving a field does not mean the request was processed successfully**. If the system crashes right after marking `received`, retries must distinguish between "received" and "completed," or use an appropriate transaction/coordination mechanism. Avoid treating `HSETNX` as an exactly-once guarantee for external work outside Redis.

### 10.4. Multi-Service Interaction and Namespace Design

Within the same Redis instance, do not use generic keys like `user:42` if different services might write the same name with different types. Use ownership-based patterns, such as:

```text
prod:shop:profile:u42
prod:shop:catalog:product:p104
prod:payment:reconciliation:batch:b88
```

Choosing a Hash or another type depends on per-field access needs. Prefixes are an organizational convention and do not enforce permissions or resource isolation; access control and TTLs must be configured separately.

## 11. Java with Jedis: Safe Hash Operations

In Java, you can invoke all four commands using **Jedis**. The example below assumes a practice Redis server is running at `localhost:6379` and the project includes a compatible Jedis dependency. Do not run against production data because the example executes `DEL` on the test key.

```java
import redis.clients.jedis.Jedis;

public class RedisHashFieldCommands {
    public static void main(String[] args) {
        String key = "demo:hash:java:profile:u42";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Reset demo state so the example is repeatable
            jedis.del(key);

            long firstInsert = jedis.hsetnx(key, "status", "pending");
            long secondInsert = jedis.hsetnx(key, "status", "approved");

            boolean statusExists = jedis.hexists(key, "status");
            String currentStatus = jedis.hget(key, "status");
            long fieldCount = jedis.hlen(key);

            System.out.println("HSETNX first = " + firstInsert);   // 1
            System.out.println("HSETNX second = " + secondInsert); // 0
            System.out.println("HEXISTS = " + statusExists);       // true
            System.out.println("HGET = " + currentStatus);        // pending
            System.out.println("HLEN = " + fieldCount);           // 1

            long removed = jedis.hdel(key, "status", "missingField");
            System.out.println("HDEL removed = " + removed);       // 1
            System.out.println("HLEN after = " + jedis.hlen(key)); // 0
            System.out.println("Key exists = " + jedis.exists(key)); // false
        }
    }
}
```

In this example, `hsetnx` and `hdel` return counts/status numbers; `hexists` returns a boolean and `hlen` returns the field count. Exact method names, overloads, and return types can vary across library versions: check the API of your project's Jedis version, especially when connecting to Redis Cluster.

### 11.1. Writing a Helper to Initialize Only When a Field Is Missing

```java
public static boolean initializeIfMissing(
        Jedis jedis, String key, String field, String initialValue) {
    return jedis.hsetnx(key, field, initialValue) == 1L;
}
```

The method returns `true` when **this exact call** created the field, and `false` when the field already existed. Do not interpret `false` as an "error": the field may have been validly initialized by another client.

### 11.2. Do Not Build Pseudo Multi-Step Transactions with HEXISTS

The following snippet has a race condition:

```java
if (!jedis.hexists(key, "createdBy")) {
    jedis.hset(key, "createdBy", "checkout-service");
}
```

Another client can insert the field between `hexists` and `hset`. If the goal is simply "initialize once," write:

```java
boolean inserted = jedis.hsetnx(key, "createdBy", "checkout-service") == 1L;
```

For more complex requirements, such as "update `status` only if `version` equals the expected version," consider `WATCH`/`MULTI`/`EXEC` or an atomic script. `HSETNX` only checks the existence of **a single field**.

### 11.3. Handling Return Values

When mapping results into business logic, interpret each explicitly:

| Jedis method | What to check | How to handle |
| --- | --- | --- |
| `hsetnx` | Returned `1` or `0`? | `1` = field newly created; `0` = field already existed |
| `hexists` | `true` or `false`? | Reflects state only at check time |
| `hdel` | Actual count of deleted fields | `0` may be a repeated delete request, not necessarily an error |
| `hlen` | Current field count | Do not use as an atomic quota check before a subsequent write |

Most Redis clients throw exceptions on connection errors or Redis command errors such as `WRONGTYPE`. Do not conflate transport/type errors with a valid `0` result; the two should be handled differently.

## 12. Performance and Operating Large Hashes

`HSETNX`, `HEXISTS`, and `HLEN` have nominal O(1) complexity, while multi-field `HDEL` is O(N) in the number of specified fields. This helps when a Hash has many fields, though you should still consider:

- **Value size:** few fields with very large values still consume memory and bandwidth; `HLEN` does not reflect this size.
- **Field count in one Hash:** massive Hashes complicate administration, backups, replication, and full retrieval. Do not call `HGETALL` indiscriminately on huge Hashes.
- **Load concentration on one key:** in Redis Cluster, a Hash is **one key in one hash slot**. You cannot split fields of the same Hash key across multiple slots using hash tags to spread load; you must partition into multiple Hash keys if distribution is truly required.
- **Bulk deletion:** `HDEL key f1 f2 ...` can remove many fields in one command, but an overly long list can make one command run slowly. Use reasonable batch sizes based on real needs.
- **Key monitoring:** use `TYPE`, `HLEN`, and `TTL` for diagnostics; when a large Hash needs traversal, prefer `HSCAN` and handle potential duplicate items when data mutates.
- **Concurrency:** a single atomic command does not make an arbitrary sequence of operations across services transactional. Identify clearly which parts require conditional protection.

Redis can use memory-efficient internal encodings for small Hashes and switch as the Hash grows. Encoding details depend on version and configuration; do not rely on them to define functional behavior of `HSETNX`, `HEXISTS`, `HDEL`, or `HLEN`.

## 13. Common Misconceptions

| Misconception | Reality | How to handle |
| --- | --- | --- |
| `HSETNX` only works when the key already exists | A missing key is created as a Hash | Validate input key/schema and manage TTL after creation |
| `HSETNX` replaces an empty value with the new value | A field with an empty value still **exists** | Use another conditional update if empty values should be replaced |
| `HSETNX` updates multiple fields atomically | The command sets only **one field** | For multiple conditions/fields, use transactions or scripts |
| `HEXISTS=0` guarantees the Hash exists but lacks the field | The key might not exist at all | Distinguish via key-state checks if business logic requires it |
| `HEXISTS=1` proves the value is valid or positive | It only proves the field exists | Use `HGET` and validate the value/schema |
| `HDEL key f1 f2` always returns `2` | Returns the number of fields **actually deleted** | Interpret the result based on key state |
| `HDEL` is like `DEL` | `HDEL` deletes fields; `DEL` deletes the whole key | Pick the proper deletion scope |
| A Hash with all fields deleted remains empty | Redis deletes the Hash key completely | Watch TTL and re-initialization |
| `HLEN` is byte size | `HLEN` is field count | Use memory-measuring tools if byte usage is needed |
| `HLEN` followed by `HSET` enforces a field limit | State can change between the two commands | Combine check and update atomically if required |
| Updating a field via `HSETNX` extends TTL | None of these four commands set/renew key-level TTL | Design an explicit expiration policy |
| Any `0` return value is an error | `0` is often a valid outcome when a condition is unmet or field is absent | Separate Redis/transport errors from command return values |

## 14. Practice Labs: Observing All Four Commands

Run on a learning Redis instance, using only keys prefixed with `demo:hash:lab:`. Each mini-lab below is independent; you can delete demo keys before re-running to observe expected results.

### Lab 1: HSETNX Initializes Only Once

```redis
DEL demo:hash:lab:init
HSETNX demo:hash:lab:init status "new"
HSETNX demo:hash:lab:init status "processed"
HGET demo:hash:lab:init status
HEXISTS demo:hash:lab:init status
HLEN demo:hash:lab:init
```

**Expected:** the two `HSETNX` calls return `1` then `0`; the final value remains `new`; `HEXISTS` returns `1`; `HLEN` returns `1`.

### Lab 2: HEXISTS with Empty vs. Missing Fields

```redis
DEL demo:hash:lab:exists
HSET demo:hash:lab:exists note ""
HEXISTS demo:hash:lab:exists note
HEXISTS demo:hash:lab:exists missing
HEXISTS demo:hash:lab:does-not-exist note
```

**Expected:** `1`, `0`, and `0`. Distinguish "field present with empty value" from "field absent."

### Lab 3: HDEL Counts Actually Deleted Fields

```redis
DEL demo:hash:lab:delete
HSET demo:hash:lab:delete a "1" b "2" c "3"
HDEL demo:hash:lab:delete a unknown
HLEN demo:hash:lab:delete
HDEL demo:hash:lab:delete b c
EXISTS demo:hash:lab:delete
HLEN demo:hash:lab:delete
```

**Expected:** first `HDEL` returns `1`; `HLEN` becomes `2`; second `HDEL` returns `2`; `EXISTS` returns `0`; `HLEN` returns `0`.

### Lab 4: HLEN Does Not Increase When Updating Existing Fields

```redis
DEL demo:hash:lab:count
HSET demo:hash:lab:count f1 "A" f2 "B"
HLEN demo:hash:lab:count
HSET demo:hash:lab:count f1 "A2"
HLEN demo:hash:lab:count
HSETNX demo:hash:lab:count f3 "C"
HLEN demo:hash:lab:count
```

**Expected:** `HLEN` outputs `2`, `2`, then `3`. Updating an existing field only changes its value; adding a new field increases the count.

### Lab 5: Wrong Key Type

```redis
SET demo:hash:lab:wrong "plain-text"
TYPE demo:hash:lab:wrong
HEXISTS demo:hash:lab:wrong f1
```

**Expected:** `TYPE` returns `string`; `HEXISTS` reports `WRONGTYPE`. Explain why a type error differs from returning `0`.

### Lab 6: TTL When All Fields Are Deleted

```redis
DEL demo:hash:lab:ttl
HSETNX demo:hash:lab:ttl onlyField "value"
EXPIRE demo:hash:lab:ttl 300
TTL demo:hash:lab:ttl
HDEL demo:hash:lab:ttl onlyField
TTL demo:hash:lab:ttl
HSETNX demo:hash:lab:ttl onlyField "new"
TTL demo:hash:lab:ttl
```

**Expected:** first `TTL` is a positive number near 300; after deleting the last field, `TTL` is `-2`; after recreating the Hash without setting a TTL, `TTL` is `-1`.

## 15. Design Exercise: Managing Order Metadata State

**Scenario:** An order service uses Redis Hash `prod:shop:order:o77:meta` with fields:

```text
createdBy    -> "checkout-service"
status       -> "pending"
channel      -> "web"
```

Requirements:

1. When the order is created, assign `createdBy` only on the first write; a retry worker must not overwrite it.
2. Before rendering a channel badge, the UI needs to know whether the `channel` field exists.
3. When deprecating the `channel` display feature, the application must delete only that field.
4. An observability tool wants to count the remaining fields.

**Command solution:**

```redis
HSET prod:shop:order:o77:meta status "pending" channel "web"
HSETNX prod:shop:order:o77:meta createdBy "checkout-service"
HSETNX prod:shop:order:o77:meta createdBy "retry-worker"
HEXISTS prod:shop:order:o77:meta channel
HDEL prod:shop:order:o77:meta channel
HLEN prod:shop:order:o77:meta
HGET prod:shop:order:o77:meta createdBy
```

If the key initially did not exist, `HSET` adds two fields, the first `HSETNX` adds one field, and the second `HSETNX` returns `0` while keeping `checkout-service`. `HEXISTS channel` before deletion returns `1`; `HDEL` removes one field; final `HLEN` is `2`.

**Follow-up question:** If `status` should only transition from `pending` to `confirmed`, should `HSETNX` be used? **No**, because field `status` already exists. This is a *value-based compare-and-set* problem requiring a transaction/script or an appropriate conditional update mechanism. `HSETNX` only checks field absence, not field content.

## 16. Self-Check Before Production Use

1. **Scope:** is the code operating on a Hash field or the whole Redis key? Choose `HDEL` or `DEL` intentionally.
2. **Return values:** does the application distinguish `1`/`0` from `HSETNX`, `HEXISTS`, deleted count from `HDEL`, and field count from `HLEN`?
3. **Edge cases:** are missing key, missing field, empty-string field value, and wrong key type handled?
4. **Atomicity:** can the write condition be satisfied with a single `HSETNX`? If multiple steps are involved, is proper concurrency protection in place?
5. **TTL:** does a newly created Hash need a TTL? If the last field is deleted and the Hash is later recreated, is expiration re-applied?
6. **Data model:** does counting fields with `HLEN` accurately match the business concept of "entity count"?
7. **Performance:** is the Hash growing too large or concentrating too much traffic on one key? Is `HGETALL` being called unintentionally?
8. **Security:** do keys/fields contain sensitive data, tenant IDs, or access rules that must be enforced at the application layer?

`HSETNX` initializes a field **once** without overwriting, `HEXISTS` answers **whether a field exists**, `HDEL` removes **exactly the specified fields**, and `HLEN` counts **the fields**. Mastering each command's scope, return values, and single-operation atomicity limits helps you use Redis Hashes effectively in caching, business state, and Java services.
