# Choosing JSON Document, Hash, or JSON String in Redis

## 1. Three Ways to Store an Object: Same Data, Different Operation Capabilities

Redis is a key–value system with multiple data types such as String, Hash, Set, Sorted Set, and Streams. A business object in a Java application, such as a user profile, can be stored in Redis in at least three ways:

1. **Structurally managed JSON document in Redis:** use `JSON.SET`, `JSON.GET`, and related commands when the server has **JSON capabilities** (typically provided by RedisJSON/Redis Stack or a Redis distribution supporting JSON).
2. **Redis Hash:** one key containing **field–value** pairs; use `HSET`, `HGET`, `HMGET`, `HINCRBY`, and common Hash commands.
3. **Redis String containing JSON text:** the application serializes the object into a JSON string and stores it with `SET`, reads it with `GET`; Redis does not natively understand the JSON structure inside that String.

Consider the same object:

```json
{
  "id": 42,
  "name": "An",
  "active": true,
  "stats": {
    "views": 10,
    "likes": 2
  },
  "tags": ["new", "vip"]
}
```

With a **JSON document**, this is a value tree with Boolean, Number, Object, and Array types. With a **Hash**, you must decide how to represent `stats` and `tags` as field/value strings. With a **String JSON**, the application stores the entire content as a text blob, then parses it whenever manipulation is needed.

**No single choice is always best for performance or memory.** The decision depends on object structure, query patterns, partial-update frequency, search needs, TTL, Redis server capabilities, operational cost, and the Java client.

**Learning objectives**

- Understand the differences between Redis supporting JSON documents and Redis having only String/Hash.
- Compare type expressiveness, per-field operations, concurrency, bandwidth, and memory.
- Know how to choose a storage format for object caches, configurations, sessions, profiles, or nested data.
- Practice `JSON.*`, `H*`, and `GET`/`SET` commands under the right support conditions.
- Distinguish key-level TTL, atomic writes, and read–modify–write sequences that can cause lost updates.
- Design measurement and data-model migration processes in Java applications.

## 2. First Step: Determine Whether the Redis Server Supports JSON

Redis String and Hash are standard Redis data types. In contrast, **`JSON.*` commands are not present by default on every Redis server or version**. JSON capabilities may come from RedisJSON, Redis Stack, or a distribution with integrated JSON features. Managed services may also restrict versions, modules, and command permissions.

To check on an authorized endpoint:

```redis
INFO server
COMMAND INFO JSON.SET JSON.GET JSON.NUMINCRBY
```

If permitted, you can also check:

```redis
MODULE LIST
```

**How to interpret the results:**

- `COMMAND INFO JSON.SET` returns command info: the server has registered the command; ACLs and specific features still need checking.
- Returns `nil` or command not found: do not send `JSON.SET` expecting Redis to fall back to String automatically.
- `MODULE LIST` reflects only modules listed under that deployment model; **do not use an empty result as sole proof that every deployment lacks JSON**.
- A Redis client connection working with `GET`/`HGET` **does not mean** the client or server definitely supports JSON commands.

If the infrastructure **does not support `JSON.*`**, the two practical options remain Hash or String containing JSON. If querying JSON trees via Redis commands and updating nested paths are required, evaluate a deployment that supports JSON while checking licensing, compatibility, and operational fit for your organization.

## 3. Approach A: Structurally Stored and Manipulated JSON Document

When the server supports JSON, a key can hold a JSON object/array/value whose internal structure Redis understands. JSON paths allow manipulation without pulling the whole document back to the application every time.

### Creating a document

Example on Redis with `JSON.SET`:

```redis
JSON.SET lab:profile:json:42 $ '{"id":42,"name":"An","active":true,"stats":{"views":10,"likes":2},"tags":["new","vip"]}'
JSON.GET lab:profile:json:42
JSON.TYPE lab:profile:json:42 $
```

`$` is the **JSONPath representing the document root** in modern RedisJSON commands. `JSON.SET` requires the value argument to be **valid JSON text**, so `true` is a Boolean, `42` is a Number, and `"An"` must retain JSON quotes inside the string sent to the server.

