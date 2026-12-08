# Distinguishing a Missing Field from a Missing Key in Redis Hash

## 1. Why Must We Distinguish Two Kinds of "Not Found"?

Redis is a key–value data system offering String, Hash, Set, Sorted Set, and Streams structures along with TTL, persistence, replication, and clustering mechanisms. In module `DATABASE_ENGINE_KEY_VALUE_REDIS`, when modeling a business object with a **Redis Hash**, you must clearly understand two levels of identity:

- **Redis key**: the key name in the keyspace, e.g., `customer:42:profile`.
- **Hash field**: the field name inside that Hash, e.g., `nickname`, `email`, or `status`.

If you call `HGET customer:42:profile nickname` and receive a null reply, there are at least **two possibilities**: the key `customer:42:profile` does not exist yet, or the key exists as a Hash but does not contain the `nickname` field. Those two possibilities can carry different business meanings: "customer profile has not been created yet" differs from "profile exists, but the user has not entered a nickname."

A third scenario is also very important: field `nickname` **exists** but holds an empty string `""`. This case is neither null nor a missing field. If Java code uses `isEmpty()` to infer "field does not exist," it can overwrite valid data or trigger unnecessary cache misses.

This lesson helps you:

1. Predict the replies of `HGET`, `HEXISTS`, `EXISTS`, `TYPE`, `HLEN`, `HMGET`, and `HGETALL`.
2. Distinguish **missing key**, **Hash exists with missing field**, **field exists holding an empty String**, and **key holding a non-Hash type**.
3. Map RESP null, empty bulk string, and empty collection replies into Java/Lettuce.
4. Understand state transitions when `HSET`, `HDEL`, `DEL`, or TTL causes data to vanish.
5. Know when combining multiple commands suffices for approximate inspection versus when an atomic operation is needed.

## 2. Data Model: One Hash Stored Under One Redis Key

Consider a customer object described as follows:

```text
Redis key: customer:42:profile         TYPE = hash
          |
          +-- field "name"     -> "Nguyễn An"
          +-- field "email"    -> "an@example.test"
          +-- field "nickname" -> ""                  (0 bytes)

Redis key: customer:43:profile         <does not exist>
```

The fields `name`, `email`, and `nickname` are **not** three independent Redis keys. `EXISTS customer:42:profile` checks only the presence of **the entire Hash key**. To inspect an individual field inside it, you must use `HEXISTS customer:42:profile nickname`, or inspect the result of `HGET` under the right conditions.

| Layer | Question | Appropriate command | Example result |
|---|---|---|---|
| Keyspace | Does key `customer:42:profile` exist? | `EXISTS customer:42:profile` | `1` if present, `0` if absent |
| Key type | Is the existing key a Hash or another type? | `TYPE customer:42:profile` | `hash`, `none`, `string`… |
| Hash | How many fields does the Hash have? | `HLEN customer:42:profile` | `3` in the example above |
| Field | Does the Hash have field `nickname`? | `HEXISTS customer:42:profile nickname` | `1` even though nickname is empty |
| Field value | What is the value of `nickname`? | `HGET customer:42:profile nickname` | Empty String `""` |

A Redis Hash is a structure mapping **field → value**; both field names and values are byte strings, not necessarily a schema-enforced JSON object. Colons in key names are merely a naming convention. Keys and fields must follow a consistent schema so Java services do not accidentally reuse the same key for two different Redis types.

## 3. Four States to Recognize

### 3.1. Comparing Behavior Across States

Suppose we always query field `nickname`:

| Initial state | `TYPE h` | `EXISTS h` | `HGET h nickname` | `HEXISTS h nickname` |
|---|---|---|---|---|
| **A. Key h does not exist** | `none` | `0` | Null reply | `0` |
| **B. Key h is a Hash, missing nickname** | `hash` | `1` | Null reply | `0` |
| **C. Key h is a Hash, nickname = `""`** | `hash` | `1` | Empty bulk string `""` | `1` |
| **D. Key h is String/List/Set, not Hash** | `string`/`list`/… | `1` | `WRONGTYPE` error | `WRONGTYPE` error |

Direct conclusion:

- **`HGET` alone cannot distinguish A from B.** Both return null because there is no value at pair `(h, nickname)`.
- **`HEXISTS` alone also cannot distinguish A from B.** Both return `0`.
- To distinguish them, you need to know **whether the key exists** using `EXISTS` or `TYPE`, combined with field-level information.
- If `HGET` returns String `""`, the field **truly exists and contains an empty value** at the moment the command is processed.
- If the key holds a data type other than Hash, Hash commands do not silently treat it as an empty Hash; they normally return a `WRONGTYPE` error.

