# Distinguishing Empty Strings, Null Values, and Nonexistent Keys in Redis

## 1. Why is this both a data and a protocol issue?

Redis stores key-value data and provides access commands over the RESP (*Redis Serialization Protocol*) protocol. When a Java application calls `GET`, the result can be an empty string `""` or a Java `null` value. These two results **do not have the same meaning**. At the same time, a null reply on the wire does not always mean the queried key does not exist: each command has its own convention for returning results.

This is foundational knowledge for the `DATABASE_ENGINE_KEY_VALUE_REDIS` module: working with Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, caches, transactions, and Java clients. Simply confusing an empty string with a nonexistent key can cause an application to discard valid data, overwrite cache entries, apply wrong default values, or mishandle conditional key creation.

After this lesson, you should be able to:

- Distinguish a **key existing with an empty string**, a **nonexistent key**, and a Redis **null reply**.
- Recognize a RESP2 null bulk string, RESP3 null, and an empty bulk string.
- Know how to inspect state using `GET`, `EXISTS`, `TYPE`, `TTL`, and Hash commands.
- Understand why null can be a **command result**, not necessarily a stored value.
- Map results accurately to Java/Lettuce and design caches that avoid race conditions.

## 2. Three concepts commonly mixed up

Consider the key `profile:42:nickname` and the command `GET profile:42:nickname`:

| Situation | Actual state in Redis | Reply from `GET` | Meaning |
|---|---|---|---|
| **Key exists, empty value** | String key exists, holding **0 bytes** | Empty bulk string | Data exists, and its valid content is an empty string |
| **Key does not exist** | Key is absent at the time of the read; may never have been created, was deleted, or expired | Null reply | No corresponding String value found |
| **Application wants to store "null"** | Redis String **has no dedicated null value** to store via `SET` | Depends on application encoding | Must decide whether to delete the key or store a different data convention |

The first two states differ directly on the server side:

```text
Key: profile:42:nickname
    |
    +-- Key exists ----> Type: string, length: 0 ----> GET returns "" string
    |
    +-- Key absent ----------------------------------> GET returns null reply
```

**Important principle:** Redis does not store a "null value" as a standalone String type. "Null" in RESP is typically a **signal that there is no matching result** returned by a command. A JSON null value (if using RedisJSON) or the character string `"null"` are different forms of data that must be considered separately.

### 2.1. An empty string is still real data

Example:

```redis
SET profile:42:nickname ""
GET profile:42:nickname
EXISTS profile:42:nickname
TYPE profile:42:nickname
STRLEN profile:42:nickname
```

Redis stores a **String of length 0**. `GET` returns an empty string, `EXISTS` returns `1`, `TYPE` returns `string`, and `STRLEN` returns `0`. An empty string can carry specific business meaning, such as a user explicitly clearing their nickname in a form while the cache record remains present.

Do not use a check like "does the value have any characters?" as a substitute for "does the key exist?". An empty String still occupies a key in Redis, can have a TTL configured, and is subject to eviction.

### 2.2. A nonexistent key is a keyspace state

A key may be absent because it was never created, was just `DEL`eted, exceeded its TTL, was evicted when Redis needed memory, or was affected by another operation. For `GET` at execution time, all of these causes can produce **the exact same null reply**.

```redis
DEL profile:42:nickname
GET profile:42:nickname
EXISTS profile:42:nickname
TYPE profile:42:nickname
```

After `DEL`, `GET` returns null, `EXISTS` returns `0`, and `TYPE` returns `none`. The `GET` reply itself **does not explain why** the key is absent, nor does it distinguish a key that never existed from one that just expired.

### 2.3. The literal "null" is not automatically Redis null

```redis
SET profile:42:nickname null
GET profile:42:nickname
STRLEN profile:42:nickname
```

Running `SET ... null` in `redis-cli` stores **four characters**: `n`, `u`, `l`, `l`. `GET` returns the string `"null"`, while `STRLEN` returns `4`. Only `SET key ""` stores an empty string, and `DEL key` puts the key back into a nonexistent state.

