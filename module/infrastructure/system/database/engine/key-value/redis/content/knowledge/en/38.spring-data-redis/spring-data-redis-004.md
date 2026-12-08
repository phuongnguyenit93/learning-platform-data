# ValueOperations, HashOperations, and Data Structures

## 1. Operation Views as Entry Points to Redis Structures

Spring Data Redis provides `RedisTemplate` and operation views to work with specific Redis data types. For example, `opsForValue()` targets Redis Strings, while `opsForHash()` targets Redis Hashes. They map commands and manage connections and serialization, without turning every Redis structure into the same Java object model.

```text
Application code
    ↓
RedisTemplate / StringRedisTemplate
    ├── opsForValue()  → String
    ├── opsForHash()   → Hash
    ├── opsForList()   → List
    ├── opsForSet()    → Set
    ├── opsForZSet()   → Sorted Set
    └── opsForStream() → Streams
    ↓ serializer + connection factory + driver
Redis
```

Obtaining an operation view from a template does not create a key in Redis. Keys are normally created when a write command executes. Calling `opsForValue()` on a key holding a Hash also does not convert it into a String; commands may fail with a type error, or an overwriting command like `SET` may replace the old data altogether.

Spring describes operation views and the role of templates in [Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html).

After this lesson, you will be able to select suitable structures, use `ValueOperations` and `HashOperations` with accurate semantics, coordinate TTLs and serializers, recognize atomicity limits, and avoid unintended full-collection reads.

## 2. Selecting Structures by Required Operations

| Requirement | Structure to Evaluate | Operation View |
|---|---|---|
| Cache a complete payload | String | `ValueOperations` |
| Integer or float counters using Redis arithmetic | String | `ValueOperations` |
| Read/update individual attributes of an object | Hash | `HashOperations` |
| Ordered list allowing duplicate elements | List | `ListOperations` |
| Unique members, membership checks | Set | `SetOperations` |
| Unique members with scores and rank queries | Sorted Set | `ZSetOperations` |
| Event log, ID-based reads, consumer groups | Streams | `StreamOperations` |
| Probabilistic distinct element counting | HyperLogLog | `HyperLogLogOperations` |
| Geospatial coordinate queries | Redis GEO structure | `GeoOperations` |

For instance, a collection of unique tags should not be stuffed into a JSON String just so the application reads the whole string to add or remove items. When frequent membership checks are needed, a Set provides matching operations directly. Conversely, a response cache always read and written as a whole may be simpler as a String containing JSON.

The Redis data structure and serialization format are two separate decisions. A String holding JSON is still a String on the Redis side; a Hash with String fields remains a collection of independent fields that the server can manipulate directly.

## 3. Preparing Templates and Data Contracts

Examples use Java 17 and `StringRedisTemplate` with standard imperative calls. Assume the application has configured a `RedisConnectionFactory` and injected the template. In Spring Boot, use the dependencies and configuration managed by the project's version alignment; never instantiate a new Redis client per operation.

Constructor injection example:

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public final class RedisExamples {
    private final StringRedisTemplate redis;

    public RedisExamples(StringRedisTemplate redis) {
        this.redis = redis;
    }

    // The examples below can be placed in methods of this class.
}
```

When defining a bean manually in a configuration lacking one:

```java
@Bean
StringRedisTemplate stringRedisTemplate(RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}
```

Imports for this configuration come from Spring context and Spring Data Redis. Avoid accidentally declaring duplicate beans when the framework already provides one under application configuration.

`StringRedisTemplate` uses String representation for keys, values, and hash fields/values via its serializers, making text and numeric examples easy to inspect via CLI. For a general `RedisTemplate`, check `keySerializer`, `valueSerializer`, `hashKeySerializer`, and `hashValueSerializer` individually; Java generics do not select the byte format.

A configured template can be reused across calls. Never mutate serializers on a singleton template per request because concurrent requests share that configuration.

## 4. ValueOperations: Reading and Writing a Complete Value

```java
import org.springframework.data.redis.core.ValueOperations;
import java.time.Duration;

ValueOperations<String, String> values = redis.opsForValue();
String key = "demo:spring:value:welcome";