### 3.2. Creating Three Hands-On Scenarios

In a Redis lab, run the following commands. The `lesson:hash:` prefix avoids touching real data:

```bash
redis-cli DEL lesson:hash:missing lesson:hash:no-nickname lesson:hash:empty-nickname

# B: key is a Hash, but does not yet have field nickname
redis-cli HSET lesson:hash:no-nickname name "An"

# C: key is a Hash, field nickname exists as an empty String
redis-cli HSET lesson:hash:empty-nickname nickname ""
```

Verify:

```bash
redis-cli --no-raw HGET lesson:hash:missing nickname
redis-cli --no-raw HGET lesson:hash:no-nickname nickname
redis-cli --no-raw HGET lesson:hash:empty-nickname nickname

redis-cli HEXISTS lesson:hash:missing nickname
redis-cli HEXISTS lesson:hash:no-nickname nickname
redis-cli HEXISTS lesson:hash:empty-nickname nickname
```

Logical results in order:

| Command | Result | Interpretation |
|---|---|---|
| `HGET ...:missing nickname` | Null / `(nil)` | Key missing |
| `HGET ...:no-nickname nickname` | Null / `(nil)` | Hash exists, field missing |
| `HGET ...:empty-nickname nickname` | `""` | Field exists, empty value |
| `HEXISTS ...:missing nickname` | `0` | No field |
| `HEXISTS ...:no-nickname nickname` | `0` | No field |
| `HEXISTS ...:empty-nickname nickname` | `1` | Field truly exists |

If using `redis-cli --raw`, both null and empty String can look like a blank line; formatted terminal output cannot replace understanding RESP types. For manual inspection, use `--no-raw` or a client that distinguishes reply types.

### 3.3. Checking at the Key Level

Continue with the keys just created:

```bash
redis-cli TYPE lesson:hash:missing
redis-cli TYPE lesson:hash:no-nickname
redis-cli TYPE lesson:hash:empty-nickname

redis-cli EXISTS lesson:hash:missing
redis-cli EXISTS lesson:hash:no-nickname
redis-cli EXISTS lesson:hash:empty-nickname
```

`TYPE` returns `none`, `hash`, `hash` respectively; `EXISTS` returns `0`, `1`, `1`. This confirms case A vs. B **at the time the inspection commands run**. Separate commands do not guarantee observing the same snapshot if concurrent clients modify or delete keys.

## 4. RESP: Null, Empty String, and the Literal String "null"

Redis transmits replies using the RESP protocol. In RESP2, the `HGET` reply when there is no value is a **null bulk string**; when the field exists with 0 bytes, it is an **empty bulk string**.

| Meaning | RESP2 on the wire | RESP3 | Java value with typical String codec |
|---|---|---|---|
| Field has no value to return | `$-1\r\n` | Null: `_\r\n` | `null` |
| Field has empty value | `$0\r\n\r\n` | Bulk string of length 0 | `""` |
| Field has literal value `null` | `$4\r\nnull\r\n` | Bulk string of length 4 | `"null"` |

In the table, `\r\n` represents the two CR and LF bytes, not four literal backslash/letter characters on the TCP connection. Redis String and Hash values can contain binary data, including null bytes `0x00`, so they must be decoded using **frame length**, not guessed from printable characters.

Example:

```bash
redis-cli HSET lesson:hash:no-nickname nickname null
redis-cli --no-raw HGET lesson:hash:no-nickname nickname
redis-cli HSTRLEN lesson:hash:no-nickname nickname
```

The `HGET` result is the literal string `"null"` and `HSTRLEN` is `4`. This is a **stored value**, completely distinct from a null reply when a field does not exist. If a value holds JSON text `null` and Java deserializes it into JSON null, that conversion happens in the application/serializer layer, not because Redis stored a special Hash null value.

**Note:** A Redis Hash field has no independent "null value" type in the sense of Java `null`. To represent "no value," an application must choose explicitly: delete the field with `HDEL`, use an empty String if that is valid, or store a schema-defined envelope/sentinel.

## 5. Do Not Infer Existence Only from Sizes or Collection Results

### 5.1. HLEN and HSTRLEN

```bash
redis-cli HLEN lesson:hash:missing
redis-cli HLEN lesson:hash:no-nickname
redis-cli HSTRLEN lesson:hash:missing nickname
redis-cli HSTRLEN lesson:hash:no-nickname nickname
redis-cli HSTRLEN lesson:hash:empty-nickname nickname
```