In the `redis-cli` shell or terminal, the outer single quotes in the example preserve the JSON content when passed to Redis. Argument escaping in PowerShell, Java, or other shells may differ; do not paste one shell's quoting literally into a Java client without checking encoding.

### Reading part of a document

```redis
JSON.GET lab:profile:json:42 '$.name'
JSON.GET lab:profile:json:42 '$.stats.views'
JSON.GET lab:profile:json:42 '$.tags'
```

With **`$`-prefixed JSONPath** syntax, many RedisJSON commands return data as an **array of path matches**. For instance, `JSON.GET key '$.name'` may return JSON text `["An"]`, not simply `An`. Legacy path syntax may return a different result shape. The Java client must decode results according to the **path syntax and server version**, never assuming a scalar is always returned.

### Partial updates

```redis
JSON.SET lab:profile:json:42 '$.name' '"Binh"'
JSON.NUMINCRBY lab:profile:json:42 '$.stats.views' 1
JSON.ARRAPPEND lab:profile:json:42 '$.tags' '"premium"'
JSON.GET lab:profile:json:42 '$.stats'
JSON.GET lab:profile:json:42 '$.tags'
```

- `JSON.SET` updates the value at the path; specifying a JSON string requires inner quotes like `'"Binh"'`.
- `JSON.NUMINCRBY` increments an existing numeric value at the matching path; it is not string concatenation.
- `JSON.ARRAPPEND` appends an element to an array without requiring the application to fetch and resend the entire document.
- Commands operating directly in Redis execute as a single unit on the server for that operation. However, a **sequence of multiple commands** can still be interleaved with operations from other clients.

Do not assume that a single-path operation always takes constant time or memory: Redis still has to locate the path, check types, and potentially allocate or update internal structures. Very large trees, paths matching many nodes, or edits to huge arrays can still be expensive.

### Strengths and limitations of JSON documents

**Suitable when** data has nested Objects/Arrays; the application updates specific branches while preserving JSON semantics (Number, Boolean, null, Array); multiple application components share the document structure.

**Reconsider when** there are only a few flat fields; the server lacks JSON support; keys hold oversized documents; memory constraints are very tight; queries require indexing but the system lacks Redis Query Engine/RediSearch. **Storing JSON documents does not automatically index every field.**

## 4. Approach B: Redis Hash for Flat Attributes and Per-Field Operations

A Hash stores multiple field–value pairs under one Redis key:

```redis
HSET lab:profile:hash:42 id "42" name "An" active "true" views "10" likes "2"
HGET lab:profile:hash:42 name
HMGET lab:profile:hash:42 name views
HGETALL lab:profile:hash:42
```

Hashes are advantageous when an object consists of flat fields frequently updated independently. If only the name and views are needed, `HMGET` avoids fetching unrelated fields. On Redis versions supporting compact Hash encodings such as `listpack`, Hashes with few fields and short values can be very memory-efficient.

### Hashes store field/value strings, not full JSON semantics

For example, `active "true"` is a **byte string**, not a true JSON Boolean. Similarly, `id "42"` in a Hash is string data, even if the application parses it as a number. Arithmetic commands like `HINCRBY` parse and validate integer representations at runtime, but the field itself has no JSON type schema attached.

```redis
HINCRBY lab:profile:hash:42 views 1
HGET lab:profile:hash:42 views
HSET lab:profile:hash:42 active "false"
```

If you need nested attributes or arrays in a Hash, there are two common patterns:

1. **Flatten:** name fields `stats.views`, `stats.likes`, and `tags` using your own convention.
2. **Embed JSON inside a field:** e.g., `HSET key stats '{"views":10,"likes":2}'`, making the `stats` field a JSON string blob.

Neither **turns a Hash into RedisJSON**. `HGET` does not understand JSONPath; `HINCRBY key stats.views 1` only works if `stats.views` is a separate field holding an integer representation. If all of `stats` lives inside a JSON field, updating `views` inside it requires parsing/serializing that field and controlling concurrent access.

### How large can a field be?