values.set(key, "Xin chào Redis", Duration.ofSeconds(60));
String message = values.get(key);
```

`set` with a TTL stores the value and expiration in one Redis operation, avoiding a gap between writing the value and applying its expiry. In regular synchronous calls, `get` returns `null` when no value exists; network errors or type errors must not be automatically treated as cache misses.

Commonly used methods:

| API | Basic Semantics |
|---|---|
| `get(key)` | Reads the value |
| `set(key, value)` | Writes/overwrites the value without setting a new TTL |
| `set(key, value, duration)` | Writes the value along with a TTL |
| `setIfAbsent(key, value, duration)` | Writes conditionally if the key does not exist, with TTL |
| `increment(key, delta)` | Increments a number on the Redis server |
| `multiGet(keys)` | Reads multiple keys |
| `multiSet(map)` | Writes multiple keys without per-key TTLs in this API |

Verify overloads and version requirements against the [ValueOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ValueOperations.html). Examples here do not use the newest overloads solely because they appear in current Javadocs; always match your Spring, driver, and Redis versions.

### 4.1. Overwriting May Alter or Clear TTL

A key already having a TTL does not guarantee subsequent writes preserve that TTL. A plain `SET` replaces the value and can strip the existing expiration. If every cache write must live for 60 seconds, the write path must use an overload that applies the expiration per that policy.

Distinguish two policies:

- **Expiration from last write:** every valid write resets the TTL.
- **Preserve initial deadline:** content updates must not extend the lifetime.

Do not substitute `set(..., Duration)` on every write and treat it as equivalent to the second policy. Options to retain existing TTLs or set fixed deadlines must be selected based on supported APIs and versions.

### 4.2. Write-If-Absent Is an Atomic Condition

```java
Boolean created = values.setIfAbsent(
    "demo:spring:value:request:r-731",
    "received",
    Duration.ofMinutes(5)
);

if (Boolean.TRUE.equals(created)) {
    // Key was created by this normal invocation.
}
```

In a normal synchronous call, `true` indicates the conditional write succeeded, and `false` indicates the absent condition was not met. Do not replace this with `hasKey()` followed by `set()`, because another request could write between those two commands.

This is only a conditional write. If used as a deduplication marker for a business operation, you must still define what happens when business logic fails after creating the marker, when the TTL expires, or when the write result is unknown due to a timeout. A single `setIfAbsent` call does not create a transaction across databases or external APIs.

## 5. Counters: Perform Arithmetic on the Server

An approach prone to lost updates:

```java
String before = values.get("demo:spring:counter:views");
long next = before == null ? 1 : Long.parseLong(before) + 1;
values.set("demo:spring:counter:views", Long.toString(next));
```

Two requests can read 10 simultaneously and both write 11. Use an atomic increment instead:

```java
Long views = values.increment("demo:spring:counter:views", 1L);
```

The Redis-side value must be a valid numeric representation for the command; `StringRedisTemplate` is suitable for decimal string integers. If a serializer wrote a JSON object or Java binary payload under that key, `increment` cannot decode the object and edit an inner property.

Returning `Long` reflects the command's response type; it does not conflict with storing the value as a numeric string. Also guard against Redis integer overflow and business range limits.

An atomic increment alone does not enforce arbitrary invariants. For instance, deducting inventory with `increment(key, -quantity)` can produce negative numbers unless checking and deducting occur within the same atomic boundary. Never chain `GET`, a Java check, and `increment` and call it an atomic "check-and-deduct."

## 6. Reading Multiple Keys and Positional Alignment

```java
List<String> keys = List.of(
    "demo:profile:{42}:name",
    "demo:profile:{42}:locale",
    "demo:profile:{42}:timezone"
);
List<String> result = values.multiGet(keys);
```

In regular calls, results match the order of the requested keys and may contain `null` elements where values are missing. Do not filter out nulls before pairing by index, as that shifts the key–value correspondence.

Bound batch sizes by both key count and response bytes. A `multiGet` across hundreds of thousands of keys can strain server memory, network bandwidth, and JVM heap.

The keys in this example share the `{42}` hash tag. Under Redis Cluster, many multi-key commands/APIs have slot restrictions; some clients may fan out certain multi-key reads across multiple calls. Verify actual semantics rather than assuming every Java call executes as one cluster-wide atomic command.

## 7. HashOperations: Separate Fields, Targeted Updates

```java
import org.springframework.data.redis.core.HashOperations;
import java.util.Map;

