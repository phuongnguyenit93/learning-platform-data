# HKEYS, HVALS, and HSCAN: Iterating Fields in a Redis Hash

A Redis Hash is a data structure that stores **multiple field–value pairs under a single key**. It is suitable for storing user attributes, object configurations, metrics per label, or small state maps that need field-level reads and updates. Three common commands for inspecting Hash contents are **`HKEYS`**, **`HVALS`**, and **`HSCAN`**.

In the **Hash** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, understanding these commands helps you pick the right reading pattern, avoid oversized command responses, and design iteration workflows resilient to concurrent mutations. This knowledge connects directly to key design, Redis memory, performance, TTL, Redis Cluster, and calling commands from a Java client.

**Learning objectives:** after this lesson, you will be able to:

1. Distinguish fetching **field names**, fetching **field values**, and iterating **field–value pairs via a cursor**.
2. Use `HKEYS`, `HVALS`, and `HSCAN` accurately with `MATCH`, `COUNT`, and `NOVALUES` (when supported by the Redis version).
3. Explain why `HSCAN` does not produce a consistent snapshot and why `COUNT` is not a fixed page size.
4. Choose the right traversal strategy for small Hashes, large Hashes, high-throughput systems, and Java programs.

## 1. Reviewing the Redis Hash Model

A Hash looks like:

```text
Key: app:user:42
  name        -> "Lan"
  email       -> "lan@example.test"
  plan        -> "pro"
  login_count -> "12"
  pref:theme  -> "dark"
  pref:lang   -> "vi"
```

`app:user:42` is the **Redis key**; `name`, `email`, `plan`, etc. are **fields** inside that Hash. Each field's value is represented as a byte string; fields themselves can also contain non-text bytes depending on client encoding.

Create practice data on a dedicated Redis instance:

```bash
redis-cli DEL app:user:42
redis-cli HSET app:user:42 name Lan email lan@example.test plan pro login_count 12 pref:theme dark pref:lang vi
redis-cli TYPE app:user:42
redis-cli HLEN app:user:42
redis-cli HGET app:user:42 name
redis-cli HMGET app:user:42 name plan
```

Key results:

- `TYPE` returns `hash`.
- `HLEN` returns **6** because the Hash has six fields.
- `HGET ... name` returns `Lan`.
- `HMGET ... name plan` returns `Lan` and `pro` respectively.

**Do not confuse key names with field names:** `SCAN` iterates keys across the Redis database; `HSCAN app:user:42 ...` iterates fields belonging to **one specific Hash**.

## 2. HKEYS: Fetching All Field Names

Syntax:

```text
HKEYS key
```

Example:

```bash
redis-cli HKEYS app:user:42
```

Illustrative output (order may vary):

```text
1) "name"
2) "email"
3) "plan"
4) "login_count"
5) "pref:theme"
6) "pref:lang"
```

`HKEYS` returns only **field names**, without their corresponding values. This is useful when:

- You need to know which attributes a small Hash currently holds.
- You want to inspect the flexible schema of data in Redis.
- You are building internal debugging tools or inspecting an object with few fields.

**Complexity:** O(N), where N is the number of fields in the Hash. Redis must gather all field names and send the result back to the client in a single response; network bytes transferred also depend on field name lengths.

For a Hash with 20 small fields, `HKEYS` is usually simple and appropriate. For a Hash with hundreds of thousands or millions of fields, it creates a **huge response** and can keep the Redis command execution thread busy while assembling the reply. Consider `HSCAN` instead.

## 3. HVALS: Fetching All Field Values

Syntax:

```text
HVALS key
```

Example:

```bash
redis-cli HVALS app:user:42
```

Illustrative output (order not guaranteed):

```text
1) "Lan"
2) "lan@example.test"
3) "pro"
4) "12"
5) "dark"
6) "vi"
```

`HVALS` returns **values** without accompanying field names. That has two consequences:

1. Values can contain **duplicates**. If two fields both store `enabled`, the output still includes two `enabled` entries. `HVALS` does not deduplicate.
2. Without field names, the client **cannot tell which value belongs to which field** from `HVALS` output alone.

`HVALS` is useful when you only need the collection of values from a small Hash, such as internal aggregations that do not depend on field names. If processing requires both fields and values, prefer `HGETALL` for small Hashes or `HSCAN` for large Hashes.

**Complexity:** O(N) by field count. Beyond iteration cost, individual value sizes determine how much data is copied and transmitted. A Hash with few fields but multi-megabyte values can still generate a heavy response.

### Do Not Zip HKEYS and HVALS to Build a Map

An **unsafe pattern based on false assumptions**:

```text
fields = HKEYS app:user:42
values = HVALS app:user:42
for i in 0..n:
    result[fields[i]] = values[i]  # DO NOT DO THIS
```

Redis provides no ordering guarantee for fields/values across **two separate commands**. The Hash can also be modified by another client between the two calls. Even if results appear to align in a test, logic relying on index-based zipping is brittle.

If you need field–value pairs, use:

```bash
redis-cli HGETALL app:user:42
```

`HGETALL` returns both fields and values in **one response**, though it is still O(N) and carries the risk of large responses. For large Hashes, `HSCAN` enables incremental processing.

## 4. Quick Comparison of HKEYS, HVALS, HGETALL, HLEN, and HSCAN

| Command | Returned content | Typical complexity | When to use |
| --- | --- | --- | --- |
| `HLEN key` | Field count | O(1) | Check Hash size without fetching data |
| `HGET key field` | Value of one field | O(1) average | Exact field to read is already known |
| `HMGET key f1 f2` | Requested values | O(M) for M requested fields | A specific subset of fields is needed |
| `HKEYS key` | **All field names** | O(N) | Small Hash, only field list needed |
| `HVALS key` | **All values** | O(N) | Small Hash, only values needed |
| `HGETALL key` | **All field/value pairs** | O(N) | Small Hash, entire object needed |
| `HSCAN key cursor ...` | A batch of field/value pairs plus next cursor | Usually O(1) per call; O(N) full scan | Large Hash, incremental processing |

N is the number of fields in the Hash. These complexities are algorithmic models and **do not capture the full latency picture**: payload size, network RTT, serialization CPU, and client RAM also matter.

Practical rule of thumb: **known fields → `HGET`/`HMGET`; need full small Hash → `HGETALL`; need only names/values of small Hash → `HKEYS`/`HVALS`; need to traverse a large Hash → `HSCAN`.**

## 5. HSCAN: Cursor-Based Hash Traversal

Common syntax:

```text
HSCAN key cursor [MATCH pattern] [COUNT count] [NOVALUES]
```

Where:

- `key`: name of the **Hash** to scan.
- `cursor`: continuation position returned by Redis, **not a field index**.
- `MATCH pattern`: filter pattern for **field names**, using Redis glob-style rules.
- `COUNT count`: hint for the amount of work Redis should perform per call; **does not guarantee the exact number of returned pairs**.
- `NOVALUES`: on supported versions, returns only field names without transmitting values.

**Compatibility:** `HSCAN` has been supported since Redis 2.8; `NOVALUES` was added in Redis 7.4. When using older Redis versions or managed services, verify the server version before passing `NOVALUES`; if unsupported, Redis may return a syntax error.

### 5.1. Performing a Minimal Scan Loop

Start with cursor `0`:

```bash
redis-cli HSCAN app:user:42 0
```

A RESP2 reply has two main parts:

```text
1) "0"
2) 1) "name"
   2) "Lan"
   3) "email"
   4) "lan@example.test"
   5) "plan"
   6) "pro"
   ...
```

This is **illustrative output**, not a fixed order or element count. The first part is the **next cursor**; the second part contains **field, value** pairs. If the next cursor is not `0`, the client must call again:

```text
HSCAN app:user:42 <returned_cursor>
```