Redis does not by default force every Hash field to be short; however, very long fields/values can cause a Hash to switch its internal encoding from a compact representation to `hashtable`, increasing overhead. Typical settings to inspect on supporting Redis servers:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
OBJECT ENCODING lab:profile:hash:42
MEMORY USAGE lab:profile:hash:42
```

Exact thresholds depend on version and configuration; do not treat a default value from another environment as a guarantee. Splitting or combining fields should be based on actual data samples and application access patterns, not field count alone.

## 5. Approach C: String Containing Application-Serialized JSON

This is the simplest option from an infrastructure perspective: Redis sees only a **String** of bytes representing JSON text. The Java client owns the schema and uses a library like Jackson to read/write.

```redis
SET lab:profile:string:42 '{"id":42,"name":"An","active":true,"stats":{"views":10,"likes":2},"tags":["new","vip"]}' EX 300
GET lab:profile:string:42
TYPE lab:profile:string:42
```

`TYPE` returns `string`. `GET` returns the full JSON text; Redis **does not parse it** and does not know `stats.views` is a number, `active` is a Boolean, or `tags` is an Array.

Because there is no server-understood JSON structure, the command:

```redis
HGET lab:profile:string:42 name
```

returns a `WRONGTYPE` data-type error on an existing String key. `JSON.GET` is likewise not usable by default on a String containing JSON; RedisJSON expects a document in its own JSON format and does not treat an arbitrary JSON String as a JSON document.

### Strengths

- Works with Redis supporting standard Strings, without needing a separate JSON feature deployment.
- Well-suited for **single-object caching** that is mostly read/written as a whole.
- Easy to use with Java `ObjectMapper`, version schemas in code, and reuse DTOs.
- Small documents may save internal structural overhead in Redis compared to metadata-heavy models, though you should never claim it always uses the least RAM without measuring.
- Can set both value and TTL in the **same command** `SET ... EX/PX`.

### Limitations

- To edit one field, the application typically must `GET`, parse, modify, serialize, and `SET` **the entire blob** again.
- Bandwidth for small updates can be high; changing a counter from 10 to 11 still sends the whole document.
- When two requests read and write concurrently, a **lost update** can occur.
- Redis cannot natively search fields inside a JSON blob using standard String commands.

Do not pick String JSON solely because the DTO is defined as JSON: if per-field updates are on your hottest path, transfer/parsing overhead and concurrency contention can outweigh the initial deployment simplicity.

## 6. Direct Comparison of the Three Models

| Criterion | JSON document (with JSON capability) | Hash | String containing JSON |
| --- | --- | --- | --- |
| Infrastructure | Requires server supporting JSON commands. | Redis with Hash type. | Redis with String type. |
| Nested structures | Real Objects, Arrays, and JSON types. | Mostly flat field–values; must flatten/serialize manually. | Can represent any JSON, but **the application** must parse it. |
| Reading one field | `JSON.GET key path`. | `HGET key field`. | Usually `GET` whole blob then parse. |
| Writing one field | `JSON.SET` path, `JSON.NUMINCRBY`, ... | `HSET`, `HINCRBY`, ... | Usually read–modify–write the entire String. |
| Nested arrays/objects | Directly via appropriate JSON commands. | Represented manually via fields or sub-JSON. | Inside the blob; server is unaware of structure. |
| Number/Boolean/null types | Native JSON types. | Field values are byte strings; requires conventions. | JSON types after Java parses. |
| Reading whole object | `JSON.GET key`. | `HGETALL key` then build DTO. | `GET key`. |
| Searching by field across keys | Requires supported index/search setup; not automatic. | Requires index/search or separate lookup structure. | Typically requires maintaining an external index. |
| Memory cost | Has JSON structural overhead; depends on size and tree shape. | Small Hashes can be very compact; encoding thresholds apply. | Simple blob; JSON size and metadata still carry cost. |
| TTL | **Key** TTL. | **Key** TTL in the standard way. | **Key** TTL. |
| Concurrent edits to same field | Single path-update command is atomic; multi-command flows still need coordination. | Single `HSET`/`HINCRBY` command is atomic. | `SET` is atomic, but the GET→SET sequence is not atomic. |
| Typical fit | Nested objects, partial updates. | Flat attributes, per-field updates. | Whole-object cache, read/write as a unit. |

**The core question is not “is JSON or Hash faster?” but “at what unit does the application read and update?”** If queries primarily fetch full profiles, String JSON may be reasonable. If only counters and status flags change individually, Hash is often simpler. If array elements or nested paths must be manipulated, JSON documents can eliminate significant application boilerplate.

## 7. Three Update Scenarios: Changing One Value, Appending an Element, and Full Rewrite

Suppose profile `user:42` currently has `stats.views = 10`.

### JSON document: updating a numeric path

```redis
JSON.NUMINCRBY lab:profile:json:42 '$.stats.views' 1
```

The server resolves the path to the numeric element and increments the value. A successful command performs this update as a single Redis operation; Java does not need to parse the whole document. If the path does not exist or the data type does not match, inspect the response and command semantics on the server.

### Hash: updating an integer field

```redis
HINCRBY lab:profile:hash:42 views 1
```

Similarly, Redis handles incrementing the integer value stored in the field without needing an `HGET` followed by `HSET`. If floating-point increments are needed, Redis provides appropriate commands like `HINCRBYFLOAT`, though rounding rules and value domains must be considered.

### String JSON: read–modify–write is prone to lost updates

```text
Request A: GET profile -> views=10
Request B: GET profile -> views=10
Request A: set views=11, SET whole JSON
Request B: set views=11, SET whole JSON