HashOperations<String, String, String> hashes = redis.opsForHash();
String profileKey = "demo:spring:hash:{42}:profile";

hashes.putAll(profileKey, Map.of(
    "displayName", "Nguyễn An",
    "locale", "vi-VN",
    "visits", "0"
));

String locale = hashes.get(profileKey, "locale");
hashes.put(profileKey, "locale", "en-US");
Long visits = hashes.increment(profileKey, "visits", 1L);
```

The three generic type parameters have distinct meanings:

```text
HashOperations<H, HK, HV>
               │   │   └── field value type
               │   └────── field name type
               └────────── Redis key type holding the Hash
```

In this example all three are `String`. Declaring `HV` as another Java class does not automatically reconfigure `hashValueSerializer`; keep API types and byte formats aligned.

A Hash works like a map of fields, but it is not an in-memory Java `Map`. Each call typically triggers a Redis interaction or a corresponding command batch.

### 7.1. Common Hash Operations

| API | Meaning | Key Notes |
|---|---|---|
| `put(key, field, value)` | Writes one field | Does not replace the entire Hash |
| `putAll(key, map)` | Writes/overwrites fields present in the map | Existing unmentioned fields remain |
| `get(key, field)` | Reads one field | Missing field returns null in normal calls |
| `multiGet(key, fields)` | Reads a group of fields | Preserves requested order |
| `entries(key)` | Reads the entire Hash | Beware of large Hashes |
| `hasKey(key, field)` | Checks if a field exists | Distinct from `redis.hasKey(key)` which checks the Redis key |
| `putIfAbsent(key, field, value)` | Writes if the field does not exist | Condition is at field level |
| `increment(key, field, delta)` | Increments a numeric field | Field value must be a valid number |
| `delete(key, fields...)` | Removes fields | Distinct from `redis.delete(key)` which deletes the whole key |
| `size(key)` | Number of fields | Not byte size or business object count |

Method details and API contracts are in the [HashOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/HashOperations.html).

### 7.2. `putAll` Is a Merge, Not a Full Object Replacement

Suppose a Hash contains three fields: `name`, `locale`, and `phone`. Calling `putAll` with only `name` and `locale` does not remove `phone`.

This fits partial updates well, yet easily leaves stale fields behind when code expects a full replacement. To replace an object completely, you need explicit rules to delete extra fields or a controlled replacement mechanism. `DEL` followed by `putAll` is two commands with an error/race window in between; do not treat it as an atomic replacement.

### 7.3. Hashes Do Not Automatically Map Arbitrary Object Graphs

A DTO with nested collections does not automatically become linked Hashes simply by using `HashOperations`. You can store nested fields as JSON, split them into separate structures, or use a dedicated mapping layer; define the schema and lifecycle of keys and fields explicitly.

Do not mix a numeric field requiring `HINCRBY` with a serializer that emits quoted JSON strings or wrapper objects without checking the actual stored bytes.

## 8. TTLs for Hashes and Other Structures

Key-level operations live on the template rather than a single operation view:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

Boolean expiryApplied = redis.expire(profileKey, Duration.ofMinutes(30));
Long ttlSeconds = redis.getExpire(profileKey, TimeUnit.SECONDS);
```

This sets the TTL for the entire `profileKey`. When the key expires, the whole Hash disappears. Updating an individual field does not automatically reset the key's TTL unless application logic does so per policy.

In normal calls, `getExpire` returns special values such as `-1` for a key with no expiration and `-2` for a missing key. If the key vanished between steps, `expire` may fail to apply.

Newer Redis versions and APIs support field-level TTLs for Hashes; those rely on distinct commands and APIs with specific server, Spring Data, and driver requirements. Never claim "Hashes can never have field TTLs," and never assume `redis.expire(key, ...)` sets per-field expirations.

These two steps are not atomic:

```java
hashes.put(profileKey, "locale", "vi-VN");
redis.expire(profileKey, Duration.ofMinutes(30));
```

If the process crashes after the write, the new key may exist without a TTL. When writing and setting a TTL must happen together, use an appropriate atomic mechanism such as a short script. Also define clearly whether TTL is measured from creation, last update, or a fixed business deadline.

Key-level TTLs likewise apply to Lists, Sets, Sorted Sets, and Streams. Never put a TTL on a critical Stream without accounting for the fact that it can discard unprocessed messages and state tied to that key.