In Java libraries, passing `null` to `set(key, value)` is **not** the standard way to tell Redis to delete a key or store null: the client/codec may reject this argument. Call `DEL` when you want to delete a key, or agree on an explicit data format when business logic truly needs to store a "no value yet" state.

## 3. How does Redis represent empty strings and null in RESP?

RESP allows Redis to transmit result information over TCP in an explicitly typed format. For a String returned by `GET`, **data length** is the deciding factor: 0 bytes of data differs from a null reply.

### 3.1. RESP2: null bulk string vs. empty bulk string

In the following examples, the character sequence `\r\n` represents the two line-ending bytes **CR LF** on the wire; the backslashes are written for readability:

| Case | RESP2 representation | Interpretation |
|---|---|---|
| `GET` returns String `"abc"` | `$3\r\nabc\r\n` | Bulk string of 3 bytes |
| `GET` returns empty String `""` | `$0\r\n\r\n` | Bulk string with **length 0** |
| `GET` returns no value | `$-1\r\n` | **Null bulk string**, containing no data |

The reply frames, with control characters represented as escape sequences:

```text
String "abc":
$3\r\nabc\r\n

String "":
$0\r\n\r\n

No value:
$-1\r\n
```

Here, `$` is the bulk string marker in RESP2; `3` or `0` is the byte count of data that follows, while `-1` is the null indicator. `$0` and `$-1` must not be treated as the same state. Redis Strings can hold binary data, including CR/LF or zero bytes; length is declared by the protocol and must not be inferred by splitting strings at newline characters inside the payload.

### 3.2. RESP3: null is a dedicated reply type

RESP3 (supported since Redis 6) adds an independent **Null** type, denoted as:

```text
No value:
_\r\n

An empty string is still:
$0\r\n\r\n
```

In the `GET` example on a missing String, a client using RESP3 receives a Null reply. An existing yet empty String can still be represented as a 0-length bulk string. RESP3 also has Map, Set, Boolean, and other types, so **the type of the entire reply** must be decoded according to the protocol and command rather than forcing everything into text.

You can request RESP3 with `HELLO 3` on a supporting connection, or use the `-3` option of `redis-cli`:

```bash
redis-cli -3 --no-raw GET profile:42:nickname
```

The protocol a client uses can be RESP2 or RESP3 depending on Redis server capabilities, client library, and connection configuration. The null/empty distinction **must still be preserved** after the client decodes the reply.

### 3.3. Null array, empty array, and empty collection are a different matter

In RESP2, a **null array** is represented as `*-1\r\n`, distinct from an **empty array** `*0\r\n`. Similarly, in RESP3, an empty collection type differs from Null. This affects commands that return lists or collections:

- `LRANGE key 0 -1` on a nonexistent list typically returns an **empty array**, not a null bulk string.
- `HGETALL key` on a nonexistent hash returns an **empty collection result** (array in RESP2, map in RESP3), which is not the same as `HGET` returning null.
- `BLPOP key timeout` timing out without popping an element can return a **null reply**; this reflects that no element was popped before the deadline, rather than uniquely identifying key state or historical cause.

Therefore, before decoding, you always need to know **which command is being called and which reply type it defines**.

## 4. Practicing with redis-cli: seeing the difference

The examples below use keys prefixed with `lesson:empty-null:` so they do not mix with application data. Only practice on a Redis instance intended for learning:

```bash
redis-cli DEL lesson:empty-null:empty lesson:empty-null:missing lesson:empty-null:literal
redis-cli SET lesson:empty-null:empty ""
redis-cli SET lesson:empty-null:literal null

redis-cli --no-raw GET lesson:empty-null:empty
redis-cli --no-raw GET lesson:empty-null:missing
redis-cli --no-raw GET lesson:empty-null:literal

redis-cli EXISTS lesson:empty-null:empty
redis-cli EXISTS lesson:empty-null:missing
redis-cli STRLEN lesson:empty-null:empty
redis-cli STRLEN lesson:empty-null:missing
redis-cli TYPE lesson:empty-null:empty
redis-cli TYPE lesson:empty-null:missing
```