Expected: 12 views
Actual: 11 views (one update lost)
```

Each request's `SET` is still an atomic Redis command, but the multi-step `GET -> modify -> SET` workflow is **non-atomic**. If String JSON must be kept with concurrent partial edits, use a mechanism like `WATCH` + `MULTI/EXEC` with bounded retries, or a properly designed and tested Lua script.

For high-traffic view counters, another option is keeping the counter in a separate Hash field or numeric String, then combining it into the DTO on read instead of constantly rewriting the JSON blob.

## 8. Atomicity and Concurrent Updates Explained Properly

Redis guarantees each single command is processed as a single unit on the server, **but does not automatically create a transaction across an entire Java/SQL/Redis workflow**.

| Task | Relatively safe scenario | Conditions to watch |
| --- | --- | --- |
| `JSON.NUMINCRBY` on a numeric path | Multiple clients incrementing the same field via one command. | Valid data type/path; not combined with external non-Redis steps. |
| `HINCRBY` on a numeric field | Multiple clients incrementing the same field atomically. | Watch for integer overflow and field initialization state. |
| `HSET` updating one field | Each single-field write does not execute halfway. | Two clients editing the same field still follow last-writer-wins. |
| `JSON.SET` updating one path | Single update command in Redis. | Multiple clients can overwrite the same path; multi-match JSONPath behavior must be understood. |
| `SET` rewriting JSON blob | A new JSON version is replaced atomically. | Preceding read–modify–write can suffer lost updates. |
| `HSET` multiple fields in one command | Fields in that command are written together. | Does not guarantee consistency with SQL or another key. |

If updates depend on a data **version** (`version`, `updatedAt`) or multiple keys must change consistently, a single field command may not suffice. Define the invariants clearly before choosing transactions, optimistic locking, scripts, or event-driven models.

### Limitations of multi-key operations

In Redis Cluster, each key maps to a hash slot. A JSON document, Hash, or String can be operated on individually within its slot. When using `MULTI/EXEC`, scripts, or multi-key commands, verify the constraint that keys must belong to compatible slots; do not assume a transaction can arbitrarily mutate multiple slots.

## 9. TTL and Object Lifecycle

All three storage formats require deciding whether data is a temporary cache or long-lived state.

```redis
EXPIRE lab:profile:json:42 300
EXPIRE lab:profile:hash:42 300
TTL lab:profile:json:42
TTL lab:profile:hash:42
```

For String JSON:

```redis
SET lab:profile:string:42 '{"id":42,"name":"An"}' EX 300
TTL lab:profile:string:42
```

**Standard TTL attaches to the entire key**, not individual attributes like `name`, `views`, or elements of `tags`. When the key expires, the entire document/Hash/String expires.

In particular:

- Standard `SET key value` drops the previous TTL when overwriting the key; to preserve expiration, Redis supports `KEEPTTL` in compatible versions or the application can explicitly reset it.
- Hash field updates such as `HSET` typically preserve the **key's** existing TTL.
- For JSON commands, verify TTL behavior on the **JSON feature version in use**; do not extrapolate String `SET` behavior to all JSON commands.
- If **sliding expiration** is desired, implement explicit renewal logic bounded by an absolute deadline; do not assume every read automatically extends TTL.
- Some newer Redis releases include per-field expiration for Hashes; the existence/compatibility of that feature does not turn `EXPIRE key` into per-field or per-JSON-path TTL across every deployment.

If an object has a `verificationCode` field that lives only 5 minutes while the profile lives 30 days, do not set a 5-minute TTL on the whole document. Consider storing the verification code in a separate key with its own TTL, along with proper security and sensitive-data deletion policies.

## 10. Memory: Why Measure Instead of Guessing?

The JSON file size observed from Java **does not equal** the memory Redis allocates for a document. There is also key metadata, internal objects, hash tables, JSON tree structures, module overhead, and allocator overhead.

### A sensible comparison set

With three test keys holding the same logical data, observe:

```redis
TYPE lab:profile:json:42
TYPE lab:profile:hash:42
TYPE lab:profile:string:42
MEMORY USAGE lab:profile:json:42
MEMORY USAGE lab:profile:hash:42
MEMORY USAGE lab:profile:string:42
STRLEN lab:profile:string:42
HLEN lab:profile:hash:42
OBJECT ENCODING lab:profile:hash:42
```

If Redis does not support JSON documents, skip the JSON test instead of simulating it with a String and calling it native JSON. `MEMORY USAGE key` returns Redis's byte estimate for the key, its data, and associated overhead; it does not equal full process RSS and does not fully reflect bandwidth, parsing CPU, or Java heap usage.

### Factors influencing results

| Factor | Possible impact |
| --- | --- |
| Field count and name length | Hashes repeat field names and storage structures; JSON documents also carry property keys; String JSON embeds names verbatim in text. |
| Object/array nesting depth | JSON documents incur structural overhead; Strings keep a flat blob; Hashes require flattening or custom encoding. |
| Long values | Can break compact Hash encodings; increases response payloads across all three approaches. |
| Number encoding | String JSON stores text; Hashes use string/type-dependent representations; JSON documents store numbers via internal representations. |
| Update history | Hashes may transition encodings; fragmentation/allocation varies by operation. |
| Key count | Every key has overhead; splitting one profile into too many keys increases cost. |
| TTL and indexes | Expiration metadata and search indexes (if enabled) each add their own cost. |
| Query pattern | Reading full documents vs. a few fields alters network and client-side parsing cost. |

For 100,000 profiles, do not measure the bytes of **one** small key and multiply by 100,000 as your final conclusion. Measure multiple representative samples, then measure total `used_memory`, latency, bandwidth, and heap under a realistic workload.

## 11. Querying by Field Across Many Keys: Requires a Separate Index Model

A different question from “read the `city` field of key `user:42`” is: **“find all users with city = Ha Noi”**.

- `JSON.GET user:42 '$.city'` only reads from **one known key**.
- `HGET user:42 city` also reads only one known key.
- `GET user:42` fetches the JSON blob, with no automatic querying across all keys by field.

If the server has a suitable Redis Query Engine/RediSearch, you can create an index for JSON documents or Hashes according to a declared schema. However, **an index does not appear automatically when calling `JSON.SET` or `HSET`**; you must verify search capability, define the index, prefixes, indexed fields, memory, and update strategy.

If the environment lacks Redis search/indexing, alternatives include maintaining a secondary index per business logic (such as a Set of user IDs per city) or querying the primary data store (SQL/search service). Secondary indexes require consistent update and recovery procedures; **do not** run `KEYS user:*` and then `GET/HGET` each key to filter on a production request path.

## 12. Choosing Storage Format by Primary Query Pattern

### Case A — Whole-object DTO cache

**Scenario:** a Java API fetches product profiles from the database and caches them for 5 minutes; requests mostly retrieve the entire object, with occasional full invalidations.

**Initial recommendation:** **String containing JSON** with `SET key json EX 300` can be a simple choice. Redis does not need to understand internal structure; the application shares the serializer with the API. If documents are huge or hit rates are very high, measure bandwidth and heap.

### Case B — A set of flat fields read/updated independently

**Scenario:** an internal session holds `userId`, `status`, `lastSeen`, `requestCount`; the server frequently runs `HGET status` and `HINCRBY requestCount`.

**Initial recommendation:** **Hash**, because it fits flat field updates, server-side integer increments, and compact storage of small fields. Note that the entire Hash shares one key TTL and numeric/Boolean values follow string conventions.

### Case C — Objects with deep nested objects/arrays and partial updates

**Scenario:** a shopping cart has an items array and address object, with items added/removed frequently without wanting the client to rewrite the whole document.

**Initial recommendation:** **JSON document** if infrastructure supports it and cost fits. Path/array commands reduce parse/rewrite logic in Java. Measure large-array update costs, test concurrency conditions, and decide whether indexing is genuinely needed.

### Case D — Very high-throughput counters/flags

**Scenario:** hundreds of requests/second only increment `views` on a product.

**Initial recommendation:** consider **Hash with `HINCRBY`** or **numeric String with `INCR`** if it is purely a counter. Do not force counters inside a JSON blob; if synchronization between counters and documents is needed, explicitly design consistency lag or reconciliation mechanisms.

### Case E — Durable data requiring complex search

**Scenario:** multi-condition filtering, joins, auditing, and transactions across multiple entities.

**Recommendation:** Redis can serve as an auxiliary cache/index, not a default replacement for the primary database. Use the source system's model as the baseline; define consistency, TTL, replication, persistence, recovery, and how to rebuild caches/indexes upon failure.

## 13. Java Lettuce: Implementing Hash and String JSON

The example below uses Lettuce for the two approaches that do not require a JSON module, and Jackson to serialize data. Lettuce/Jackson dependencies must be added with matching versions to the project; the example targets a test Redis instance.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;
import java.util.Map;

public class RedisObjectStorageExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            // A. String JSON: write and read the entire DTO.
            String jsonKey = "lab:profile:serialized:42";
            String jsonValue = mapper.writeValueAsString(Map.of(
                    "id", 42,
                    "name", "An",
                    "active", true,
                    "tags", List.of("new", "vip")
            ));
            redis.setex(jsonKey, 300, jsonValue);

            String rawJson = redis.get(jsonKey);
            if (rawJson != null) {
                JsonNode dto = mapper.readTree(rawJson);
                System.out.println("JSON name=" + dto.path("name").asText());
            }

            // B. Hash: per-field operations, values are strings.
            String hashKey = "lab:profile:hash-java:42";
            redis.hset(hashKey, Map.of(
                    "id", "42",
                    "name", "An",
                    "active", "true",
                    "views", "10"
            ));
            redis.expire(hashKey, 300);
            Long newViews = redis.hincrby(hashKey, "views", 1);
            String name = redis.hget(hashKey, "name");

            System.out.println("Hash name=" + name + ", views=" + newViews);
        } finally {
            client.shutdown();
        }
    }
}
```