## 9. ListOperations: Ordering and Duplicate Elements

```java
import org.springframework.data.redis.core.ListOperations;

ListOperations<String, String> lists = redis.opsForList();
String queueKey = "demo:spring:list:jobs";

lists.rightPush(queueKey, "job-A");
lists.rightPush(queueKey, "job-B");
String first = lists.leftPop(queueKey); // job-A unless another client intervened.
```

Pushing on the right and popping on the left produces FIFO order in this model. Pushing and popping on the same end produces stack-like behavior. Lists allow duplicate elements; each insertion occupies a separate position.

Range commands use Redis index and inclusive-bound semantics:

```java
List<String> firstTen = lists.range(queueKey, 0, 9);
```

The end index is inclusive, so `0..9` returns at most 10 elements. Do not use `0..-1` to read an unbounded List inside normal request paths.

Popping removes the element from the List immediately. If a worker crashes after popping and before finishing, a plain List provides no ACK/PEL mechanism to recover the work automatically. You may need a processing-list design or Streams with consumer groups depending on reliability requirements.

If using blocking operations, account for connection budgets and timeouts; never share one general connection for long-blocking reads and expect unrelated low-latency commands to remain unaffected. See [ListOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ListOperations.html).

## 10. SetOperations: Unique Members

```java
import org.springframework.data.redis.core.SetOperations;

SetOperations<String, String> sets = redis.opsForSet();
String tagsKey = "demo:spring:set:{sku:42}:tags";

Long added = sets.add(tagsKey, "redis", "java", "redis");
Boolean containsJava = sets.isMember(tagsKey, "java");
Long size = sets.size(tagsKey);
```

If the key did not exist initially, only two distinct members are added. `added` is the count of newly inserted members, not the total size of the Set afterward.

Sets do not guarantee insertion order for applications to depend on. Uniqueness is evaluated on the serialized byte representation of each member. Two semantically identical JSON objects with different byte layouts become two separate members.

Intersection, union, and difference fit set-algebra problems well, provided you account for data sizes and Cluster hash-slot constraints across multiple keys. Do not load all members into the JVM to compute operations that Redis can perform directly.

`members(key)` fetches the entire Set. For large sets, consider scanning or alternative bounded designs. APIs are documented in [SetOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/SetOperations.html).

## 11. ZSetOperations: Members with Scores

```java
import org.springframework.data.redis.core.ZSetOperations;
import java.util.Set;

ZSetOperations<String, String> rankings = redis.opsForZSet();
String boardKey = "demo:spring:zset:{game:7}:weekly";

rankings.add(boardKey, "player-42", 120.0);
rankings.add(boardKey, "player-51", 95.0);
Double newScore = rankings.incrementScore(boardKey, "player-51", 30.0);

Set<ZSetOperations.TypedTuple<String>> top =
    rankings.reverseRangeWithScores(boardKey, 0, 9);
```

Members are unique; re-adding an existing member updates its score instead of creating a duplicate entry. `reverseRangeWithScores` retrieves rank slices by descending score; to query by score bounds, use range-by-score APIs.

Distinguish:

- **Rank:** positional index in the ordering, usually 0-based per corresponding Redis API.
- **Score:** numeric value attached to the member.
- **Member:** data identifier, processed by the value serializer.

When scores tie, ordering is not insertion order; Redis orders tied scores lexicographically by member bytes. Scores use double-precision floating-point values, so do not casually treat them as arbitrary-precision integers or exact currency representations.

Using timestamps as scores works well for schedules or time indexes, yet expired scores do not cause members to self-delete in a plain index. The application must still prune by score according to its retention contract. See [ZSetOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ZSetOperations.html).

## 12. Streams and Specialized Operation Views

For an event containing structured fields:

```java
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.connection.stream.RecordId;
import java.util.Map;

StreamOperations<String, String, String> streams = redis.opsForStream();
RecordId id = streams.add(
    "demo:spring:stream:{orders:p7}",
    Map.of("eventType", "ORDER_CREATED", "orderId", "731")
);
```

Streams add entry IDs and event-reading semantics that differ from ordinary Hashes. Appending a record does not create consumer groups, acknowledge messages, or configure retries and retention. When used for work queues, those mechanisms must be managed according to the messaging contract.