`HLEN` returns the number of fields in the Hash; for a non-existent key, the result is `0`. `HSTRLEN` returns the byte length of the field's value, returning `0` both when the key/field does not exist **and** when the field exists containing an empty String. Therefore:

- `HLEN h == 0` does not prove h is an existing empty Hash.
- `HSTRLEN h f == 0` does not prove field `f` exists.
- If h holds a non-Hash data type, these commands report `WRONGTYPE` rather than giving you 0 to treat as non-existence.

In Redis, standard Hash data operations do not preserve an empty Hash after the last field is removed. Thus, when every field is deleted with `HDEL`, **the Redis Hash key also disappears**. This is why you should not design business logic requiring "Hash present with exactly 0 fields" as a state maintained by ordinary Hash commands.

### 5.2. HGETALL Returns an Empty Collection in Multiple Scenarios

```bash
redis-cli --no-raw HGETALL lesson:hash:missing
redis-cli --no-raw HGETALL lesson:hash:no-nickname
```

For a non-existent Hash, `HGETALL` returns an **empty collection**, not a null String. In RESP2, the reply is an empty array; in RESP3, a Hash is normally represented as a Map type. For a Hash still containing `name` but missing `nickname`, `HGETALL` returns existing fields such as `name` and **omits** `nickname`.

In Java, if using a `Map<String,String>`:

```java
Map<String, String> fields = redis.hgetall("lesson:hash:no-nickname");

boolean hasNickname = fields.containsKey("nickname");
String nickname = fields.get("nickname");
```

`containsKey("nickname")` indicates whether the field appeared in the **Hash result**; `get("nickname") == null` may occur because the map lacks the field. However, an empty map returned by `HGETALL` is **not enough** to confirm whether the key exists or ever existed. To distinguish a missing key, you need key-level information at an appropriate point in time.

In addition, `HGETALL` has a cost scaling with the number of fields/values returned; for large Hashes, avoid calling it merely to check one field. Use `HGET`/`HEXISTS` when you only care about one field.

### 5.3. HMGET Preserves Positions Yet Still Blurs Two Levels of "Missing"

Suppose:

```redis
HSET lesson:hash:sample name "An" nickname ""
HMGET lesson:hash:sample name nickname email
HMGET lesson:hash:missing name nickname email
```

`HMGET` on an existing Hash returns an array in the exact order of requested fields, for example:

```text
["An", "", null]
```

If **the entire Hash key is absent**, each queried field slot is also null:

```text
[null, null, null]
```

Hence, an all-null array can mean either a missing Hash key **or** an existing Hash missing every field you just queried. `HMGET` does not attach a "key exists" flag. In particular, an `""` element must be preserved as a valid value inside the result list.

## 6. How Do HSET, HSETNX, HDEL, and DEL Change State?

### 6.1. HSET Creates the Key When Absent

```redis
DEL lesson:hash:lifecycle
HSET lesson:hash:lifecycle name "An"
TYPE lesson:hash:lifecycle
HEXISTS lesson:hash:lifecycle nickname
HSET lesson:hash:lifecycle nickname ""
HEXISTS lesson:hash:lifecycle nickname
HGET lesson:hash:lifecycle nickname
```

When the key is absent, `HSET` creates the Hash and writes the field. On an existing Hash, it adds fields or updates values. `HSET` returns the number of **newly added fields**, so when only existing fields are updated, the result can be `0` even though the value changed successfully. Never interpret `HSET` returning `0` as "command failed" or "key does not exist."

If an application needs to set a value **only when the field is absent**, it can use `HSETNX`:

```redis
HSETNX lesson:hash:lifecycle nickname "NewName"
HGET lesson:hash:lifecycle nickname
HSETNX lesson:hash:lifecycle preferred_language "vi"
```

`HSETNX ... nickname` returns `0` because the field already exists **even with an empty value**. `HSETNX ... preferred_language` returns `1` because the field did not exist. On a completely missing key, `HSETNX` can create the Hash key and the new field. The NX condition applies to the **field**, unlike `SET key value NX` which checks presence of the Redis key.

### 6.2. HDEL Deletes Fields, DEL Deletes the Entire Hash

```redis
HSET lesson:hash:lifecycle name "An" nickname ""
HDEL lesson:hash:lifecycle nickname
EXISTS lesson:hash:lifecycle
TYPE lesson:hash:lifecycle
HEXISTS lesson:hash:lifecycle nickname
HDEL lesson:hash:lifecycle name
EXISTS lesson:hash:lifecycle
TYPE lesson:hash:lifecycle
```