Key notes:

- The example uses `Map.of`/modern Java and corresponding Lettuce APIs; adjust to your actual JDK and library versions.
- **String JSON:** `setex` attaches TTL together with writing the value. `ObjectMapper` preserves JSON structure according to Java data types during serialization.
- **Hash:** `hset` followed by `expire` are two separate commands; if the process crashes between them, the key may be left without a TTL. For strict requirements, use an appropriate initialization flow/transaction/script.
- `hincrby` fits integer counters; `active` in a Hash is just the string `"true"`, which must be decoded according to the application schema.
- In production, configure TLS, ACLs, timeouts, connection pooling, and retry policies; do not create a new client connection per HTTP request.

### When Java needs RedisJSON

Java clients or add-on libraries may provide APIs for `JSON.SET`, `JSON.GET`, or extended commands. Do not assume every `RedisCommands` implementation has a `jsonSet` method with the same signature. Check the library/module, JSONPath schema, and response parsing; you can use a RedisJSON-capable API or the library's custom command dispatch mechanism.

Java design should hide the storage choice behind a repository/service interface:

```java
public interface ProfileCache {
    String getName(long userId);
    void putProfile(long userId, String serializedJson, long ttlSeconds);
    void invalidate(long userId);
}
```

The interface above is merely an example of a design boundary, not a claim that all three backends implement things identically. When a service needs to increment a counter or append an array element, design methods **by business operation** so a Hash/JSON implementation can use appropriate atomic commands; do not force every backend into a `GET` then `SET` strategy.

