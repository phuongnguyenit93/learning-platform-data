# Internal Encoding, Field Size, and Memory Overhead of Redis Hashes

## 1. Why Do Two Hashes with the Same Field Count Consume Different Memory?

Redis is an in-memory key–value data system. Alongside String, Set, Sorted Set, and Streams, **Hash** is a data type suited for storing multiple *field–value* pairs under a single key, such as user profiles, product attributes, or counters tied to an entity.

Example:

```redis
HSET user:42 name "An" age "25" city "Ha Noi"
HGET user:42 name
HGETALL user:42
```

From the application's perspective, `user:42` is a single key with three fields. Internally, however, Redis does not necessarily use the same structure to store every Hash. The internal encoding (*internal encoding*) can vary based on field count, field name and value byte sizes, and server version or configuration.

This matters because a Hash with a few short fields can be stored very compactly, whereas a Hash with many fields—or even **a single overly long field or value**—can transition to a structure that consumes more memory. The chosen structure also affects lookup and update costs.

After this lesson, learners will be able to:

- Distinguish the **command-level Hash data type** from **physical encoding inside Redis**.
- Explain compact storage with `listpack`, the `hashtable` structure, and conditions that trigger Redis encoding transitions.
- Understand how **field/value byte length**, field count, TTL, and allocation overhead affect memory.
- Use `OBJECT ENCODING`, `HLEN`, `HSTRLEN`, `MEMORY USAGE`, and server statistics to inspect a live server.
- Design Hashes effectively for caches, entity profiles, and Java applications, and recognize when to split or combine keys.

## 2. Two Layers of a Hash to Distinguish

Viewed through the Redis protocol, a Hash is a data type supporting commands like `HSET`, `HGET`, `HMGET`, `HDEL`, `HINCRBY`, `HLEN`, and `HSCAN`. Those commands preserve their semantics even as Redis changes how it organizes memory underneath.

```text
Redis key name: user:42
         |
         v
  Redis object of type HASH
         |
         +---- Compact encoding for small Hashes: listpack
         |      [name, An, age, 25, city, Ha Noi]
         |
         +---- Encoding for many fields: hashtable
                name  -> An
                age   -> 25
                city  -> Ha Noi
```

In Redis 7.0 and later, small Hashes without special features commonly use **`listpack`**. Older Redis versions used **`ziplist`**; that was an earlier structure name and should not be assumed across all Redis versions. Larger Hashes or those exceeding compact thresholds can be encoded as **`hashtable`**. Versions supporting newer features such as per-field expiration may involve additional internal details/encodings worth verifying on the server itself.

**How to inspect:**

```redis
TYPE user:42
OBJECT ENCODING user:42
```

`TYPE` returns the Redis-level data type, such as `hash`; `OBJECT ENCODING` returns the internal encoding name, such as `listpack` or `hashtable`. The key remains `hash` in both cases. Encoding is an implementation detail that can change as contents change or when upgrading Redis; applications should never depend on an encoding name for business correctness.

## 3. `listpack`: Compact Storage of Field–Value Pairs

For small Hashes, Redis can store data inside a contiguous memory region, alternating field names and values. The `listpack` format includes metadata for traversing entries and can store certain integer values in byte-saving encodings.

```text
Hash user:42 (logical illustration of listpack)

┌────────────┬─────────┬───────────┬─────────┬───────────┬──────────────┐
│ "name"     │ "An"    │ "age"     │ "25"    │ "city"    │ "Ha Noi"     │
└────────────┴─────────┴───────────┴─────────┴───────────┴──────────────┘
    field       value     field       value     field         value
```

**Advantages:** fewer pointers and separate per-pair heap allocations; as a result, small Hashes with short field names and values can save substantial memory compared to storing each attribute as a separate Redis key.

**Trade-offs:** to locate a field, Redis may have to scan entries inside the compact region. For small Hashes, this cost is generally acceptable; with many fields, lookups and updates can take more work. Growing a contiguous region can also require reallocating and copying memory.

Compact profile example:

```redis
HSET lab:hash:compact id "42" name "An" active "1"
HLEN lab:hash:compact
OBJECT ENCODING lab:hash:compact
```