After deleting `nickname`, the Hash still exists because `name` remains; `EXISTS` returns `1` and `TYPE` returns `hash`. Once `name` is also deleted (assuming no other fields remain), the Hash key disappears; `EXISTS` returns `0` and `TYPE` returns `none`.

`HDEL h missingField` returns `0` if the field is absent; this **does not distinguish** between h missing and h existing without that field. `DEL h`, by contrast, deletes the entire Redis key including all fields and returns the count of deleted keys (typically 1 or 0 when passing one key). The two commands have different scopes of impact.

### 6.3. WRONGTYPE Error Is Also a Distinct Signal

```bash
redis-cli SET lesson:hash:wrongtype "just a string"
redis-cli TYPE lesson:hash:wrongtype
redis-cli HGET lesson:hash:wrongtype nickname
redis-cli HEXISTS lesson:hash:wrongtype nickname
```

`TYPE` returns `string`; both `HGET` and `HEXISTS` report `WRONGTYPE`. Java code must separate this case from a cache miss or an "empty field." Catching all exceptions and returning `null` can mask schema bugs, permission errors, or network failures.

## 7. TTL: Key Expiration and Field Expiration

TTL is a major reason an existing Hash can disappear before the application reads it. Traditional Redis supports TTL **at the key level**, for example:

```redis
HSET lesson:hash:ttl nickname "An" email "an@example.test"
EXPIRE lesson:hash:ttl 60
TTL lesson:hash:ttl
HGET lesson:hash:ttl nickname
```

When the key's TTL expires, the entire Hash and all its inner fields are gone. `HGET` then returns null just as if the key had never been created. Meaning of `TTL h`:

| `TTL h` | Meaning at command time |
|---|---|
| `-2` | Key does not exist |
| `-1` | Key exists and has no key-level expiration |
| Non-negative integer | Key has a TTL in seconds; `0` may mean less than one second remains |

Standard Hash updates such as `HSET` do not implicitly remove the **key-level** TTL of an existing Hash. However, once a key expires and is recreated via `HSET`, it is a new key and does not automatically inherit the old TTL. When caching Hashes, establish explicit rules for setting or refreshing lifetimes.

**Version-dependent Hash field expiration:** since Redis 7.4, Redis added per-Hash-field expiration commands such as `HEXPIRE` and `HTTL`. When this feature is used, a single field can disappear **while other fields in the Hash remain**, so `HGET` can transition from returning a value to returning null even while `EXISTS h` is still `1`. Command availability, expiry update behavior, and permissions on managed services must be verified against the actual server version.

Do not use `TTL key` to conclude how much lifetime a specific field has left if the system uses field-level expiration. On supported Redis versions, `HTTL key FIELDS 1 fieldName` is the right command to check field-level TTL. When both TTL levels are in play, account for both: the key can expire before a field, or a field can expire while the Hash still exists.

## 8. Concurrency Issue: Distinguishing with Two Commands Is Not Atomic

A common debugging flow is:

```text
HGET h field
  ├── returns String -> field exists
  └── null
        └── EXISTS h
               ├── 0 -> key does not exist
               └── 1 -> key exists, field does not exist
```

This classification is **useful for point-in-time observation**, yet when other clients write or delete concurrently, `HGET` and `EXISTS` may reflect **two different states**.

### 8.1. Race Condition from Key Deletion

```text
Time            Client A                              Client B
t1             HGET h nickname -> null
t2                                                   DEL h
t3             EXISTS h -> 0
```

Client A may conclude "key missing." Yet at t1, h might still have been a Hash containing field `name` and lacking `nickname`; only at t2 was the whole key deleted. Classification across two commands is not a single-point-in-time snapshot.

### 8.2. Race Condition from Field Added After HGET

```text
Time            Client A                              Client B
t1             HGET h nickname -> null
t2                                                   HSET h nickname "Ann"
t3             EXISTS h -> 1
```

Client A may conclude "Hash exists but nickname is missing," whereas at t3 the field already exists. This is why `HGET` + `EXISTS` is insufficient to implement a business rule like "if field is missing, create a value" under concurrent writers.

### 8.3. When a Consistent Snapshot Is Needed: Lua Script

When you need to **classify and read the value from the same Redis state**, you can run a short single-key script. For example, a script returning an array of **status code and value**:

- `0`: key does not exist.
- `1`: key is a Hash, but requested field is missing.
- `2`: field exists; second element is the String value, including `""`.
- If key exists and is not a Hash: return `WRONGTYPE` error.

```lua
-- KEYS[1] = Hash Redis key
-- ARGV[1] = field name to read
local kind = redis.call('TYPE', KEYS[1]).ok

if kind == 'none' then
    return {0, ''}
end

if kind ~= 'hash' then
    return redis.error_reply('WRONGTYPE expected a hash')
end

local value = redis.call('HGET', KEYS[1], ARGV[1])
if value == false then
    return {1, ''}
end

return {2, value}
```

One-line example run for quick testing:

```bash
redis-cli EVAL "local t=redis.call('TYPE',KEYS[1]).ok; if t=='none' then return {0,''} end; if t~='hash' then return redis.error_reply('WRONGTYPE expected a hash') end; local v=redis.call('HGET',KEYS[1],ARGV[1]); if v==false then return {1,''} end; return {2,v}" 1 lesson:hash:no-nickname nickname
```

In default Redis Lua, a null bulk reply from `HGET` is represented as `false` in Lua. **An empty string is still a String**, and in Lua an empty string is truthy, so comparing against `false` preserves the required boundary. The script runs synchronously on a single Redis server, so no other commands interleave between `TYPE` and `HGET`. Avoid long scripts or scanning large Hashes inside Lua, as scripts can block processing for other commands.

**Keep in mind:** the script result reflects the state **at the moment the script runs**, and does not guarantee the field remains present after the script returns. If the business requirement is "write the field only when missing," prefer the atomic command `HSETNX`. If complex checks followed by multi-field mutations are needed, place both condition and update inside a script/Redis Function, or use optimistic transactions with `WATCH`/`MULTI`/`EXEC` and bounded retries. Single-key scripts fit Redis Cluster hash-slot constraints better.

## 9. Java Client: Preserving Null and Empty String Semantics

### 9.1. What Does Lettuce Return for HGET and HEXISTS?

With Lettuce using a String codec and `RedisCommands<String, String> redis`:

| Redis | Common Java result | How to handle |
|---|---|---|
| `HGET h f` when field or Hash is absent | `null` | Not enough information to distinguish the two cases |
| `HGET h f` when value is empty | `""` | Valid String value |
| `HGET h f` when value is literal "null" | `"null"` | 4-character String |
| `HEXISTS h f` when field exists | `Boolean.TRUE` | Field exists |
| `HEXISTS h f` when field or key is missing | `Boolean.FALSE` | Does not distinguish the two cases |
| `EXISTS h` when key exists | `1L` (single-key query) | Key exists; not yet confirmed to be a Hash |
| `TYPE h` when key is missing | `"none"` | No key at query time |
| `HGET` on a non-Hash key | Redis exception | Handle schema error separately from missing field |

### 9.2. Direct Lettuce Example

This example requires a compatible Lettuce dependency and a lab Redis instance running on `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisHashMissingDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String missingKey = "lesson:java:hash:missing";
            String hashKey = "lesson:java:hash:profile";

            redis.del(missingKey, hashKey);
            redis.hset(hashKey, "name", "An");       // Hash exists, nickname missing

            String fromMissingHash = redis.hget(missingKey, "nickname");
            String fromMissingField = redis.hget(hashKey, "nickname");

            System.out.println(fromMissingHash == null);  // true
            System.out.println(fromMissingField == null); // true
            System.out.println(redis.exists(missingKey)); // 0
            System.out.println(redis.exists(hashKey));    // 1

            redis.hset(hashKey, "nickname", "");
            String emptyNickname = redis.hget(hashKey, "nickname");
            System.out.println(emptyNickname != null
                               && emptyNickname.isEmpty()); // true
            System.out.println(redis.hexists(hashKey, "nickname")); // true
        } finally {
            client.shutdown();
        }
    }
}
```

The example uses only keys in the `lesson:java:` namespace and does not touch production data. In real systems, connections must include ACL/TLS and appropriate timeout/retry policies; a Redis exception must never be turned into `null`, which makes infrastructure failures look like missing data.

### 9.3. Designing an Explicit Result Type for the Business Layer

If an API must distinguish missing key, missing field, and present field, model the states explicitly:

```java
enum HashLookupStatus {
    HASH_MISSING,
    FIELD_MISSING,
    FOUND
}

record HashLookup(HashLookupStatus status, String value) {}

static HashLookup lookupForInspection(
        RedisCommands<String, String> redis,
        String hashKey,
        String field) {
    String value = redis.hget(hashKey, field);
    if (value != null) {
        return new HashLookup(HashLookupStatus.FOUND, value);
    }
    if (redis.exists(hashKey) == 0L) {
        return new HashLookup(HashLookupStatus.HASH_MISSING, null);
    }
    return new HashLookup(HashLookupStatus.FIELD_MISSING, null);
}
```

The method above **only illustrates classification for observation**: it does not guarantee an atomic capture between `HGET` and `EXISTS`. It also assumes the namespace contains only Hashes. If a key was created as a String/List, `HGET` will throw an exception; handle that according to your application schema. When classification drives authorization, inventory updates, or other consistency-critical logic, use the script from Section 8.3 or an appropriate transaction workflow.

### 9.4. When Using Map or Optional

Java `Map.get(field)` returns `null` when the key is absent; `Map.containsKey(field)` checks whether the field is in the map. An empty Redis Hash value is decoded by the String codec as `""` and must be kept intact:

```java
var profile = redis.hgetall("lesson:java:hash:profile");
boolean nicknamePresent = profile.containsKey("nickname");
String nickname = profile.get("nickname");
```

`Optional.ofNullable(redis.hget(h, f))` can represent "no value returned" as `Optional.empty()` and a field holding `""` as `Optional.of("")`. However, **`Optional` alone does not distinguish** a missing key from a missing field because `HGET` already collapses those two states.

Do not write `value == null || value.isBlank()` if an empty string or whitespace is a valid business value. `isBlank()` inspects text content, **not** whether the key or field exists in Redis.

## 10. Real-World Usage: User Profiles, Caching, and Schemas

### 10.1. Defining the Three States in the Domain

An API serving user profiles can encounter:

| Redis state | Example domain meaning | Potentially suitable response |
|---|---|---|
| Hash `user:42:profile` absent | Profile not created yet or full profile cache miss | Load full profile from primary data source if cache design requires |
| Hash present, field `nickname` missing | Profile exists without nickname set, or cache loaded only partially | Return unset-field state; apply schema-defined fallback |
| Field `nickname` exists and equals `""` | User intentionally left nickname blank | Return empty string; do not reload from DB |
| Field `nickname` holds `"null"` | Literal data or serialized JSON text | Decode per schema; do not assume Hash field is absent |
| Key is a String instead of a Hash | Schema/key-namespace collision bug | Record operational error; do not silently report "no profile" |

These are **explicit business conventions that must be documented**, not something Redis automatically knows about "uncreated profiles" or "blank nicknames." When Redis serves only as a cache, eviction or TTL expiration also produces missing-key states; never equate "key absent in Redis" with "record absent in the source database."

### 10.2. HSETNX Is Better Than HGET Followed by HSET for Default Initialization

Suppose multiple Java services concurrently want to set a default nickname `Guest` without overwriting a user-supplied nickname. Unsafe way:

```text
HGET user:42:profile nickname -> null
... another client just ran HSET nickname "An" ...
HSET user:42:profile nickname "Guest"
```

The last write overwrites the newer value. Replace with a single command:

```redis
HSETNX user:42:profile nickname "Guest"
```

Redis checks and adds the field in **one atomic command**. If the field already exists—even with an empty value—the command does not overwrite and returns `0`. If the field does not exist yet, it sets the value and returns `1`. When the key was initially absent, the Hash can be created with that default field; therefore, if business rules strictly forbid creating a Hash when no profile exists yet, add a **key-already-exists** condition inside a purpose-built script/transaction.

### 10.3. Avoid Oversized Hashes and Full-Data Checks

For per-user profiles, a key like `user:{id}:profile` is generally easier to manage than a global `all-users` Hash with millions of fields. Still, the choice depends on access patterns, data volume, and Redis Cluster. Use `HGET`/`HMGET` for needed fields; do not call `HGETALL` on every request when a Hash can grow large.

Hash keys can be distributed across slots in Redis Cluster; if multiple keys need atomic operations together, consider hash tags and cross-slot restrictions. A single Hash key resides on a single primary; adding nodes does not automatically split one huge Hash across multiple primaries.

### 10.4. Representing "Profile Created, No Details Yet"

Because Redis does not keep an empty Hash under normal operations, if the domain needs to record "profile created" even before any business fields exist, an explicit marker field can be used:

```redis
HSET user:42:profile _initialized "1"
```