## 14. Migrating Between the Three Models Without Data Loss

Do not switch the data type of a key actively read by multiple application versions without a plan. A Hash key cannot suddenly be `GET` as a String; a String key cannot be `HGET`; a JSON document key requires corresponding JSON commands.

A migration plan should include these steps:

1. **Inventory access patterns:** where `GET`, `HGET`, `JSON.GET`, concurrent updates, and TTL are handled.
2. **Define the target schema:** value types, `null` conventions, missing fields, integers/floats, field/path names, and array types.
3. **Create a new key namespace/version:** e.g., `profile:v2:user:42`, avoiding overwriting keys of the old type while legacy clients are still active.
4. **Controlled backfill:** read legacy data and convert it, rate-limit the job, and log invalid JSON, missing fields, or logical duplicates.
5. **Maintain consistent updates:** temporarily dual-write or switch write paths in a safe order; measure data drift between the two models.
6. **Switch read paths:** roll out gradually in small cohorts, with fallback and rollback mechanisms.
7. **Verify TTL and memory:** new keys must have their own expiration policy; do not let temporary data become permanent.
8. **Clean up legacy keys after the migration window:** delete only after confirming old consumers have stopped and data is verified.

In particular, when migrating **Hash → JSON document**, a field `active="false"` must be converted to Boolean `false` if the target schema requires it, not the string `"false"`. When migrating **String JSON → Hash**, an array `tags` cannot simply be put directly into a Hash and expected to return a Redis array from `HGET tags`; agree on the encoding beforehand.