GEO and HyperLogLog also expose dedicated views for specialized operations. HyperLogLog estimates distinct cardinality and cannot replace a Set when you need to enumerate members or check exact membership. Never choose a structure merely because an API resembles a Java collection name.

## 13. Bound Operations Reduce Key Repetition, Not Transaction Boundaries

When performing multiple operations on the same key, a bound view can help:

```java
import org.springframework.data.redis.core.BoundHashOperations;

BoundHashOperations<String, String, String> profile =
    redis.boundHashOps("demo:spring:hash:{42}:profile");

profile.put("locale", "vi-VN");
profile.increment("visits", 1L);
String name = profile.get("displayName");
```

Bound views pre-bind the key, keeping code concise and avoiding mismatched key typos. They do not load the Hash into a local cache, do not lock the key, and do not merge those three lines into an atomic transaction.

The same holds for storing `ValueOperations` or `HashOperations` in a service field: reusing a view does not mean holding an exclusive connection or a consistent snapshot of the data.

## 14. Nulls, Emptiness, and Execution Context

The examples above assume direct calls outside `MULTI` or pipeline callbacks. Inside transactions or pipelines, many methods lack immediate responses and return `null` at call time; actual results are collected when executing or closing the pipeline via the corresponding API.

Spring documents this in the [RedisOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/RedisOperations.html).

| Observed Value | Interpretation to Verify |
|---|---|
| `get(key) == null` in regular calls | No value found for that read |
| `hashes.get(key, field) == null` in regular calls | Missing field or key |
| Empty Map/Set/List | Result contains zero elements per method semantics |
| `null` inside pipeline/transaction | Response is deferred, not necessarily a cache miss |
| Timeout/connection exception | Result unknown/unreliable; do not convert into empty automatically |

Do not immediately unbox `Boolean` or `Long` where deferred execution may occur. `Boolean.TRUE.equals(result)` avoids `NullPointerException` on unboxing, yet still does not turn `null` into a known business result; branch on results only after they have materialized.

## 15. Combining an Update and TTL with a Short Script

Suppose a requirement is to increment a statistics field and refresh the Hash's TTL. Two independent calls leave a crash window. You can use a script with `StringRedisTemplate`:

```java
import org.springframework.data.redis.core.script.DefaultRedisScript;
import java.util.List;

private static final DefaultRedisScript<String> INCREMENT_AND_REFRESH_TTL =
    new DefaultRedisScript<>("""
        local delta = tonumber(ARGV[2])
        local ttl = tonumber(ARGV[3])
        if not delta or delta ~= math.floor(delta)
           or delta < 1 or delta > 1000000 then
            return redis.error_reply('INVALID_DELTA')
        end
        if not ttl or ttl ~= math.floor(ttl)
           or ttl < 1 or ttl > 86400 then
            return redis.error_reply('INVALID_TTL')
        end
        redis.call('HINCRBY', KEYS[1], ARGV[1], ARGV[2])
        redis.call('EXPIRE', KEYS[1], ARGV[3])
        return redis.call('HGET', KEYS[1], ARGV[1])
        """, String.class);

String current = redis.execute(
    INCREMENT_AND_REFRESH_TTL,
    List.of("demo:spring:hash:{42}:metrics"),
    "views",
    "1",
    "3600"
);
```

The script passes one key and String arguments to match `StringRedisTemplate`'s serializers. Returning the field's value as a string avoids passing large integers through Lua's double-precision number representation when returning the counter.

Spring handles key/argument serialization and script caching via `EVALSHA` with `EVAL` fallback. Reuse a single `DefaultRedisScript` instance instead of recreating it each time; see [Spring Data Redis Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html).

This script encodes a specific policy: each successful increment refreshes the TTL to one hour in the example. It is not a preserve-initial-deadline policy. If `HINCRBY` fails with a wrong-type or non-integer error, do not treat the operation as successful.

A script's atomicity means no other client command interleaves while it runs. It provides no general rollback if a later command inside the script fails, and no automatic transaction with external databases or APIs. Keep scripts short, validate inputs before writing, and bound resource usage.

## 16. Avoiding Unbounded Reads and Oversized Keys

Convenient methods that require caution include `entries`, `members`, `range(0,-1)`, and other full-collection variants. One Java call can trigger a huge response that stresses Redis CPU, network bandwidth, and JVM heap allocations.