Then the Hash has at least one field, allowing it to exist while `nickname` is absent. However, a marker is still data: you must define its schema, TTL, update permissions, and deletion rules; do not keep markers arbitrarily just to avoid modeling the domain properly. Another option is storing profile existence in the primary database and treating the Redis Hash purely as an evictable cache.

## 11. Diagnosing Common Failures

| Symptom | Possible cause | How to check |
|---|---|---|
| `HGET` returns null; unclear if key or field is missing | Both return null | `TYPE`/`EXISTS` to inspect; script if an atomic snapshot is needed |
| `HEXISTS` returns 0 while `EXISTS` returns 1 | Hash exists without field; or key changed between commands | Check `TYPE` and consider race conditions |
| `HSTRLEN` returns 0 | Empty field **or** missing field/key | `HGET` or `HEXISTS` to distinguish at execution time |
| `HGETALL` returns an empty map | Key missing, no fields returned | Use `TYPE`; note empty Hashes do not persist normally |
| `HSET` returns 0 | Existing field updated, no new field added | Re-read value if needed; do not treat 0 as error |
| `HSETNX` returns 0 | Field already exists, even with value `""` | `HEXISTS`/`HGET` to inspect state |
| `HDEL` last field makes `EXISTS` return 0 | Redis deletes the Hash key when no fields remain | Review schema lifecycle; consider a marker if domain needs it |
| `WRONGTYPE` | Key is used for String/List/Set elsewhere | `TYPE` and key namespace inspection |
| Field disappears even though key remains | Field was deleted via `HDEL`, mutated by another client, or expired by field TTL on supported Redis | Check write permissions, audit logs, field expiration settings |
| Java repeatedly queries DB despite empty nickname | Code treats `""` as missing | Check for null rather than `isEmpty()`/`isBlank()` |
| Intermittent misclassification of missing key vs. field | `HGET` and `EXISTS` did not run on the same snapshot | Use a script/transaction when point-in-time accuracy is required |

Observation helper commands:

```bash
redis-cli TYPE user:42:profile
redis-cli EXISTS user:42:profile
redis-cli HEXISTS user:42:profile nickname
redis-cli --no-raw HGET user:42:profile nickname
redis-cli HLEN user:42:profile
redis-cli TTL user:42:profile
```

Do not rely on text logs saying `"null"` or blank lines from `redis-cli --raw` to draw conclusions. Check the **reply type** and originating command; network, ACL, timeout, or `WRONGTYPE` errors must be separated from missing key/field states.

## 12. Practice Exercises with Guided Solutions

### Exercise 1 — Identify Three States

```redis
DEL lab:hash:a lab:hash:b lab:hash:c
HSET lab:hash:b name "Mai"
HSET lab:hash:c nickname ""
HGET lab:hash:a nickname
HGET lab:hash:b nickname
HGET lab:hash:c nickname
HEXISTS lab:hash:a nickname
HEXISTS lab:hash:b nickname
HEXISTS lab:hash:c nickname
```

**Task:** record the `HGET` and `HEXISTS` values, then use `TYPE`/`EXISTS` to distinguish the three cases.

**Guided answer:** a lacks the key so `HGET = null`, `HEXISTS = 0`, and `TYPE = none`; b has a Hash lacking the field so `HGET = null`, `HEXISTS = 0`, and `TYPE = hash`; c holds an empty value so `HGET = ""`, `HEXISTS = 1`, and `TYPE = hash`.

### Exercise 2 — Deleting the Last Field

```redis
HSET lab:hash:only nickname ""
EXISTS lab:hash:only
HDEL lab:hash:only nickname
EXISTS lab:hash:only
TYPE lab:hash:only
HLEN lab:hash:only
```

**Guided answer:** before `HDEL`, the key exists; after deleting the last field, the key disappears. `TYPE` returns `none` and `HLEN` returns `0`. Explain why `HLEN = 0` cannot be used as proof that an empty Hash exists.

### Exercise 3 — HSETNX with an Empty String

```redis
HSET lab:hash:nx nickname ""
HSETNX lab:hash:nx nickname "Guest"
HGET lab:hash:nx nickname
HSETNX lab:hash:nx status "new"
```

**Guided answer:** `HSETNX nickname` returns `0` and nickname remains `""`; `HSETNX status` returns `1`. Because the NX condition tests **field presence**, not string length.

### Exercise 4 — Reading Multiple Fields

```redis
HSET lab:hash:multi name "Linh" nickname ""
HMGET lab:hash:multi name nickname status
HMGET lab:hash:missing name nickname status
```