## 15. Operations: Troubleshooting Errors and Limitations

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `JSON.SET` reports `unknown command`. | Server lacks JSON capability or command is restricted. | Check `COMMAND INFO JSON.SET`, distribution, and ACLs. |
| `HGET` on String containing JSON reports `WRONGTYPE`. | Redis sees String type, not Hash. | Use `GET` and parse, or migrate data models with a plan. |
| `JSON.GET '$.name'` returns an array instead of a string. | JSONPath returns a set of matching results. | Parse according to the path syntax and response type of the running RedisJSON version. |
| `JSON.SET` with a user name string fails. | Value payload is not a valid JSON literal. | Pass a JSON string with JSON quotes, e.g., `'"An"'`. |
| Two requests modifying a JSON blob lose one update. | `GET` → parse → `SET` sequence is non-atomic. | Choose field/JSONPath updates or appropriate WATCH/scripts. |
| Counter in Hash fails to increment. | Field does not hold a valid integer string. | Check schema and `HINCRBY`; do not use complex JSON fields directly. |
| String JSON cache stops expiring after rewrite. | Standard `SET` clears prior TTL on overwrite. | Use `SET ... EX/PX` or `KEEPTTL` when appropriate. |
| Hash never expires even though the app calls `HSET`. | `HSET` does not automatically set a key TTL. | Inspect `TTL`, initialization strategy, and errors between commands. |
| Switching from Hash to JSON document increases memory. | Structural overhead, data shape, and versions differ. | Measure `MEMORY USAGE` on representative data; never assume JSON is always smaller. |
| Cannot find all keys with field `city`. | Key-lookup commands are not full-keyspace search tools. | Use supported index/search or an indexed data store. |
| Cluster has a very hot JSON key. | All data for one key resides on a single hash slot. | Shard by entity/tenant where appropriate; balance load and query semantics. |
| Reconstructing DTO from Hash yields wrong types. | Hash stores string values, lacking JSON type schema. | Declare explicit parsing conventions and test null/Boolean/number fields. |