On a Redis instance using `listpack` for small Hashes with default settings, results may be `3` and `listpack`. Results must be **observed directly**; do not assert that every Redis server and situation must return that exact encoding.

### Short-Looking Fields May Cost More Bytes Than Visible Characters

Redis treats field names and values as **byte strings**. The client's character encoding determines how many bytes are stored. For example, a Vietnamese string with diacritics encoded in UTF-8 occupies more bytes than its visible character count; conversely, qualifying integer strings may be encoded more compactly than text strings of the same length.

Memory footprint does not equal the simple sum `length(field) + length(value)`, because format metadata and Redis key overhead also apply.

## 4. `hashtable`: Optimizing Operations for Many Fields

When a Hash grows large, Redis can use a hash table to map each field name to its corresponding value.

```text
Redis key: catalog:product:42
                |
           Hash object
                |
           Internal dict
           /     |      \
        bucket bucket  bucket ...
          |      |       |
        field -> value (entries distributed via hash table)
```

**Advantages:** individual field lookups and updates generally have average complexity near `O(1)`, suited for Hashes with many fields. **Costs:** a hash table needs buckets, pointers, entry structs, and separate allocations; beyond field/value payloads, it carries higher overhead than compact encoding in many scenarios.

| Factor | Small Hash, compact encoding like `listpack` | `hashtable`-encoded Hash |
| --- | --- | --- |
| Data layout | Fields/values packed contiguously in memory. | Entries managed through a hash table. |
| Per-field overhead | Typically lower. | Typically higher due to metadata and separate allocations. |
| Single-field lookup | May require scanning through the compact list. | Hash lookup, near `O(1)` average. |
| Best suited for | Few fields, short field names and values. | Many fields or content exceeding compact thresholds. |
| Inspection | `OBJECT ENCODING`. | `OBJECT ENCODING`. |

Complexity figures in command documentation describe general asymptotic behavior. Actual performance also depends on encoding, field count, value sizes, memory fragmentation, server load, and network response size.

## 5. When Does Redis Transition from `listpack` to `hashtable`?

On Redis versions using this encoding, two common configuration parameters are:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

In many Redis 7.x/8.x releases, typical defaults are:

```text
hash-max-listpack-entries = 512
hash-max-listpack-value   = 64
```

These are **common configuration thresholds**, not fixed rules across all servers. Managed providers, Redis versions, custom configs, or extra Hash features can change actual behavior. `CONFIG GET` may also be restricted by ACLs or managed services.

- **`hash-max-listpack-entries`**: maximum number of field–value pairs allowed for a Hash to remain eligible for compact encoding. Exceeding this count can trigger conversion to `hashtable`.
- **`hash-max-listpack-value`**: size limit **in bytes** of **any individual field name or value** to remain eligible for compact storage. It is neither a limit on total Hash bytes nor solely on value length.
- Exceeding **either** threshold can cause Redis to convert the encoding; both do not have to be exceeded simultaneously.

For example, with a 64-byte value threshold, a single value longer than 64 bytes can turn a compact Hash into a `hashtable`, even if the Hash has only two fields.

```redis
HSET lab:hash:wide id "42"
OBJECT ENCODING lab:hash:wide
HSET lab:hash:wide description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:hash:wide description
OBJECT ENCODING lab:hash:wide
```

Under those assumed defaults and an initial `listpack` encoding, `OBJECT ENCODING` after adding `description` normally switches to `hashtable`. Use `HSTRLEN` to inspect byte length of a value rather than eyeballing character count.

### One-Way Conversion and the Effect of Deleting Fields

In many Redis implementations, once a Hash converts from a compact structure to `hashtable`, removing fields with `HDEL` **does not automatically convert it back to `listpack`**. Consequently, a Hash left with very few fields can still consume more memory than a newly created Hash with identical contents.

```redis
HDEL lab:hash:wide description
HLEN lab:hash:wide
OBJECT ENCODING lab:hash:wide
```

Changing threshold settings also does not guarantee existing Hashes are immediately re-encoded. When evaluating memory savings, measure on **real data, real versions, and post-update steady state**, not just from final field counts.