**Task:** explain the difference between `"Linh"`, `""`, and null, and why `HMGET` on a missing key returns multiple null elements without explaining each one. Analyze why calling `HGETALL` to resolve the ambiguity can be expensive for large Hashes.

### Exercise 5 — Avoiding Initialization Race Conditions

Two services concurrently process nickname data for the same user. Service A wants to set default `Guest` if nickname is absent; Service B receives the real name `Mai` from the user. Tasks:

1. Write an execution schedule using `HGET` then `HSET` where A overwrites the real name.
2. Convert A's operation to `HSETNX`.
3. State what differs if the whole Hash key does not exist yet and business rules **forbid automatically creating a new profile**.
4. Propose how to check key existence + missing field + write default inside **one atomic script**.

## 13. Self-Check Questions

1. Does `HGET h f` returning null prove Redis key `h` does not exist? Why or why not?
2. Does `HEXISTS h f` returning `0` distinguish a missing key from a missing field?
3. Which command tells you whether `h` is a Hash, a String, or a non-existent key?
4. Why does a field with empty String `""` still cause `HEXISTS h f` to return `1`?
5. How many common explanations exist when `HSTRLEN h f` equals `0`?
6. Does `HGETALL` on a missing key return an empty collection or a null bulk string?
7. Is `HMGET` returning multiple nulls enough to prove the Hash key is missing?
8. Does `HSET` returning `0` mean the write failed?
9. When the last field is deleted using `HDEL`, what happens to the Hash key?
10. At what level does `HSETNX h f v` check compared to `SET h v NX`?
11. How do Redis key TTL and Hash field TTL differ on versions supporting field expiration?
12. Why can `HGET` followed by `EXISTS` give a misleading conclusion under concurrent writers?
13. If Redis `HGET` returns null yet the Java layer returns the string `"null"`, which conversion steps should be inspected?
14. When should you use a Lua script instead of combining `TYPE` and `HGET` across two calls from Java?

## 14. Principles to Remember

| Question | Direct check | Limit to remember |
|---|---|---|
| Does the key exist? | `EXISTS h` or `TYPE h` | Result is valid only at command time; does not say which fields exist |
| Is the key a Hash? | `TYPE h` | Non-Hash keys trigger `WRONGTYPE` on Hash commands |
| Does the field exist? | `HEXISTS h f` | Returns `0` even when the key itself is missing |
| What is the field's value? | `HGET h f` | Null does not separate missing key from missing field |
| Does the field hold an empty String? | `HGET` returns `""`, or `HEXISTS = 1` and `HSTRLEN = 0` | Avoid splitting commands when an atomic snapshot is needed |
| How many fields are in the Hash? | `HLEN h` | Equals `0` on a missing key; does not prove an empty Hash exists |
| Safely set a default field? | `HSETNX h f value` | Can create the Hash itself if the key was initially missing |
| Classify key and field in the same state? | Short single-key Lua script / Redis Function | Does not guarantee state remains unchanged after returning |

**Conclusion:** `HGET` and `HEXISTS` return the same "field not found" signal whether **the Hash key is missing** or **the field is missing inside an existing Hash**. To understand the full state, observe the key level as well; to make correct business decisions under concurrency, use atomic primitives or a multi-operation mechanism with appropriate consistency guarantees. Maintain a strict boundary between **null reply**, **empty String**, **literal `"null"` value**, and **protocol/type errors** when programming Redis in Java.

### References

- [Redis HGET](https://redis.io/docs/latest/commands/hget/) — result when a field does not exist.
- [Redis HEXISTS](https://redis.io/docs/latest/commands/hexists/) — checking field presence.
- [Redis HSET](https://redis.io/docs/latest/commands/hset/) and [HSETNX](https://redis.io/docs/latest/commands/hsetnx/) — writing and conditional field creation.
- [Redis HDEL](https://redis.io/docs/latest/commands/hdel/) — deleting fields, including the last-field case.
- [Redis HGETALL](https://redis.io/docs/latest/commands/hgetall/) and [HMGET](https://redis.io/docs/latest/commands/hmget/) — collection and multi-field replies.
- [Redis HLEN](https://redis.io/docs/latest/commands/hlen/), [HSTRLEN](https://redis.io/docs/latest/commands/hstrlen/), [TYPE](https://redis.io/docs/latest/commands/type/), and [EXISTS](https://redis.io/docs/latest/commands/exists/).
- [Redis HEXPIRE](https://redis.io/docs/latest/commands/hexpire/) and [HTTL](https://redis.io/docs/latest/commands/httl/) — reference when using per-field TTL on supported Redis versions.