Expected logical results:

| Query | Result | Conclusion |
|---|---|---|
| `GET ...:empty` | Empty string `""` | Key exists, value is 0 bytes long |
| `GET ...:missing` | `(nil)` in CLI interface | No String value returned |
| `GET ...:literal` | `"null"` | Four-character string |
| `EXISTS ...:empty` / `EXISTS ...:missing` | `1` / `0` | Only checks key presence |
| `STRLEN ...:empty` / `STRLEN ...:missing` | `0` / `0` | **Same result**, cannot distinguish keys |
| `TYPE ...:empty` / `TYPE ...:missing` | `string` / `none` | Distinguishes a real key's type from no key |

Depending on display mode and `redis-cli` version, quotes and printed symbols may vary. `--raw` mode is optimized for output piping but can make both an empty string and nil **hard to see visually** (for instance, both looking like blank lines). When exact analysis is needed, prefer a RESP-aware client or use `--no-raw`, rather than inferring solely from how many characters the terminal prints.

**Intentional contrast:**

```bash
redis-cli SET lesson:empty-null:empty "not-empty" NX
redis-cli --no-raw GET lesson:empty-null:empty
redis-cli EXISTS lesson:empty-null:empty
```

Because the key `...:empty` **already exists despite having an empty value**, `SET ... NX` does not overwrite it. `SET ... NX` when the condition fails returns null (unless using options that alter the return type), yet `EXISTS` is still `1`. This is a clear example that **a null reply does not automatically mean the target key does not exist**: with `SET NX`, null instead indicates the "write only if key does not exist" condition was not met.

## 5. Interpreting results by each command's semantics

There cannot be a universal "seeing null means the key does not exist" rule across all Redis commands. Different command groups return results differently.

| Command / operation | When target data is absent | When present with empty String/field | Notes |
|---|---|---|---|
| `GET k` | Null reply if String key does not exist | Returns `""` | If `k` is a non-String data type, returns a `WRONGTYPE` error |
| `MGET k1 k2 ...` | A null element at the missing key's index | Corresponding `""` element | **Non-String keys also yield a null element**, so you cannot infer absence |
| `EXISTS k` | Number `0` | Number `1` | Checks presence only, not empty content |
| `TYPE k` | `none` | `string` | Can return `hash`, `list`, etc. for other types |
| `STRLEN k` | Number `0` | Number `0` | Insufficient to check existence |
| `HGET h field` | Null if hash/field does not exist | `""` if field stores an empty string | Does not distinguish missing hash from missing field from `HGET` alone |
| `HEXISTS h field` | Number `0` | Number `1` | Checks field; missing hash also returns `0` |
| `ZSCORE z member` | Null if member does not exist | Empty string not applicable in String-value sense | Score is a number represented via command result |
| `SISMEMBER s member` | Number `0` if member is absent | Not applicable | Does not return null when member is absent |
| `SET k v NX` | If key absent: writes and returns `OK` | If key exists: does not write and returns null | Null is the **result of a failed condition**, not a `GET` result |

### 5.1. A surprise with MGET

Given these keys:

```redis
SET lesson:multi:empty ""
LPUSH lesson:multi:list "a"
MGET lesson:multi:empty lesson:multi:missing lesson:multi:list
```

`MGET` returns a three-element array: empty string, null, and null. The third element is null because `lesson:multi:list` is a **List**, not a String. Redis specifies that `MGET` returns null for missing keys **or** keys of a non-String type, instead of failing the entire command like `GET` on a List.

Therefore, if using `MGET` in a cache, standardize key schemas and namespaces, and inspect key types when debugging unexpected results. Do not just count null elements and assert that is the number of nonexistent keys.

### 5.2. Hash: missing field and missing hash give the same HGET result