Rebuilding a Hash solely to change its encoding involves considerations around values, TTL, concurrency, and cutover timing. Do not rebuild all production keys under live traffic merely to save a few bytes without measured justification.

## 6. How Do Field Name and Value Sizes Matter?

**Field names are stored data too.** Repeating very long field names across millions of Hashes can consume substantial memory, even if each value is only a few bytes.

Suppose an application stores 1,000,000 profiles:

| Field naming style | Example | Observation |
| --- | --- | --- |
| Short, clear names | `name`, `age`, `city` | Few bytes; easy to read and maintain. |
| Unnecessarily long names | `customer_primary_display_name` | Repeated across all Hashes and may exceed thresholds. |
| Overly abbreviated codes | `n`, `a`, `c` | Saves extra bytes but hurts readability and complicates schema changes. |
| Large values | `description` holding multi-KB text | Can negate compact storage; inflates full-Hash reads. |

With **10 fields**, average name **12 bytes**, and average value **30 bytes**, raw payload alone is roughly:

```text
10 x (12 + 30) = 420 bytes/Hash
1,000,000 Hashes x 420 bytes = 420,000,000 bytes raw payload
```

That is **not yet total Redis RAM usage**. You also have key names, Redis object structs, listpack/dict metadata, allocator overhead, hash table buckets, TTL (if set), and server operational overhead. Conversely, some numeric values may encode more compactly than their initial byte strings. Use rough math only to estimate trends, not for final production capacity sizing.

### `HSTRLEN` Measures the Value, Not the Field Name

```redis
HSET lab:hash:length text "Viet Nam" greeting "Xin chào"
HSTRLEN lab:hash:length text
HSTRLEN lab:hash:length greeting
HSTRLEN lab:hash:length missing
```

`HSTRLEN key field` returns **the byte count of the field's value**; if the field or key does not exist, it returns `0`. It does **not** return the field name's length, nor does it count perceived Unicode characters. For instance, `"Xin chào"` in UTF-8 takes more bytes than characters because of the Vietnamese diacritic.

Large field names must be measured in bytes (e.g., UTF-8 bytes) from client/key-generation inputs, since `HSTRLEN` does not report field-name length.

### Numeric Fields and Counters

```redis
HSET lab:hash:counters views 100 likes 2
HINCRBY lab:hash:counters views 1
HINCRBY lab:hash:counters likes 5
```

A Redis Hash can hold integer-formatted values for use with `HINCRBY`, though they are still **fields inside a Hash**, not separate Redis keys. Compact encodings may store integer representations more efficiently; do not assume exact savings ratios without measuring.

## 7. Measuring Memory Cost with Redis Commands

### Step 1: Identify Actual Version and Configuration

On a test Redis instance with appropriate permissions:

```redis
INFO server
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

Note the Redis version, provider if applicable, the two threshold values, and whether any enabled features affect Hash layout. If `CONFIG GET` is denied, record the permission limit rather than assuming default settings.

### Step 2: Create a Small Hash for Baseline

```redis
HSET lab:hash:small id "42" name "An" active "1"
TYPE lab:hash:small
HLEN lab:hash:small
OBJECT ENCODING lab:hash:small
MEMORY USAGE lab:hash:small SAMPLES 0
```

- `HLEN` is the current field count.
- `OBJECT ENCODING` reveals the internal storage representation for that key.
- `MEMORY USAGE key` returns the **estimated memory bytes allocated by Redis** for the key, its value, and related overhead. For multi-element structures, `SAMPLES 0` inspects all nested entries when estimating; inspection can cost extra CPU.
- `MEMORY USAGE` returns `nil` if the key does not exist; do not confuse that measurement with process RSS or total capacity required.

`MEMORY USAGE` was added in Redis 4.0. If the environment restricts memory inspection commands, note that limitation instead of treating a missing measurement as 0 bytes.

### Step 3: Change One Factor to Observe Encoding Shifts

```redis
HSET lab:hash:long id "42"
MEMORY USAGE lab:hash:long SAMPLES 0
OBJECT ENCODING lab:hash:long
HSET lab:hash:long description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:hash:long description
OBJECT ENCODING lab:hash:long
MEMORY USAGE lab:hash:long SAMPLES 0
```

If encoding switches from `listpack` to `hashtable`, separate two drivers of the `MEMORY USAGE` increase: **the payload itself became larger**, and **structural overhead changed**. For a fair comparison, create another Hash with the same contents but a different mutation history, or run multiple samples and measure after both reach steady state.

### Step 4: Check Server-Wide Memory Metrics

```redis
INFO memory
INFO keyspace
```

`INFO memory` reports `used_memory`, `used_memory_rss`, `mem_fragmentation_ratio`, and other version-dependent details. `INFO keyspace` reports key statistics per database. Together they show server-level trends, though they do not tell you how many bytes a single specific field consumes.

| Measurement | Scope | Do not misinterpret as |
| --- | --- | --- |
| `HLEN key` | Number of fields in one Hash. | Byte size of the Hash. |
| `HSTRLEN key field` | Byte length of **the field's value**. | Total bytes of field + value + overhead. |
| `OBJECT ENCODING key` | Internal encoding name currently used by Redis. | A promise that the encoding will never change. |
| `MEMORY USAGE key` | Estimated Redis memory for the key and value. | Total physical RAM / persistence cost of that key alone. |
| `INFO memory` | Server-wide memory statistics. | Exact cost of one individual Hash. |

**Measurement tip:** compare multiple Hashes with the same fields and values, varying only field length or field count; record version and encoding, then compute per-object memory differences. Measure across multiple scales, because hash table buckets, allocators, and rehashing create step jumps rather than smooth linear growth.

## 8. One Large Hash or Multiple Separate Strings?

Two ways to model a profile:

```text
Option A: one Redis Hash
  key = user:42
  fields = name, age, city, status

Option B: multiple Redis Strings
  user:42:name
  user:42:age
  user:42:city
  user:42:status
```

A small Hash can save memory because it needs **only one Redis key** and shares key-level metadata, while also reducing command counts when reading/writing several fields together (multi-pair `HSET`, `HMGET`). However, Option B allows independent TTLs, per-key permissions, and per-key routing flexibility in certain workloads.

| Requirement | One Hash | Multiple Strings |
| --- | --- | --- |
| Many small attributes, shared lifecycle | Usually advantageous. | More key names and metadata. |
| Reading a few attributes | `HGET`/`HMGET`. | `GET`/`MGET`, mind hash slot limits in Cluster. |
| Reading the entire object | `HGETALL` fits small/medium Hashes. | Must fetch multiple keys; can be more complex. |
| Whole-object TTL | `EXPIRE user:42 ...`. | Set TTL on every key. |
| Different TTLs per field | Depends on Hash field expiration in deployed version; not available in all Redis releases. | Individual keys can have distinct TTLs. |
| Very large fields or unbounded growth | Risks memory/latency spikes on one key. | Can split structures and bound per real access pattern. |
| Cluster distribution | Entire Hash resides on **one key's** slot. | Keys can spread across slots if designed appropriately. |

### Key-Level TTL vs. Field-Level TTL

In traditional Redis, `EXPIRE user:42 300` sets a TTL **for the whole Hash**, not for one specific field. When the key expires, all fields expire. Newer Redis versions offer per-field expiration commands (such as `HEXPIRE` on supported versions), yet availability and associated overhead must be verified on **your actual server**; do not assume every Redis 6/7 deployment supports them.

If independent per-field TTLs are needed on older systems, consider splitting into separate keys; otherwise the application must store and check field expiration timestamps manually alongside cleanup logic, which adds complexity.

### Large Hashes and Hot Access

A Hash with tens of thousands of fields can become a **big key**. Even though `HGET` fetches a single field, an `HGETALL` produces a massive response, spiking bandwidth and processing time. If all traffic converges on one key, it can become a **hot key**, causing uneven load across Redis Cluster nodes.

Do not merge all data for a customer, a tenant, or the entire application into one giant Hash merely to save key metadata overhead. Partition by entity or real access group, bound maximum field counts, and plan for growth.

## 9. Impact on Hash Command Costs

| Command | Primary work | Performance notes |
| --- | --- | --- |
| `HGET key field` | Locate and return one field. | May scan in listpack; near `O(1)` average hash lookup in hashtable. |
| `HSET key field value` | Add/modify one field. | May grow compact buffer or trigger encoding conversion. |
| `HDEL key field [field ...]` | Remove specified fields. | Do not assume deletion automatically reverts encoding to compact form. |
| `HMGET key field [field ...]` | Read known subset of fields. | Work and reply size scale with requested field count. |
| `HGETALL key` | Return all field–value pairs. | Work and returned data scale with total fields; caution with big keys. |
| `HLEN key` | Return field count. | Does not reflect memory usage. |
| `HSCAN key cursor` | Incrementally scan fields/values. | Must handle cursor, duplicate entries, and concurrent edits; not a snapshot. |
| `HINCRBY key field n` | Increment integer field. | Suited for grouped counters; watch single-key write contention. |

`HSCAN` avoids reading a huge Hash in one response. Typically you keep calling with the returned cursor until it returns `0`; `COUNT` is only a hint. On compact-encoded Hashes, the first call may return many or all entries despite a small `COUNT` because the scan algorithm optimizes for the encoding. Therefore, Hash sizes should still be bounded by design.

```redis
HSCAN user:42 0 COUNT 10
HMGET user:42 name age
```

For production diagnostics, measure high-percentile latency, response sizes, field counts, and Redis load. Do not draw conclusions solely because `HGET` is described as fast in average complexity.

## 10. Practical Hash Design for Java Applications

Example Java service storing a user profile in a Hash:

```text
Key:  profile:user:42
Fields:
  name   -> "An"
  city   -> "Ha Noi"
  level  -> "3"