When the server returns cursor `0`, one full scan pass is **complete**. Each call may return 0 pairs, a few pairs, or many pairs; do not stop merely because a batch is empty.

### 5.2. Proper Cursor Loop

```mermaid
flowchart TD
    A["Start: cursor = 0"] --> B["HSCAN hash cursor [MATCH ...] [COUNT ...]"]
    B --> C["Receive nextCursor and field/value pairs"]
    C --> D["Process batch data; allow empty batch"]
    D --> E{"nextCursor = 0?"}
    E -->|No| F["cursor = nextCursor"]
    F --> B
    E -->|Yes| G["Finish one scan pass"]
```

Pseudocode:

```text
cursor = "0"
do:
    nextCursor, fieldValuePairs = HSCAN(hashKey, cursor)
    for (field, value) in fieldValuePairs:
        process(field, value)
    cursor = nextCursor
while cursor != "0"
```

**Do not increment the cursor yourself** (such as `cursor + 1`), do not treat it as a list offset, and do not use it as a page number like `page=2`. Redis defines the cursor as an **opaque token**; the client simply stores and passes back the exact value Redis returned.

## 6. MATCH: Filtering by Field Name

Suppose Hash `app:user:42` has two fields `pref:theme` and `pref:lang`. To retrieve only fields in the `pref:` group:

```bash
redis-cli HSCAN app:user:42 0 MATCH 'pref:*' COUNT 100
```

Illustrative result:

```text
1) "0"
2) 1) "pref:theme"
   2) "dark"
   3) "pref:lang"
   4) "vi"
```

The pattern `pref:*` matches **field names**, not values. `*` matches multiple characters, `?` matches one character, and Redis-supported character classes can be used. Wrap patterns in quotes in your shell to prevent shell glob expansion of `*`.

Important distinctions:

- `MATCH 'pref:*'` **does not** filter Redis keys starting with `pref:`. It only filters fields inside Hash `app:user:42`.
- `MATCH` is generally applied **after** the corresponding data slice has been traversed in each internal step. It is not a prefix lookup index and does not guarantee CPU savings proportional to fewer returned results.
- A single call can return an **empty list** even when matching fields remain in later steps. You must still continue until cursor `0`.
- Redis does not guarantee result ordering by field name. If alphabetical order is needed, sort in the application after collecting the data; for large datasets, watch client memory.

Example with a configuration Hash:

```bash
redis-cli HSET app:config:42 service:timeout 1000 service:retries 3 ui:lang vi ui:theme dark
redis-cli HSCAN app:config:42 0 MATCH 'service:*' COUNT 20
```

The pattern finds fields with prefix `service:` as they are scanned. If you need to look up one specific field, `HGET app:config:42 service:timeout` is simpler than scanning the entire Hash.

## 7. COUNT: Work Hint, Not Page Size

`COUNT` is commonly used to tune the amount of work per command:

```bash
redis-cli HSCAN app:user:42 0 COUNT 10
redis-cli HSCAN app:user:42 0 COUNT 100
```

Notes:

1. `COUNT 10` **does not force** Redis to return exactly 10 field–value pairs.
2. `COUNT 100` neither guarantees returning 100 pairs nor guarantees a small response if each value is very large.
3. Small Hashes may use a compact internal encoding; when scanning that encoding, Redis may return **all fields in a single HSCAN call** regardless of a small COUNT.
4. `MATCH` can cause far fewer results than the COUNT hint because examined entries do not match the pattern.
5. An overly large COUNT can raise CPU usage, per-command latency, and response size, negating the benefits of incremental traversal.

Theoretically, `HSCAN` is typically **O(1) per call** and **O(N) for a complete scan pass**. However, that is not a hard time-bound guarantee; Hashes using a compact representation can force a single call to read many elements.

### Choosing COUNT in Practice

There is no single optimal COUNT for every system. Start with a moderate value in a test environment, such as `COUNT 100` or `COUNT 500`, and measure:

- p95/p99 Redis command execution time and application latency.
- Response payload size, network bandwidth, and number of round trips.
- CPU usage and impact on other read/write requests.
- Sustained throughput while the Hash continues receiving updates.

If downstream processing is slow, bound **parallel item processing** and apply backpressure; increasing COUNT indefinitely will not speed up work linearly.

## 8. NOVALUES: Scanning Fields Without Transferring Values

On Redis **7.4 and later**, the `NOVALUES` option is supported in `HSCAN`:

```bash
redis-cli HSCAN app:user:42 0 MATCH 'pref:*' COUNT 100 NOVALUES
```

Unlike default `HSCAN`, the result contains only a list of **field names** instead of `field, value` pairs; the cursor must still be handled the same way.

Suitable use cases:

- Scanning field names matching a pattern when values are not needed.
- Reducing transfer volume when values are very large and you only need to check field presence or attribute names.
- Iterating field names in multiple batches instead of fetching all at once with `HKEYS`.

Do not treat `NOVALUES` as identical to `HKEYS` at the protocol level: `HKEYS` returns an **entire array of fields in one reply**, whereas `HSCAN ... NOVALUES` still uses a **cursor** and may return duplicate fields across a pass.

If your Redis version does not yet support `NOVALUES`, you can run `HSCAN` and discard values on the client side. That preserves incremental traversal, though it **still transfers values over the network**, so it lacks the same bandwidth benefit.

## 9. HSCAN Is Not a Snapshot and Can Return Duplicates

`HSCAN` is designed for incremental iteration, **not** for capturing an immutable snapshot of a Hash. When another client executes `HSET`, `HDEL`, or mutates the Hash structure mid-scan, the observed field list may not match the state of the Hash at any single point in time.

Key semantics of the SCAN command family:

- A full scan pass may **return the same element multiple times**. Consumers must tolerate duplicates.
- Elements that **exist continuously from the start to the end of the pass** are guaranteed to be returned at least once, under normal full-scan operating conditions.
- Elements added, deleted, or modified during the scan may or may not be seen; **there is no snapshot isolation**.
- The number of calls needed to return to cursor `0` is not fixed. On rapidly growing data, a scan pass may struggle to finish in bounded time.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Redis Hash
    participant W as Another Writer
    C->>R: HSCAN hash 0 COUNT 2
    R-->>C: cursor=17; fields A, B
    W->>R: HSET hash C newValue
    W->>R: HDEL hash B
    C->>R: HSCAN hash 17 COUNT 2
    R-->>C: cursor=0; some remaining fields
    Note over C,R: No guarantee this is a point-in-time snapshot
```

The diagram is illustrative and does not predict specific cursors or fields Redis will return. Therefore, if the consumer is:

- **Computing statistics:** decide whether approximate results are acceptable or a consistent snapshot/lock is needed.
- **Sending notifications:** prevent sending duplicates when HSCAN returns the same field twice.
- **Performing bulk deletion:** consider how mutating the Hash during iteration affects goals and guarantees; you may need to separate listing and processing phases.
- **Financial reconciliation:** never use an `HSCAN` pass as a consistent source of truth for business decisions demanding high accuracy and durability.

### Designing a Duplicate-Tolerant Consumer

One pattern:

```text
for each (field, value) in batches:
    if field not processed in this run:
        process(field, value)
        mark field as processed