```bash
redis-cli DEL lesson:user:42
redis-cli HGET lesson:user:42 nickname

redis-cli HSET lesson:user:42 nickname ""
redis-cli --no-raw HGET lesson:user:42 nickname
redis-cli HEXISTS lesson:user:42 nickname

redis-cli HDEL lesson:user:42 nickname
redis-cli HGET lesson:user:42 nickname
redis-cli HEXISTS lesson:user:42 nickname
```

When `nickname` stores an empty string, `HGET` returns `""` and `HEXISTS` returns `1`. When the field is gone, `HGET` returns null and `HEXISTS` returns `0`. Redis can delete the hash key altogether when its last field is removed, since empty container structures generally do not exist as standalone hashes in the standard data model.

If you need to distinguish "hash exists but field is missing" from "entire hash is missing," check the key's state as well (such as `EXISTS` or `TYPE`) **at an appropriate point**, and understand that multiple separate commands do not form an atomic snapshot.

### 5.3. Empty collection is not null

For example, `HGETALL lesson:user:missing` returns an empty collection/map; `SMEMBERS lesson:set:missing` normally returns an empty result set. In the Redis data model, empty container keys are typically not retained after their last element is removed. An empty collection result only describes the query outcome, **not an empty string stored at that key**.

## 6. TTL, expiration, and changes between reads

The state of "whether a key exists" is always tied to the **exact moment the command executes**. A key could have existed one millisecond ago and expired by the time the client calls `GET`.

With a String key:

```bash
redis-cli SET lesson:ttl:empty ""
redis-cli TTL lesson:ttl:empty
redis-cli EXPIRE lesson:ttl:empty 60
redis-cli TTL lesson:ttl:empty
redis-cli PTTL lesson:ttl:empty
redis-cli DEL lesson:ttl:empty
redis-cli TTL lesson:ttl:empty
```

| Result of `TTL k` / `PTTL k` | Meaning |
|---|---|
| `-2` | Key does not exist at query time |
| `-1` | Key exists without an expiration time |
| `0` or positive integer | Key has a TTL; remaining time at the command's resolution (seconds for `TTL`, milliseconds for `PTTL`) |

`TTL` can return `0` when less than one second remains; that is **not** an indicator that the key is already gone. A key holding an empty string can also have a TTL. Upon expiration, `GET` returns null just like for a key that never existed. If Redis is configured with eviction under memory pressure, a key can disappear before its scheduled TTL.

### 6.1. Why isn't EXISTS followed by GET an atomic read?

Consider two clients:

```text
Time        Client A                           Client B
t1          EXISTS user:42 -> 1
t2                                              DEL user:42
t3          GET user:42 -> null
```

There is no contradiction: `EXISTS` and `GET` are **two separate commands**, and Redis can process commands from another client in between. Similarly, A might `GET` and see null, and then B creates the key before A runs its fallback and writes.

Therefore:

- If you only need to distinguish an empty string from a missing key, **one `GET` command is enough**: check whether the result is null or String `""`.
- If you need **check-then-mutate** conditionally, use an appropriate atomic command (such as `SET ... NX EX ...`), `WATCH` combined with `MULTI/EXEC`, or a short server-side script/function.
- Do not treat an earlier `EXISTS` result as a guarantee that a subsequent `GET` or `SET` will observe the same state.

## 7. Mapping to a Java client: null vs. empty string

Java libraries like Lettuce or Jedis decode RESP replies into Java types. With `GET` for Strings, the common mapping is:

| Redis / RESP | Java String | Check condition |
|---|---|---|
| Key exists, empty value | `""` | `value != null && value.isEmpty()` |
| Key does not exist, GET returns null reply | `null` | `value == null` |
| Key holds literal `"null"` | `"null"` | `"null".equals(value)` |
| Network, timeout, ACL, WRONGTYPE error | Exception / error result, depending on client | Handle separately; **do not** silently turn errors into a "cache miss" |

### 7.1. Full example with Lettuce (RedisCommands)