```

With Lettuce, the application can write multiple fields with `HSET`, read selectively, and set a whole-key TTL:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

public class HashMemoryExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:profile:user:42";

            redis.hset(key, Map.of(
                    "name", "An",
                    "city", "Ha Noi",
                    "level", "3"
            ));
            redis.expire(key, 300);

            String name = redis.hget(key, "name");
            Long fields = redis.hlen(key);
            System.out.println("name=" + name + ", fields=" + fields);
        } finally {
            client.shutdown();
        }
    }
}
```

This example uses modern Java and the Lettuce API; adapt library version, security/TLS configuration, connection pooling, and error handling for real deployments. To measure allocated bytes, run `MEMORY USAGE lab:profile:user:42` via `redis-cli` on the same server if permitted—do not embed diagnostic commands into every application request.

**Design guidelines:**

1. Group fields that are frequently accessed together and share the same lifecycle into one Hash.
2. Use short yet readable field names; pay attention to **byte** size and encoding in the Java client.
3. Do not store huge documents inside a field just because they logically belong to the entity; consider a separate key for data with starkly different sizes and access patterns.
4. Monitor `HLEN`, value sizes, `MEMORY USAGE`, and latency with realistic data samples before tuning thresholds.
5. Set TTL for the whole Hash—or per field if supported by your server—to prevent unintended indefinite retention.
6. In Redis Cluster, a Hash is **one key and one hash slot**; do not expect fields of the same Hash to spread across different nodes.

## 11. Common Issues and Diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Hash has only a few fields yet `OBJECT ENCODING` is `hashtable`. | Previously exceeded threshold; long field name/value; different config or version. | Inspect write history if available, `CONFIG GET`, `HSTRLEN`, `OBJECT ENCODING`. |
| Adding one field causes a sudden memory jump. | Crossed field-count or byte threshold triggering structural conversion; or allocator/hash-table resize. | Measure before/after with `MEMORY USAGE`, inspect encoding. |
| Deleting many fields with `HDEL` barely reduces memory. | Encoding does not automatically revert to compact; allocator retains arenas; Hash retains overhead. | Inspect `OBJECT ENCODING`, `MEMORY USAGE`, `INFO memory`. |
| `HSTRLEN` differs from Java String character length. | Redis measures bytes; UTF-8 uses multiple bytes for some characters. | Compare UTF-8 byte lengths, not visible character count. |
| `MEMORY USAGE` does not match RSS delta. | RSS also includes allocator pools, fragmentation, and other server components. | Correlate with `INFO memory` and sample over time. |
| `HGETALL` causes high latency or huge replies. | Hash has too many fields or large values. | Fetch only needed fields with `HMGET`; consider key partitioning. |
| `CONFIG GET` or `MEMORY USAGE` returns `NOPERM`. | ACL or managed service restricts diagnostic commands. | Use an authorized monitoring account; do not overly broaden app permissions. |
| One long value ruins compact storage for the whole Hash. | Threshold checks each field name **or** value. | Split out large blobs, check thresholds, and re-measure with real samples. |
| Using Hash TTL when wanting to expire just one field. | `EXPIRE` applies to the entire key. | Check field-expiration support on your version or split into separate keys. |