```

This helps when batches may contain duplicates, though it uses RAM to track `processed`. In large systems, design **idempotency** at the destination write, job-level markers, or appropriate chunked processing. If the latest value is needed, re-read `HGET key field` immediately before a critical action—though standalone `HGET` does not form a transaction around the entire workflow either.

## 10. Non-Existent Hash or Wrong Key Type

Create a String key and test error behavior:

```bash
redis-cli SET app:not-a-hash "text"
redis-cli HKEYS app:not-a-hash
redis-cli HVALS app:not-a-hash
redis-cli HSCAN app:not-a-hash 0
```

All three Hash read commands can return a **`WRONGTYPE`** error because the key exists with a non-Hash data type.

For a non-existent Hash:

```bash
redis-cli HKEYS app:missing-hash
redis-cli HVALS app:missing-hash
redis-cli HSCAN app:missing-hash 0
```

Typically:

- `HKEYS` returns an empty result set.
- `HVALS` returns an empty result set.
- `HSCAN` returns cursor `0` and an empty batch.

If all fields are removed by `HDEL`, Redis removes the empty Hash key itself; the commands above still return empty results matching non-existent key semantics.

To inspect:

```bash
redis-cli TYPE app:user:42
redis-cli EXISTS app:user:42
redis-cli HLEN app:user:42
```

## 11. Java: Cursor-Based Hash Traversal with Spring Data Redis

When a Java application uses Redis to manage profiles, configurations, or metrics, libraries like Lettuce, Jedis, and Spring Data Redis typically provide APIs corresponding to `HSCAN`. Do not manually parse `redis-cli` text output or split RESP bytes on newlines, because fields/values can contain special bytes.

Example using `StringRedisTemplate` and `ScanOptions`:

```java
import java.util.Map;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class HashFieldReader {
    private final StringRedisTemplate redis;

    public HashFieldReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void printPreferenceFields() {
        ScanOptions options = ScanOptions.scanOptions()
            .match("pref:*")
            .count(100)
            .build();

        // The scan API manages the HSCAN cursor internally.
        // Always close Cursor to release associated resources.
        try (Cursor<Map.Entry<Object, Object>> cursor =
                 redis.opsForHash().scan("app:user:42", options)) {
            while (cursor.hasNext()) {
                Map.Entry<Object, Object> entry = cursor.next();
                String field = (String) entry.getKey();
                String value = (String) entry.getValue();
                System.out.printf("%s = %s%n", field, value);
            }
        }
    }
}
```

Key points:

1. `ScanOptions.match("pref:*")` applies only to field names within the Hash being scanned.
2. `ScanOptions.count(100)` is a hint per HSCAN call, not a guarantee of 100 fields per call.
3. `Cursor` handles sending subsequent cursors through the library; the application does not increment cursor numbers.
4. `try-with-resources` closes the cursor even if the loop throws an exception or exits early.
5. This example uses `StringRedisTemplate` to decode fields and values as Strings; with a `RedisTemplate` using different serializers or binary data, handle types appropriately rather than casting blindly to `String`.

This code illustrates **the traversal mechanism**. In production implementations, use a supported Spring Data Redis version, handle connection errors/retries, bound items processed per job, avoid logging personal data, and monitor Redis load during scans.

### Why Not Use `keys()` or Load Everything into a Java Collection?

`redis.keys("app:*")`, where enabled, runs `KEYS` across the keyspace and is completely different from `HSCAN` within a single Hash; on large databases, it risks blocking Redis.

Similarly, `redis.opsForHash().entries("app:user:42")` loads the entire Hash into a Java `Map`, which is fine for small datasets but unsuitable for huge Hashes. `scan(...)` allows incremental consumption, though total item count and processing time can still be substantial.

### When Only Specific Fields Are Needed

```java
String name = (String) redis.opsForHash().get("app:user:42", "name");

// Fetch only the needed fields instead of reading the whole Hash.
java.util.List<Object> values =
    redis.opsForHash().multiGet("app:user:42",
        java.util.List.of("name", "plan"));