For large Hashes, use a cursor:

```java
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import java.util.Map;

ScanOptions options = ScanOptions.scanOptions().count(100).build();
try (Cursor<Map.Entry<String, String>> cursor =
        hashes.scan(profileKey, options)) {
    int processed = 0;
    while (cursor.hasNext() && processed < 1000) {
        Map.Entry<String, String> field = cursor.next();
        // Process in batches within time and memory budgets.
        processed++;
    }
}
```

`count(100)` is a scan hint, not a guarantee of returning exactly 100 fields per response. Cursors must be closed upon completion or early exit. Scanning while data changes does not provide a transactional snapshot; if a task requires exactly-once field processing, add explicit handling for mutations and duplicates.

Putting all users into a single global Hash creates hot keys, hinders slot distribution, and couples unrelated lifecycles. Design key boundaries around entities, access patterns, and TTLs, and measure real overhead rather than blindly minimizing key count.

## 17. Diagnosing by Actual Data Type and Bytes

When code behaves unexpectedly, start by inspecting the target keys in a test environment:

```redis
TYPE demo:spring:value:welcome
GET demo:spring:value:welcome
TTL demo:spring:value:welcome
TYPE demo:spring:hash:{42}:profile
HGETALL demo:spring:hash:{42}:profile
```

For large structures, use bounded or scan commands rather than dumping everything. If data uses a binary serializer, unprintable CLI output does not mean Redis corrupted bytes; check the serializer contract.

| Symptom | What to Investigate |
|---|---|
| `WRONGTYPE` | Same key used for multiple structures, legacy writer, or wrong namespace |
| Counter fails to increment | Value/field is not a plain integer or exceeded numeric limits |
| Cache write stops expiring | Write path failed to preserve/set TTL per policy |
| Hash retains old fields | `putAll` merges fields instead of replacing the whole object |
| CLI sees the key, template misses it | Key bytes, logical database, serializer, or different endpoint/replica |
| `null` during pipeline | Response not yet available at invocation time |
| Heap spikes during reads | Unbounded read APIs, oversized batches, or heavy deserialization |

Do not catch all exceptions and return empty collections. Doing so masks infrastructure failures, schema mismatches, and structure errors as "no data."

## 18. Hands-On Practice and Verification

In a test Redis environment compatible with your application version:

1. Write a String with a TTL, read it back, and verify expiration within a bounded wait loop.
2. Write a String with a TTL and overwrite it without a TTL; observe the actual write policy behavior.
3. Run concurrent counter updates comparing `get → set` against `increment`.
4. Create a three-field Hash and call `putAll` with two fields to confirm the third field remains.
5. Increment a numeric Hash field and test with a non-numeric field to observe the error.
6. Exercise a FIFO List, deduplicating Set, and Sorted Set score updates on existing members.
7. Intentionally misuse types on a dedicated test key to observe `WRONGTYPE` or overwrite behavior.
8. Read a batch of keys/fields containing missing items; check positional ordering and nulls.
9. Test the field-increment-with-TTL script; verify both the numeric result and TTL.
10. Verify cursor closing on early exit and ensure workloads avoid loading entire large structures.

Mocking operation views tests service call flow, but it does not prove serialization, TTL semantics, Redis data types, or true atomicity. Verify those against real Redis and the matching driver/framework versions.

## 19. Self-Check Questions

1. Why is `opsForValue()` used for Redis Strings even when the Java generic value is an object?
2. Why is declaring `HashOperations<String,String,Long>` insufficient to guarantee a field is stored in a format `HINCRBY` accepts?
3. How does `putAll` differ from replacing an entire Hash?
4. Does `redis.expire(hashKey, ...)` apply to the key or to individual fields?
5. Do bound operations turn multiple calls into a transaction?
6. Why must `null` inside a pipeline not always be treated as a cache miss?
7. What capability does simple List popping lack for crash-recoverable job processing?
8. Does a Lua script incrementing a counter with TTL automatically form a transaction with a relational database?

Operation views deliver their full value when Redis structures match actual access operations, serializers uphold clear byte contracts, and every update sequence has an explicit atomicity scope. Under those conditions, Spring's APIs keep Java code readable while preserving Redis's data, expiration, and resource semantics.