## 12. Hands-On Lab: Verifying Encoding and Memory

Run on a **test Redis instance**, avoiding keys that collide with valuable data. The goal is observation, not hitting an exact fixed byte number.

### Lab A: Measuring a Small Hash

```redis
HSET lab:exercise:small f1 "1" f2 "2" f3 "3"
HLEN lab:exercise:small
OBJECT ENCODING lab:exercise:small
MEMORY USAGE lab:exercise:small SAMPLES 0
```

Record field count, encoding name, and byte usage. Try adding short fields with `HSET`; after each addition, inspect `HLEN` and `MEMORY USAGE`. If `MEMORY USAGE` is restricted, observe the permitted commands and note the lab limitation.

### Lab B: Varying Value Length

```redis
HSET lab:exercise:wide f1 "1"
OBJECT ENCODING lab:exercise:wide
HSET lab:exercise:wide description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:exercise:wide description
OBJECT ENCODING lab:exercise:wide
MEMORY USAGE lab:exercise:wide SAMPLES 0
```

Compare the value length against the server's `hash-max-listpack-value`. Why can adding just one field switch the encoding? If the server's actual threshold differs from 64 bytes, adjust your test payload according to the observed config rather than assuming the example must always convert.

### Lab C: Deleting the Field and Checking Whether Encoding Reverts

```redis
HDEL lab:exercise:wide description
HLEN lab:exercise:wide
OBJECT ENCODING lab:exercise:wide
MEMORY USAGE lab:exercise:wide SAMPLES 0
```

Compare against a fresh Hash containing only `f1 = 1`. Based on the results, explain why **two Hashes with identical logical content can have different memory costs** if their mutation histories produced different internal structures.

### Lab D: Making a Design Decision

A Java service needs to store 1 million objects, each with 8 short fields and one 2 KB `description` field. Propose at least two options:

- Keep all fields in the same Hash.
- Put the small fields in a Hash and store `description` under a separate key.

Compare key counts, ability to preserve compact encoding, TTL, read command counts, latency when loading the full object, and data distribution under Cluster. Do not declare one option universally more memory-efficient without measuring on the actual workload.

### Self-Assessment Questions

1. Why does `TYPE key` still return `hash` when `OBJECT ENCODING key` changes from `listpack` to `hashtable`?
2. How do the two thresholds `hash-max-listpack-entries` and `hash-max-listpack-value` differ?
3. Does a value with 30 Unicode characters always occupy 30 bytes?
4. Does `HSTRLEN` measure the byte length of the field name?
5. Why might deleting fields fail to revert encoding back to `listpack`?
6. What different questions do `HLEN` and `MEMORY USAGE` answer?
7. Why can a very large Hash cause problems for `HGETALL` or in Redis Cluster?
8. If different TTLs are required per attribute, what must you verify before picking a single Hash?
9. Why is there no single fixed overhead formula across all Redis versions and all Hash payloads?

## 13. Conclusion

A Redis Hash is one data type at the command layer, while its internal storage depends on **field count, byte sizes of fields and values, configuration, and server version**. Compact encodings such as `listpack` cut overhead across many small objects; `hashtable` supports lookups and updates at larger scales while typically consuming more structural memory.

For system design and Java applications, size Hashes around how data is accessed and expired, then verify with `OBJECT ENCODING`, `HLEN`, `HSTRLEN`, `MEMORY USAGE`, and server-wide memory stats. Check **Hash growth history**, concurrent access patterns, big-key risks, and hash-slot distribution limits rather than optimizing solely on visible field counts.