```

Here, `HGET`/`HMGET` is usually a better choice than any `HSCAN` loop when the application knows the exact fields to read upfront. `List.of` requires Java 9 or later; on older Java versions, build the list compatibly.

## 12. Performance Strategy and Data Design

### 12.1. Why Are HKEYS/HVALS Dangerous on Large Hashes?

Suppose a Hash contains 500,000 fields, each averaging 400 bytes in value size:

- `HKEYS` must build a response holding all 500,000 field names.
- `HVALS` must return all 500,000 values; the value payload alone reaches hundreds of megabytes.
- `HGETALL` must return both fields and values, creating an even larger payload.
- `HSCAN` splits the work across multiple commands, bounding most batch responses and letting the client process incrementally.

These figures only illustrate scale; actual overhead depends on serializers, field names, RESP framing, and data characteristics. `HSCAN` **does not eliminate the total work** of traversing N fields—it only spreads that work out over time.

### 12.2. Do Not Turn One Hash into an Unbounded "Sub-Database"

All fields of a Hash reside in **the same Redis key**. A Hash with millions of fields is not automatically split across multiple slots in Redis Cluster: the key is assigned to one hash slot like any other key.

Therefore, an enormous Hash can cause:

- Uneven data distribution across Cluster nodes.
- Hot key bottlenecks when many clients update the same Hash.
- Difficulty managing capacity, key-level TTL, backups, and background job durations.
- Heavy processing costs for full-traversal commands or multi-megabyte transfers.

Solutions may include sharding Hashes by user/date/entity group, bounding field counts per key, or using storage systems with proper querying and indexing capabilities. However, splitting a Hash into multiple keys also increases key-name overhead and impacts transaction design; benchmark rather than splitting arbitrarily.

### 12.3. TTL and Field Updates

Typically `EXPIRE app:user:42 3600` sets a TTL for **the entire Hash key**. `HSET` and `HDEL` updating fields **do not automatically refresh the key's TTL**. Once the Hash expires, none of its fields remain accessible.

Newer Redis versions include per-field expiration features with their own commands, but they **do not change the semantics of `HKEYS`/`HVALS`/`HSCAN`** in this lesson and require version verification. If the goal is keeping individual attributes alive for separate durations, evaluate an appropriate feature or design instead of assuming `EXPIRE` attaches to individual fields.

### 12.4. Strong Consistency or Exploratory Traversal?

| Goal | Reasonable approach |
| --- | --- |
| Display a small Hash profile | `HMGET`/`HGETALL` |
| Inspect field names while debugging | `HKEYS` if the Hash is small |
| Aggregate values from a small Hash | `HVALS` if field names are unnecessary |
| Batch-process a large Hash, tolerating concurrent changes | `HSCAN` with an idempotent consumer |
| List fields starting with a prefix | `HSCAN ... MATCH 'prefix:*'`; consider `NOVALUES` if version supports it |
| Reports requiring a consistent snapshot/reconciliation | Design a snapshot or use another transactional data source; do not rely on `HSCAN` |
| Look up specific known fields | `HGET`/`HMGET`, avoid scanning |

## 13. Step-by-Step Hands-On on a Lab Redis Instance

The commands below are meant for a **dedicated test Redis instance**, never with real user data.

### Lab A — Distinguish Keys, Values, and Pairs

```bash
redis-cli DEL lab:hash:04
redis-cli HSET lab:hash:04 name Lan region south status active points 10
redis-cli HLEN lab:hash:04
redis-cli HKEYS lab:hash:04
redis-cli HVALS lab:hash:04
redis-cli HGETALL lab:hash:04
```

Record the fields/values and explain why having both `HKEYS` and `HVALS` return four elements **does not allow** reliably zipping them element-by-element into a map.

### Lab B — Cursor-Based Traversal

```bash
redis-cli HSCAN lab:hash:04 0 COUNT 2
```

Record the cursor in the response. If the cursor is not `0`, send next:

```text
HSCAN lab:hash:04 <returned_cursor> COUNT 2
```

Continue until Redis returns `0`. Check whether the first call returned all four fields despite `COUNT 2`; this can happen for small Hashes stored in a compact encoding.

### Lab C — MATCH and Empty Results

```bash
redis-cli HSET lab:hash:04 pref:lang vi pref:theme dark
redis-cli HSCAN lab:hash:04 0 MATCH 'pref:*' COUNT 2
```

Continue iterating from the returned cursor if not yet `0`. Observe whether every `HSCAN` call returns matching fields; explain why an empty batch **does not mean** no matching fields remain.

### Lab D — NOVALUES If Supported by Redis

```bash
# Run only when Redis >= 7.4 and this option is supported
redis-cli HSCAN lab:hash:04 0 MATCH 'pref:*' COUNT 100 NOVALUES
```

Compare the response against `HKEYS` and standard `HSCAN`. The difference is that `NOVALUES` fetches only field names via cursor without transferring values to the client.

### Lab E — Handling a Mutating Hash

While one client iterates with `HSCAN`, another client adds/deletes fields in the same Hash:

```bash
redis-cli HSET lab:hash:04 transient:1 value1
redis-cli HDEL lab:hash:04 region
redis-cli HSET lab:hash:04 status inactive
```

Observe that the scan pass is not a snapshot. Do not rely on one scan pass to establish an "exact" element count while writers continue modifying data; to check the field count at a specific instant, `HLEN` returns the count when that command executes, though it does not lock the Hash against later changes.

## 14. Common Misunderstandings

| Misunderstanding | Reality |
| --- | --- |
| "HKEYS is like SCAN across all Redis keys." | `HKEYS` only lists **field names of one Hash**; `SCAN` iterates the keyspace |
| "HVALS always returns distinct values." | Two fields can hold the same value; output can contain duplicates |
| "Pairing HKEYS[i] with HVALS[i] is valid." | There is no ordering contract across two separate responses |
| "HSCAN 0 COUNT 10 always returns 10 fields." | `COUNT` is a hint, not a fixed element count |
| "HSCAN returning an empty batch means data is finished." | Only a returned cursor of `0` signals scan completion |
| "The cursor is an ordinal position you can increment by 1." | The cursor is an opaque token; pass back the exact value returned by Redis |
| "HSCAN returns each field at most once." | Duplicate fields can occur; consumers need idempotency |
| "MATCH filters value contents." | `MATCH` applies to field names |
| "MATCH uses a prefix index so it only reads matching fields." | No such guarantee; scanning and filtering still consume work |
| "NOVALUES works on every version." | Verify server support, e.g., Redis 7.4+ |
| "HSCAN produces an immutable snapshot." | No snapshot isolation when the Hash is modified during iteration |
| "Cluster automatically distributes fields of a large Hash across nodes." | Redis Cluster distributes by **key**/hash slot, not by field |

## 15. Self-Check Questions and Applied Exercises

1. A Hash has 30 fields. Which command is most suitable if you only want to list **field names**? How does the choice change if the Hash has 3 million fields?
2. Why can `HVALS` not replace `HGETALL` when a client needs to build a field → value Map?
3. Suppose `HSCAN k 0 COUNT 100 MATCH 'pref:*'` returns cursor `27` and an empty batch. Should the client stop or continue? Why?
4. `HSCAN` returns the same field twice during one pass. How would you design the consumer to avoid sending duplicate notifications?
5. A client deletes a field while another client is running `HSCAN`. What can happen to the results? Can it be called a snapshot?
6. How does `HSCAN k 0 NOVALUES` differ from `HKEYS k` in response structure and bandwidth?
7. A Java application only needs `name` and `plan`. Why is `HMGET` more suitable than `HSCAN MATCH`?
8. Why can a Hash with millions of fields create a hot key or skew load in Redis Cluster even when the cluster has many nodes?
9. If a Hash key has a 600-second TTL and the application calls `HSET` to update a field, does the key's expiration automatically reset to a fresh 600 seconds?
10. Propose an implementation for a batch migration over a large Hash that tolerates duplicate cursors, concurrent mutations, connection errors, memory limits, and retry needs.

**Takeaway:** `HKEYS` returns **all field names**, `HVALS` returns **all values**, and `HSCAN` iterates **incrementally via a cursor**, returning field/value pairs by default. For large Hashes, prefer `HSCAN` and properly handle cursors, `MATCH`, `COUNT`, duplicates, and concurrent mutations; when only field names are needed and the Redis version supports it, consider `NOVALUES`. Choose commands based on Hash scale, consistency requirements, and required data rather than always pulling the entire Hash into Java.