Illustrative example for a local test Redis server; assumes the Java project already has the Lettuce dependency:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisEmptyNullDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.del("lesson:java:empty", "lesson:java:missing", "lesson:java:literal");
            redis.set("lesson:java:empty", "");
            redis.set("lesson:java:literal", "null");

            String empty = redis.get("lesson:java:empty");
            String missing = redis.get("lesson:java:missing");
            String literal = redis.get("lesson:java:literal");

            System.out.println(empty != null && empty.isEmpty()); // true
            System.out.println(missing == null);                 // true
            System.out.println("null".equals(literal));          // true
            System.out.println(redis.exists("lesson:java:empty")); // 1
            System.out.println(redis.exists("lesson:java:missing")); // 0
        } finally {
            client.shutdown();
        }
    }
}
```

In the example, `redis.get("lesson:java:empty")` returns a valid `String` object of length 0, whereas `redis.get("lesson:java:missing")` returns Java `null` because the server returned a null reply. The string `"null"` is stored as ordinary data.

Indexes and return types in other APIs (`MGET`, Hash, JSON, Redis Streams) require checking the client's contract because they may use `List`, `KeyValue`, `Map`, or mapped objects; do not mechanically apply `String == null` to every command.

### 7.2. Writing cache logic without losing empty data

**Wrong**, because an empty string can be treated as a cache miss:

```java
String cached = redis.get(cacheKey);
if (cached == null || cached.isEmpty()) {
    return loadFromDatabase();
}
return cached;
```

If empty data is a valid result (for example, a user's blank nickname), the code above queries the database repeatedly even though the cache **already has the key**.

**Right** when the cache allows storing empty Strings:

```java
String cached = redis.get(cacheKey);
if (cached != null) {
    return cached; // Including ""
}
return loadFromDatabase();
```

If the application needs three states at the domain layer—"key absent," "key present with empty value," and "key present with non-empty value"—represent them explicitly with a return type:

```java
record CacheLookup(boolean found, String value) {}

static CacheLookup lookup(RedisCommands<String, String> redis, String key) {
    String value = redis.get(key);
    return value == null
        ? new CacheLookup(false, null)
        : new CacheLookup(true, value);
}
```

Here `found = true` with `value = ""` is a distinct state from `found = false`. When using `Optional.ofNullable(value)`, Java likewise preserves the empty string as `Optional.of("")` and represents a missing GET result as `Optional.empty()`, provided you do not filter out empty Strings downstream.

**Note:** do not use `trim()`, `isBlank()`, `StringUtils.hasText()`, or string normalizers to determine whether a Redis key exists. Those functions inspect character content according to application rules, not key presence in Redis.

## 8. Null at the protocol layer vs. null at the business data layer

A Redis String can contain any valid byte sequence per codec. An application may choose to store serialized data (such as JSON), yet the data layer has its own definitions:

| Content of Redis String | `GET` reply | Meaning after application decodes |
|---|---|---|
| No key | RESP null reply | Redis data not found |
| `""` (0 bytes) | Empty bulk string | Empty string value |
| `"null"` (4 bytes) | Bulk string containing characters `null` | May be interpreted by a JSON parser as **JSON null**, if JSON format was chosen |
| `"{\"value\":null}"` | Bulk string containing JSON object | Object whose `value` field holds JSON null |
| `"{\"value\":\"\"}"` | Bulk string containing JSON object | Object whose `value` field is an empty string |

For example, `SET cache:user:42 "null"` creates a **real key**. If application code uses `JSON.parse` or Jackson to read this data into a null object, that is the result of the **client-side deserialization step**, not Redis returning a null reply.

RedisJSON (when supported by server/distribution) has JSON data types, including JSON null values. Commands like `JSON.GET` follow their own return rules. Do not use the `GET` model for Strings to infer all JSON replies; distinguish **missing key**, **JSON null**, and **empty JSON string** at the proper handling layer.

### 8.1. When you also need to cache "not found in database"

Suppose a product lookup has three scenarios:

1. Cache **does not yet have the key**: no cached result yet.
2. Cache holds an empty String: the product has a valid empty content field.
3. Database **has no product**: you may want to cache a negative result (*negative caching*) briefly to avoid repeated queries.

Do not use an empty String as a "not found" marker if an empty String is also valid. Instead, choose a schema-backed envelope, such as:

```json
{"kind":"NOT_FOUND"}
```

and:

```json
{"kind":"FOUND","value":""}
```

When stored as a Redis String, these two JSON texts are still ordinary bulk strings. The application must parse `kind` to differentiate them; Redis does not inherently understand `NOT_FOUND`. Set an appropriate TTL for the negative cache so you do not hold a "does not exist in database" state too long after data is created. If using a sentinel string, ensure it cannot collide with valid data and is defined in the schema.

### 8.2. Avoiding information loss across serializers and APIs

Layers like Spring Data Redis, Lettuce/Jedis, custom codecs, Jackson, or HTTP APIs can transform data multiple times:

```text
Redis keyspace
   -> RESP frame (empty bulk / null)
   -> Java codec (String "" / Java null)
   -> Cache adapter (found / missing)
   -> API/domain (empty text / not found / JSON null)