### Reading metrics without creating heavy load

```redis
INFO memory
INFO commandstats
TTL lab:profile:string:42
MEMORY USAGE lab:profile:string:42
```

`INFO commandstats` provides server-wide aggregate metrics per command, not a replacement for measuring real Java API latency. `MEMORY USAGE` on a few sample keys helps identify trends; avoid running large-scale diagnostics or scanning all keys directly in production without assessing load first.

## 16. Model Selection Exercises

### Exercise A — Same Profile Stored Three Ways

1. On a JSON-capable Redis, create `lab:profile:json:42` with `JSON.SET` and run `JSON.GET '$.stats.views'`.
2. Create `lab:profile:hash:42` with `HSET`, inspect `HGET views`, and increment with `HINCRBY`.
3. Create `lab:profile:string:42` with `SET ... EX 300`, then `GET` and check `TYPE`.
4. Record `MEMORY USAGE`, bytes transferred when reading only `views`, number of commands needed, and TTL state.
5. If the server does not support JSON, explicitly note **Part 1 could not be performed**; do not fabricate results.

Explain why a Hash storing only `views="10"` does not share the exact same schema as a JSON document with `stats.views = 10`, and why memory comparisons must account for actual representations.

### Exercise B — Lost Update Scenario

Suppose two requests read a String JSON with `views=10`, and both write `views=11`. Draw the timeline and propose two solutions:

- Using a numeric Hash field with `HINCRBY`, or a numeric path in a JSON document with `JSON.NUMINCRBY`.
- If String JSON must be kept, using optimistic locking such as `WATCH`/`MULTI`/`EXEC` with bounded retries.

Explain why atomic `SET` alone is not enough to prevent lost updates.

### Exercise C — Memory and Data Size

With 100,000 profiles, each having 8 short flat fields and a `recentPurchases` array of about 50 elements:

- Outline storage strategies using JSON document, Hash, or String JSON.
- Identify which field could force a Hash to embed an auxiliary JSON blob.
- Propose a benchmark using `MEMORY USAGE` and access time for three workloads: full read, increment views, append one element to the array.
- Explain why optimizing one metric (RAM) can worsen others (CPU, bandwidth, application complexity).

### Exercise D — Cache with TTL and Migration

A service migrates profile caching from String JSON to Hash while two application versions run concurrently. Build a plan covering key versioning, backfill, TTL, dual-write, cutover, miss-rate monitoring, rollback, and old key cleanup. Identify the risk of reusing the same key name and calling `HSET` on a key currently holding a String.

### Self-Assessment Questions

1. Does a Redis String containing JSON automatically support `JSON.GET` or JSONPath? What conditions must be met to use `JSON.SET`?
2. Why does `active="true"` in a Hash not have the same data type as Boolean `true` in a JSON document?
3. When is `HINCRBY` a simpler choice than updating a JSON blob?
4. Why can String JSON fit whole-DTO caching yet be unsuitable for high-frequency counters?
5. What result shape can `JSON.GET '$.name'` return, and why must the Java client pay attention to JSONPath?
6. Do the three models automatically create per-field search indexes across the entire keyspace?
7. Why does overwriting String JSON with `SET` require reviewing TTL?
8. Is a JSON document or Hash split across multiple Redis Cluster primaries by field?
9. Why can't you conclude that JSON documents always use less RAM than Hash/String JSON?
10. If you must change storage formats while the application is serving traffic, what risks around key type, schema, and cache consistency must be avoided?

## 17. Conclusion

A **JSON document** is worth considering when the Redis server supports JSON and the application has nested objects needing partial updates. A **Redis Hash** generally fits flat attributes, independent updates, counters, and small keys where memory efficiency matters. A **Redis String containing JSON** is simple for caching whole DTOs, though per-field updates usually require read–modify–write of the whole value and concurrency protection.

Do not decide based solely on data structure names. Start from **actual queries and updates**, verify JSON/Query Engine availability, define TTL/key namespaces, and measure memory, network cost, parsing CPU, and Java latency. A good model must satisfy business correctness first, then optimize performance and resource usage against representative data.