```

Problems occur when an intermediate layer **collapses multiple states** into one: for example, `StringUtils.hasText("") == false` causing cache code to return "missing," or `catch (Exception) { return null; }` making network errors look like cache misses. In business methods, separate cache miss, data-empty, and infrastructure error using explicit data structures consistent with your client's contract.

## 9. Designing write operations to preserve exact semantics

| Business intent | Command to consider | State after operation |
|---|---|---|
| Key exists with empty String | `SET k ""` | Key exists, String length 0 |
| Key exists with literal `null` | `SET k "null"` | Key exists, String length 4 |
| Completely remove key | `DEL k` | Key does not exist |
| Create key only if absent | `SET k v NX` | Writes if absent; even if existing key holds empty string, **does not write** |
| Write only when key exists | `SET k v XX` | Does not write if key is absent |
| Write once and set TTL | `SET k v EX 60` | Key exists with expiration; v may be empty String |
| Write if absent and set TTL in one command | `SET k v NX EX 60` | Atomically checks presence and sets value/TTL |

Example creating a key to mark initial processing:

```bash
redis-cli SET lesson:job:42 "" NX EX 60
redis-cli EXISTS lesson:job:42
redis-cli SET lesson:job:42 "done" NX EX 60
```

The second command returns `1`; the final `SET ... NX` command does not overwrite and may return null, **even though the key stores an empty string**. Redis checks **whether the key exists**, not whether the value is empty or truthy per programming language semantics.

For multi-step dependent operations like "only update if reading a specific value," separate `GET` then `SET` calls can hit race conditions. Design atomic updates using appropriate Redis primitives, `WATCH`/`MULTI`/`EXEC`, or a Lua script/Redis Function if business logic requires checking and writing on the same snapshot.

## 10. Common debugging pitfalls

| Symptom | Possible cause | How to verify |
|---|---|---|
| Terminal appears to print a blank line | Client is in raw mode; empty value or null is hard to distinguish visually | Run `redis-cli --no-raw GET k`, check `EXISTS` / `TYPE` |
| `STRLEN k == 0` but unclear if key exists | STRLEN returns 0 for both empty String and missing key | `GET` distinguishes them; `EXISTS` confirms presence at command time |
| `SET ... NX` returns null while key exists | NX condition failed | `EXISTS` then inspect logic; remember data may change between two commands |
| `MGET` has null element despite `EXISTS` returning 1 | Key is a non-String type, or state changed | Check `TYPE` of key and namespace schema |
| `HGET` returns null, unclear if hash or field is missing | Both produce nil | `HEXISTS` and `TYPE`; require atomicity if making decisions |
| Key used to exist, now `GET` returns null | TTL expired, `DEL`, eviction, another client's operation | Check TTL/eviction settings and logs/metrics; `TTL = -2` confirms key is currently absent |
| Java falls back to database even though cache holds `""` | Code treats `isEmpty()` or `isBlank()` as cache miss | Check `value == null` and cache contract |
| Java conflates cache miss and timeout | Exception caught and turned into null | Separate error branch from null-result branch |

If suspecting binary data or serializer issues, prioritize checking byte length, encoding, codec, and received RESP frame rather than relying on logged strings. A zero byte `0x00` inside a binary value **is not** a Redis null.

## 11. Hands-on exercises

### Exercise 1 — Three values and GET results

Run:

```bash
redis-cli DEL lesson:practice:a lesson:practice:b lesson:practice:c
redis-cli SET lesson:practice:a ""
redis-cli SET lesson:practice:b "null"
redis-cli --no-raw MGET lesson:practice:a lesson:practice:b lesson:practice:c
redis-cli EXISTS lesson:practice:a lesson:practice:b lesson:practice:c
```

**Prediction:** `MGET` returns an empty string, the string `"null"`, and null in the three respective positions; `EXISTS` across the three keys returns a count of `2` existing keys. Add `STRLEN` for each key and explain why a `0` result from `STRLEN` is insufficient to distinguish `a` from `c`.

### Exercise 2 — Empty hash field

Create a Hash with a `nickname` field set to an empty string, check with `HGET`/`HEXISTS`; then delete the field with `HDEL` and check again. Compare the null reply with the empty bulk string. Explain why you also need to check `TYPE` if you want to separate "hash does not exist" from "field does not exist."

### Exercise 3 — Fixing Java cache code

What is wrong with the following code if an empty nickname is a valid value?

```java
String nickname = redis.get("cache:nickname:42");
if (nickname == null || nickname.isBlank()) {
    nickname = repository.loadNickname(42L);
}
return nickname;
```

**Solution hint:** only treat `nickname == null` as a cache miss. If the domain also needs to separate "empty nickname," "user does not exist," and "Redis error," design an explicit result type or stateful envelope; do not collapse all three scenarios into Java `null`.

### Exercise 4 — Protocol inspection

Switch `redis-cli` to RESP3 (e.g., `-3`) and read both an empty key and a missing key. Compare with the RESP2/RESP3 frame table in Section 3. Explain why a program reading only text output can lose information that a RESP parser preserves.

## 12. Self-check questions

1. Why is `SET k ""` not the same as `DEL k`?
2. In RESP2, how do `$0\r\n\r\n` and `$-1\r\n` differ? How does RESP3 represent Null?
3. Why does `STRLEN k = 0` not prove that a key exists?
4. An `MGET` returns null at the second position. Is it guaranteed that the second key is absent?
5. Does a null from `HGET h f` prove that hash `h` does not exist?
6. Why can `SET k v NX` return null while `EXISTS k` is 1?
7. How should a Java client handle `""`, `null`, `"null"`, and a Redis timeout as four distinct situations?
8. When a key's TTL expires between `EXISTS` and `GET`, what results can the two commands observe?
9. Why isn't a JSON null deserialized from the Redis String `"null"` a RESP null?
10. When do you need `SET NX` or a transaction/script instead of checking `EXISTS` and then calling `SET`?

## 13. Key takeaways for practice

- **Empty string `""`** is a valid String value, **0 bytes** long, belonging to an existing key.
- **A nonexistent key** is signaled by `GET` via a null reply: `$-1\r\n` in RESP2 and the Null type `_\r\n` in RESP3.
- **"Null value"** is not a Redis String value type: it can be a protocol reply, the literal `"null"`, JSON null, or a Java null representation, depending on the layer.
- **Command semantics determine null semantics**: missing key on `GET`, wrong type on `MGET`, missing field on `HGET`, timeout on `BLPOP`, and failed condition on `SET NX` are all different situations.
- **Key state changes over time**: TTL, eviction, and other clients mean `EXISTS` and `GET` at two points in time can return different results.

When building Redis applications in Java, preserve all three pieces of information: **whether the key exists**, **whether the value is empty**, and **whether the command succeeded or errored**. Design APIs and caches around these distinctions so you neither lose valid data nor hide operational errors.
