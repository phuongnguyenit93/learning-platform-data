# RedisTemplate, StringRedisTemplate, and Data Operation Groups

## 1. What Role Does Redis Play in a Java Application?

Redis is a key-value data store providing structures such as **String, Hash, List, Set, Sorted Set, Stream, Bitmap, HyperLogLog, and Geo**. Redis's strength is not limited to fast value storage; each structure comes with **its own command set and update semantics**. An `INCR` command increments a counter server-side; `SADD` prevents duplicates in a Set; `ZADD` updates ranking scores; `XADD` appends an event to a Stream.

When working with Java and Spring Data Redis, two common abstractions are:

- **`RedisTemplate<K, V>`:** a general-purpose template that converts Java key/value types to bytes via `RedisSerializer`, exposing `opsFor...` groups.
- **`StringRedisTemplate`:** a specialized variant of RedisTemplate for **String keys and values**, using a String serializer so data remains human-readable as text.

This lesson belongs to the **Java and Redis** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module examines how Java applications access NoSQL stores including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating drivers, read/write paths, indexing, consistency, transactions, scaling, and error handling. This lesson specifically focuses on using **Spring Data Redis templates** and choosing operation groups with the right semantics; other stores are referenced to identify the **authoritative data source** and the limits of caches/read models.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Choose between `StringRedisTemplate` and `RedisTemplate<K,V>` based on data types and serialization contracts.
2. Configure key/value/hash serializers deliberately and understand why two templates may fail to “see” the same key.
3. Work with API groups for String, Hash, List, Set, and Sorted Set, and recognize when to use Geo, HyperLogLog, Bitmap, or Stream.
4. Apply TTL, `setIfAbsent`, pipelining, transactions, and Lua scripts within their proper boundaries.
5. Build versioned cache-aside and projections without mistaking a cache miss for a **NOT_FOUND** in the authoritative MongoDB source.
6. Classify `null`, `false`, timeouts, unknown outcomes, and duplicate events; test connectivity, serializers, TTL, and concurrency.

## 2. From Java Objects to Redis Bytes: Understanding the Data Flow

~~~mermaid
flowchart LR
    A["Java service / repository"] --> T["RedisTemplate or StringRedisTemplate"]
    T --> S["Key / Value / Hash serializers"]
    S --> C["RedisConnectionFactory: Lettuce/Jedis"]
    C --> W["RESP commands over TCP/TLS"]
    W --> R[("Redis server / cluster")]
~~~

Redis stores data as raw bytes. The command group determines a key's **Redis data type**, while the serializer determines the **byte representation** of keys, values, hash fields, and hash values.

Consider two operations that appear to use the same key string in Java:

~~~java
stringRedisTemplate.opsForValue().set("order:42", "PAID");
objectRedisTemplate.opsForValue().get("order:42");
~~~

If `objectRedisTemplate` uses the **JDK serializer for keys** while `stringRedisTemplate` uses UTF-8 text, the two templates send **two different key byte sequences** to Redis. The read may return `null` even though the text key `order:42` exists.

### 2.1. Four Serializers That Require Special Attention

| Serializer | What It Encodes | Risk If Configured Differently |
|---|---|---|
| `keySerializer` | Redis keys in standard commands | Key cannot be found despite identical Java string |
| `valueSerializer` | Value of a String key or matching value type | Data read back has wrong type / fails to decode |
| `hashKeySerializer` | Field name inside a Redis Hash | `HGET` misses fields or unexpected fields appear |
| `hashValueSerializer` | Value inside a Redis Hash | Hash value decode failure, format mismatch across services |

`RedisTemplate` often defaults to Java native serialization for several values unless configured otherwise. **Do not rely on this default**, especially for data that untrusted components might write; Java native deserialization carries security risks and hurts interoperability with CLI tools or other languages. Configure serializers explicitly and test byte formats. `StringRedisTemplate` uses string serializers so ordinary text keys/values are easy to inspect.

**Version note:** Spring Data Redis 4.x introduces `JacksonJsonRedisSerializer` based on Jackson 3; many Spring Data Redis 3.x projects use `Jackson2JsonRedisSerializer` based on Jackson 2. When implementing, pick the exact serializer **supported by your actual Spring Data and Spring Boot versions**, without mixing imports or ObjectMappers from two generations.

## 3. When to Choose RedisTemplate vs StringRedisTemplate?

| Need | Recommended Approach | Explanation |
|---|---|---|
| Simple keys and values: counters, opaque session tokens, text status | `StringRedisTemplate` | Easy to use, readable via Redis CLI |
| Hash containing text fields | `StringRedisTemplate.opsForHash()` | Full control over fields/values as strings |
| Caching DTOs with stable schemas | `RedisTemplate<String, OrderSummary>` with explicit JSON serializer | Java receives typed objects, but schema versions must be managed |
| Small binary payloads | Template with byte serializer or matching API | Avoids unnecessary Base64 if JSON is not required |
| Multiple services in different languages | String or versioned interoperable JSON/format | Avoids Java native serialization |
| External untrusted data | Accept/validate only safe formats | Never enable arbitrary polymorphic deserialization |

**A single Redis key has only one Redis data type at any given time.** If `order:42` is a Hash, calling `opsForValue().get("order:42")` triggers a type error rather than automatically mapping the Hash to a String. Design key namespaces so structure and intent stay consistent.

## 4. Connecting and Configuring with Spring Boot

In Spring Boot applications using Spring Data Redis, the common dependency is `spring-boot-starter-data-redis`; Spring Boot typically provides `RedisConnectionFactory` and `StringRedisTemplate` when auto-configuration conditions are satisfied.

**Illustrative** configuration:

~~~properties
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379
spring.data.redis.timeout=2s
# For TLS, authentication, Sentinel, or Cluster:
# configure additionally per topology and Spring Boot version.
~~~

The hostname is only a placeholder. **Never put real passwords/credentials in committed files**; use secret stores, deployment environment variables, and certificate-verified TLS across untrusted networks. With Redis Cluster, configure node lists/redirects per client and limit multi-key operations.

### 4.1. Spring Data Redis: Connection Factory and Lifecycle

- **`RedisConnectionFactory`** manages creating/borrowing connections to Redis. Lettuce is the common default in Spring Boot; Jedis can be used with compatible configuration.
- **`RedisTemplate`** is **thread-safe and shared once configured/initialized**; avoid creating new templates or connection factories per HTTP request.
- **`StringRedisTemplate`** does not point to a separate Redis server: it shares the same connection factory and differs in serialization.
- **Client timeouts, command timeouts, pooling/concurrency, and reconnect policies** affect p95/p99 latency; they do not change the atomic semantics of Redis commands.
- **`ReactiveRedisTemplate`/`ReactiveStringRedisTemplate`** return non-blocking publishers when backed by a proper reactive client. Do not call blocking templates on an event loop.

### 4.2. Java Service Using StringRedisTemplate

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class GreetingStore {
    private final StringRedisTemplate redis;

    public GreetingStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String userId, String message) {
        // userId must be normalized/authorized at the application boundary.
        String key = "greeting:user:" + userId;
        redis.opsForValue().set(key, message, Duration.ofMinutes(5));
    }

    public String get(String userId) {
        return redis.opsForValue().get("greeting:user:" + userId);
    }
}
~~~

`get` may return `null` because the key was never written, its TTL expired, or it was evicted. It is **not proof** that the user does not exist in the authoritative database. Redis access failures are surfaced by Spring Data as appropriate exceptions; do not turn every exception into `null`.

## 5. Configuring RedisTemplate for a DTO

To cache a structured order summary, you can use a typed JSON serializer. **Spring Data Redis 4.x** example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.JacksonJsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

record OrderSummary(
    String orderId,
    String status,
    long sourceVersion
) {}

@Configuration
class OrderRedisConfiguration {
    @Bean("orderSummaryRedisTemplate")
    RedisTemplate<String, OrderSummary> orderSummaryRedisTemplate(
        RedisConnectionFactory factory
    ) {
        RedisTemplate<String, OrderSummary> template =
            new RedisTemplate<>();
        template.setConnectionFactory(factory);
        template.setKeySerializer(RedisSerializer.string());
        template.setValueSerializer(
            new JacksonJsonRedisSerializer<>(OrderSummary.class)
        );
        template.setHashKeySerializer(RedisSerializer.string());
        template.setHashValueSerializer(RedisSerializer.string());
        template.afterPropertiesSet();
        return template;
    }
}
~~~

When using **Spring Data Redis 3.x**, consult the corresponding documentation for `Jackson2JsonRedisSerializer<OrderSummary>` and Jackson 2. Never switch serializers while old data still resides in Redis without verifying **backward readability, schema compatibility, and cache eviction/warm-up plans**.

Why set `hashKeySerializer`/`hashValueSerializer` explicitly even if this template mainly reads values? Because a template exposes all operation groups and a service might accidentally invoke `opsForHash`. In real code, **each data group should have its own dedicated template/adapter**; do not use an `OrderSummary` value serializer to decode plain String Hash fields without an explicit contract.

### 5.1. Writing and Reading a DTO with TTL

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.RedisTemplate;

final class OrderSummaryCache {
    private final RedisTemplate<String, OrderSummary> redis;

    OrderSummaryCache(
        RedisTemplate<String, OrderSummary> redis
    ) {
        this.redis = redis;
    }

    void put(OrderSummary summary) {
        String key = "cache:order:" + summary.orderId();
        redis.opsForValue().set(
            key, summary, Duration.ofMinutes(2)
        );
    }

    OrderSummary get(String orderId) {
        return redis.opsForValue().get("cache:order:" + orderId);
    }
}
~~~

A versioned cached summary **should not be the authoritative source deciding whether an order is paid**; the MongoDB Order Service retains authority to confirm state. For multi-tenant systems, keys and authorization checks must be tenant-scoped per data policy rather than concatenating untrusted `orderId` values.

### 5.2. Distinguishing Serialization from Redis Data Types

A JSON object stored via `opsForValue().set` is still a **Redis String data type containing JSON bytes**, not a Redis Hash. To access individual fields with `HGET/HSET`, you must actually use `opsForHash`, or deploy a separate Redis module (such as RedisJSON) with compatible APIs.

Do not expect `opsForHash().get("cache:order:42","status")` to read a JSON String merely because the JSON contains a `status` field.

## 6. Defining Key Names and TTL Before Writing Operations

An illustrative convention:

~~~text
cache:order:T-01:O-1024         -> String JSON, TTL 2 minutes
order:status:T-01:O-1024        -> Hash, business-defined TTL
counter:login:T-01:2026-11-29   -> String integer, TTL 48 hours
set:product:BOOK-01:tags        -> Set
rank:campaign:autumn            -> Sorted Set
queue:notification:demo         -> List (only when limitations are acceptable)
stream:orders                    -> Stream
geo:stores                       -> Geo / sorted set encoding
hll:daily-users:2026-11-29      -> HyperLogLog
~~~

**Keep data types consistent per namespace.** Redis does not enforce schemas per prefix for you; the application must protect them via conventions, tests, and monitoring.

### 6.1. TTL Does Not Automatically Follow Every Write

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

final class TtlInspector {
    private final StringRedisTemplate redis;

    TtlInspector(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void writeWithExpiry(String key, String value) {
        redis.opsForValue().set(
            key, value, Duration.ofMinutes(10)
        );
    }

    Long remainingSeconds(String key) {
        return redis.getExpire(key, TimeUnit.SECONDS);
    }
}
~~~

In Redis, `TTL` has special values: `-2` typically means the key does not exist, `-1` means the key exists with no expiration; non-negative values indicate remaining time. Java APIs may return boxed `Long` or null in queued/pipelined contexts. **Do not blindly interpret `null` as an expired TTL.**

Note that **TTL lives on the key**, not by default on individual Hash fields or Set/List elements. Rewriting a key with different commands may preserve or drop its TTL depending on the specific Redis command semantics; always verify the rule before relying on TTL for session limits or caching.

### 6.2. Consider Key Cardinality and Personal Data

Do not place raw tokens, passwords, emails, phone numbers, or sensitive information inside keys, as keys easily leak through logs, metrics, and administrative tools. Client-supplied IDs must be validated for characters, length, and tenant to prevent turning key namespaces into arbitrary injection targets. Use intentional key suffixes/versions when changing schemas.

## 7. String / ValueOperations: Caches, Flags, and Counters

The `opsForValue()` group maps to Redis String commands such as `GET`, `SET`, `INCR`, `DECR`, and conditional writes.

| Spring Data Redis | Redis Command | Semantics |
|---|---|---|
| `get(key)` | `GET` | Read bytes/value; missing key usually returns null |
| `set(key,value)` | `SET` | Write/overwrite value; affects TTL per command semantics |
| `set(key,value,Duration)` | `SET ... EX/PX` | Write value with expiration |
| `setIfAbsent(key,value,Duration)` | `SET ... NX ...` | Create only if key does not exist, atomic per command |
| `setIfPresent(key,value)` | `SET ... XX` | Write only if key already exists |
| `increment(key)` | `INCR` | Increment integer value on Redis |
| `increment(key,delta)` | `INCRBY` | Increment by valid delta |
| `decrement(key)` | `DECR` | Decrement integer |
| `multiGet(keys)` | `MGET` | Fetch multiple String keys; results may contain null |

### 7.1. Set-If-Absent Returning False Is Not an Infrastructure Error

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OneTimeMarkerStore {
    private final StringRedisTemplate redis;

    OneTimeMarkerStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    boolean markIfAbsent(String eventId) {
        Boolean applied = redis.opsForValue().setIfAbsent(
            "seen:event:" + eventId,
            "1",
            Duration.ofHours(12)
        );
        if (applied == null) {
            // Null may occur in pipeline/transaction contexts.
            throw new IllegalStateException("No immediate Redis result");
        }
        return applied;
    }
}
~~~

In a normal call returning a result, `true` means the key was created; `false` means the key already existed. Timeouts/connection failures are not equivalent to `false`. After a timeout, **the command may have been applied** while the client missed the ACK; the design must retain the event ID and support reconciliation.

**Warning:** A `SET NX` marker with TTL is insufficient as durable idempotency for payments or cross-database outboxes, because Redis can lose the marker through TTL expiry, eviction, or failover. When business effects live in MongoDB or a payment provider, store the idempotency receipt within the **transactional source boundary** when required.

### 7.2. Counters: Atomic Command, Yet Retries Can Double-Count

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class PageViewCounter {
    private final StringRedisTemplate redis;

    PageViewCounter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long countVisit(String pageId) {
        Long result = redis.opsForValue().increment(
            "stats:page:" + pageId
        );
        if (result == null) {
            throw new IllegalStateException("No immediate count");
        }
        return result;
    }
}
~~~

`INCR` itself is atomic on the server, but if a request times out after incrementing and the application **resends `INCR`**, the counter increments twice. If approximate view counts suffice, duplicates may be acceptable by spec; if exact per-unique-event counting is required, build dedicated deduplication.

Avoid storing JSON in a String value on the same key and then calling `increment`: Redis will raise a non-integer/type error. All writers on the same key must agree on the format.

## 8. HashOperations: Updating Individual Fields Without Replacing the Whole Object

Redis Hash suits small objects with multiple fields, especially when the application needs field-level `HGET`/`HSET`:

~~~text
key: order:status:T-01:O-1024
  status        -> PAID
  sourceVersion -> 8
  source        -> mongodb
~~~

Example:

~~~java
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderStatusHash {
    private final StringRedisTemplate redis;

    OrderStatusHash(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void putFields(String key, String status, long version) {
        redis.opsForHash().putAll(key, Map.of(
            "status", status,
            "sourceVersion", Long.toString(version)
        ));
    }

    String getStatus(String key) {
        Object value = redis.opsForHash().get(key, "status");
        return value == null ? null : value.toString();
    }

    Map<Object, Object> allFields(String key) {
        return redis.opsForHash().entries(key);
    }
}
~~~

`putAll` writes multiple fields to a Hash in one operation matching multi-field `HSET` per supported Redis version, yet **does not guard an expected version**. A consumer receiving event v7 after v8 can still overwrite the status if unchecked.

### 8.1. Incrementing a Field

~~~java
Long next = redis.opsForHash().increment(
    "stats:product:BOOK-01", "views", 1L
);
~~~

A Hash field can hold a number as string bytes so Redis can process it with `HINCRBY`. Every writer must agree that this field holds a valid integer. **Never mix Java object serialization with text numeric fields** in the same namespace expecting `HINCRBY` to interpret it.

### 8.2. When Should Hash Not Be Used?

- Need to pass a whole JSON snapshot with its own schema and few partial field edits → String JSON may be simpler.
- Need deeply nested records or complex arrays → Hash only holds flat field/values and does not become a document database.
- Need to update two Hash keys in the same transaction as MongoDB → Hash does not solve cross-store transactions.
- Need to retain full state history → A latest-state Hash is not an event log; consider Stream or an event source.

## 9. ListOperations: Ordered Lists, Stacks, and Simple Queues

Redis List maintains element order by position; typical commands are `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, and `LRANGE`.

~~~java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SimpleWorkList {
    private final StringRedisTemplate redis;

    SimpleWorkList(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void enqueue(String task) {
        redis.opsForList().rightPush("list:work:demo", task);
    }

    String dequeue() {
        return redis.opsForList().leftPop("list:work:demo");
    }

    List<String> previewFirstTen() {
        return redis.opsForList().range("list:work:demo", 0, 9);
    }
}
~~~

`RPUSH` appends on the right, `LPOP` pops from the left → a FIFO queue in insertion order, provided no other operations alter order.

**Important limitation:** When a worker pops an item via `LPOP`, the element is immediately removed from the List. If the worker crashes before finishing, there is no built-in ACK/redelivery like a durable queue. For workloads needing **pending tracking, consumer groups, ACK, and claiming**, Redis Streams are generally more suitable. If you still choose List, design a processing list, atomic move operations, and recovery—not just `leftPop`.

`range(key, 0, -1)` reads the entire list, risking huge responses and significant blocking; prefer bounded ranges and monitor memory usage.

## 10. SetOperations: Unique Elements Without Guaranteed Ordering

Redis Set fits tags, membership relations, or key collections needing deduplication **within a single key**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class ProductTags {
    private final StringRedisTemplate redis;

    ProductTags(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long addTag(String productId, String tag) {
        Long added = redis.opsForSet().add(
            "set:product:" + productId + ":tags",
            tag
        );
        if (added == null) {
            throw new IllegalStateException("No immediate result");
        }
        return added; // 1 if newly added, 0 if already present.
    }

    boolean hasTag(String productId, String tag) {
        Boolean present = redis.opsForSet().isMember(
            "set:product:" + productId + ":tags", tag
        );
        return Boolean.TRUE.equals(present);
    }
}
~~~

`SADD` with an existing member typically returns 0, **not a duplicate-key exception**. If the goal is “ensure the product has this tag”, duplicate adds can be treated as idempotent success. However, **Sets have no stable iteration order**: `members` must not be used as a deterministic paginated API. For large sets, consider `SSCAN` and scan cursor caveats (possible duplicates or mutations during traversal).

Intersection/union/difference (`SINTER`/`SUNION`/`SDIFF`) are useful for membership queries, but can consume heavy CPU/memory on huge Sets. Never accidentally load millions of elements into the JVM on every request.

## 11. ZSetOperations: Score-Based Ranking

**Sorted Set (ZSet)** holds unique members with a floating-point score per member. It fits leaderboards, top-N queries, and score-ordered activity logs.

~~~java
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

final class Leaderboard {
    private final StringRedisTemplate redis;

    Leaderboard(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void recordScore(String campaignId, String customerId, double score) {
        redis.opsForZSet().add(
            "rank:campaign:" + campaignId, customerId, score
        );
    }

    Set<String> topTen(String campaignId) {
        return redis.opsForZSet().reverseRange(
            "rank:campaign:" + campaignId, 0, 9
        );
    }
}
~~~

Other methods include `range`, `rangeByScore`, `reverseRank`, and `incrementScore`. Each member has **one current score**; `ZADD` updates an existing member's score rather than adding a duplicate member entry.

### 11.1. Scores Are Not Exact Monetary Amounts

Redis Sorted Set scores are double-precision floats; do not use them to store money requiring exact decimal precision or integers exceeding exact float representation. When using millisecond timestamps as scores, account for representation limits, timezones, and tie-breaking. When multiple members share the same score, Redis's lexicographical byte ordering affects results; define application ordering explicitly.

### 11.2. When to Use ZSet Instead of List?

- **List:** arrival order, push/pop, no score-based ranking.
- **ZSet:** queries by score/rank and top-N lookups. Adding/updating scores has different performance costs than List.
- **Stream:** storing event sequences with IDs and consumer groups; not replaced by a leaderboard.

## 12. Other Operation Groups: Geo, HyperLogLog, Bitmap

### 12.1. GeoOperations

Redis Geo stores coordinates in a sorted-set-compatible structure and supports location lookups. Spring Data Redis exposes `opsForGeo()`:

~~~java
import org.springframework.data.geo.Point;
import org.springframework.data.redis.core.StringRedisTemplate;

final class StoreGeoIndex {
    private final StringRedisTemplate redis;

    StoreGeoIndex(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void addStore(String storeId, double longitude, double latitude) {
        redis.opsForGeo().add(
            "geo:stores",
            new Point(longitude, latitude),
            storeId
        );
    }
}
~~~

Longitude/latitude must be validated within Redis's supported bounds and coordinate system; Redis Geo suits certain distance searches, not general-purpose GIS engines. When querying nearest locations, select the right Redis version/API (e.g. GEOSEARCH) and verify radius, units, sorting, and limits.

### 12.2. HyperLogLogOperations

HyperLogLog estimates **distinct element cardinality** with tiny memory usage; it does not retain the full list of IDs for later retrieval:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class UniqueVisitEstimator {
    private final StringRedisTemplate redis;

    UniqueVisitEstimator(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Long estimateUniqueUsers(String day, String userId) {
        String key = "hll:daily-users:" + day;
        redis.opsForHyperLogLog().add(key, userId);
        return redis.opsForHyperLogLog().size(key);
    }
}
~~~

`PFADD` / `PFCOUNT` are probabilistic estimates, **unsuitable** when business logic requires exact user sets, access control, or per-user billing. Avoid putting raw PII in keys/metrics; consider policy-compliant hashed/processed identifiers.

### 12.3. Bitmap / Bit Operations

Redis Strings support bit operations to flip flags at offsets:

~~~java
String key = "bitmap:feature-enabled:demo";
redis.opsForValue().setBit(key, 3, true);
Boolean enabled = redis.opsForValue().getBit(key, 3);
~~~

Bitmaps are efficient for large flag sets with bounded offsets, but a huge offset can inflate the key enormously. Validate offset ranges, ID models, and size limits. `BITCOUNT` counts enabled bits, which is not equivalent to HyperLogLog.

## 13. StreamOperations: Event Logs, Consumer Groups, and ACK

**Redis Streams** store entries with IDs and field/value lists. They differ from Lists by supporting **consumer groups**, tracking delivered-but-unacknowledged pending entries, and reclaiming entries after worker failures. Streams still require retention, persistence, idempotency, and recovery design; they do not automatically make Redis an exactly-once cross-database system.

### 13.1. Writing Events from Java

~~~java
import java.util.Map;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StringRecord;
import org.springframework.data.redis.connection.stream.StreamRecords;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderEventPublisher {
    private final StringRedisTemplate redis;

    OrderEventPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RecordId publish(String eventId, String orderId, long version) {
        StringRecord record = StreamRecords.string(Map.of(
            "eventId", eventId,
            "orderId", orderId,
            "sourceVersion", Long.toString(version),
            "eventType", "OrderStatusChanged"
        )).withStreamKey("stream:orders");
        return redis.opsForStream().add(record);
    }
}
~~~

`opsForStream().add(record)` appends the entry to the Stream and returns the Redis entry ID on success. **Redis Stream ID** and **domain eventId** are two distinct identities: the Stream ID drives Stream positioning/ACK; the eventId identifies the business event and enables deduplication across publish retries.

If MongoDB commits an order change and the Java process crashes before `publish`, the event is lost from Redis. When MongoDB is the source and reliable event publishing is needed, write a **MongoDB outbox record in the same transaction** and relay to Redis Stream post-commit instead of dual-writing directly.

### 13.2. Consumer Groups: From XREADGROUP to XACK

CLI example solely to illustrate the mechanics:

~~~redis
XGROUP CREATE stream:orders order-indexers $ MKSTREAM
XREADGROUP GROUP order-indexers worker-a COUNT 10 BLOCK 2000 STREAMS stream:orders >
XACK stream:orders order-indexers 1710000000000-0
XPENDING stream:orders order-indexers
~~~

- `XGROUP CREATE ... $ MKSTREAM` creates a group starting from **new entries arriving after group creation**; if historical replay is needed, pick a different starting ID per replay procedure.
- `XREADGROUP ... >` reads newly delivered entries for the group, tracking pending entries delivered but not yet ACKed.
- `XACK` marks an entry as processed for the group; the ID in the example is just a placeholder.
- `XPENDING` inspects unacknowledged entries; `XCLAIM`/`XAUTOCLAIM` can reassign stalled entries under supported conditions.

Only ACK after the consumer has **idempotently** applied the allowed effect at the destination or persisted required state. If a worker updates a Redis projection and crashes before ACK, the entry can be redelivered. Consumers must detect duplicates and prevent version regressions or repeated side effects.

### 13.3. Stream Retention and Failure Modes

| Issue | Consequence | Design |
|---|---|---|
| Unbounded Stream growth | RAM grows continuously | Explicit trimming/retention policy, monitor pending |
| Trimming too aggressively | Slow consumers lose unprocessed data | Define replay window and monitor lag |
| Consumer crashes before ACK | Entry stays pending, can be reclaimed and reprocessed | Idempotent consumer and retries |
| Publish succeeds but ACK lost | Producer may publish duplicate | Domain eventId, consumer deduplication |
| Poison event | Worker retries endlessly without progress | Controlled quarantine/DLQ |
| Inadequate failover or persistence | Risk of losing unpersisted events | Align topology/persistence/SLO and source reconciliation |

Stream reads and `StreamMessageListenerContainer`/`StreamReceiver` APIs differ across imperative and reactive stacks. Do not assume listening to a Stream is identical to Pub/Sub; Streams retain entries and pending states with distinct semantics.

## 14. How Does Redis Pub/Sub Differ from Redis Streams?

Redis Pub/Sub provides a channel-based publish/subscribe model. When a subscriber is disconnected or misses a message at the moment of publication, **Pub/Sub does not keep a durable queue for that subscriber**. It suits real-time notifications where offline drops are acceptable, not sole proof of payments or mandatory business events.

| Aspect | Pub/Sub | Streams |
|---|---|---|
| Address | Channel | Stream key |
| Retains messages for later reading | No under standard Pub/Sub semantics | Yes until deleted/trimmed and while persisted |
| Consumer group / ACK | No | Yes |
| Replay | Not by default | Yes by ID/retention while data remains |
| Best suited for | Live signals, best-effort invalidation | Work/event logs needing designed pending/redelivery |

Spring Data Redis offers Pub/Sub abstractions like `RedisMessageListenerContainer`. For invalidation signals, define loss tolerance explicitly: if dropping one notification leaves caches stale too long, combine with TTL/versioning or durable updates; never rely solely on Pub/Sub to promise cache freshness.

## 15. BoundOperations and RedisTemplate Views

When operating repeatedly on **the same key**, Spring Data Redis provides `boundValueOps`, `boundHashOps`, `boundListOps`, `boundSetOps`, and `boundZSetOps`. They reduce repetitive key passing and keep code aligned with the Redis data type.

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.BoundValueOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SimpleSessionFlag {
    private final StringRedisTemplate redis;

    SimpleSessionFlag(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void activate(String sessionId) {
        BoundValueOperations<String, String> value =
            redis.boundValueOps("session:active:" + sessionId);
        value.set("1", Duration.ofMinutes(15));
    }
}
~~~

Bound operations **do not lock the key**, do not combine commands into a transaction, and do not alter concurrency. They are merely a convenient API wrapper scoped to that key.

High-security session tokens should not be built on a bare Redis flag alone: proper authentication, refresh/rotation/revocation, and failover policies are required. TTL only manages key lifetime; it does not replace authentication.

## 16. Pipelining: Fewer Round Trips, Not Automatic Transactions

Pipelining sends multiple Redis commands without waiting for each individual response before sending the next. This reduces network round-trip overhead for batches of independent operations.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant R as Redis Server
    Note over J,R: Without pipeline
    J->>R: SET A
    R-->>J: OK
    J->>R: SET B
    R-->>J: OK
    Note over J,R: Pipeline
    J->>R: SET C
    J->>R: SET D
    R-->>J: OK C
    R-->>J: OK D
~~~

### 16.1. `executePipelined` with StringRedisTemplate

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

final class PipelineCounterSeed {
    private final StringRedisTemplate redis;

    PipelineCounterSeed(StringRedisTemplate redis) {
        this.redis = redis;
    }

    List<Object> seed() {
        return redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                for (int i = 0; i < 5; i++) {
                    byte[] key = ("demo:counter:" + i)
                        .getBytes(StandardCharsets.UTF_8);
                    byte[] value = "0".getBytes(StandardCharsets.UTF_8);
                    connection.stringCommands().set(key, value);
                }
                return null; // executePipelined requires the callback to return null.
            }
        );
    }
}
~~~

In the example above, the callback uses the **low-level RedisConnection**, so operations take encoded `byte[]`; commands execute on the template-provided connection. `executePipelined` returns a list of results once the pipeline completes. How serializers decode responses depends on the template and command form.

**A pipeline is not an atomic batch**: other workers can interleave commands between pipelined commands, and if the connection drops midway, only a subset of commands may execute on the server. Nor does it guarantee durability across failovers.

### 16.2. When Is Pipelining Useful?

- Populating many **independent** cache keys with bounded batch sizes.
- Reading/writing statistics that do not need all updates to behave as a single transaction.
- Reducing network round trips in an API executing many Redis commands.

Do not use pipelining to implement “check version then write” as two commands that can be interleaved. For CAS, use a conditional command, a Lua script, or an appropriate `WATCH` transaction.

## 17. Redis Transactions: MULTI/EXEC/WATCH and Limits

Redis supports `MULTI`, `EXEC`, `DISCARD`, and `WATCH`. In a Redis transaction, commands after `MULTI` are queued to run on `EXEC`; the queued commands execute sequentially without commands from other clients interleaving during that `EXEC` execution.

~~~redis
MULTI
HSET order:status:demo status PAID
HINCRBY order:status:demo sourceVersion 1
EXEC
~~~

This **does not mean relational-database ACID rollback**: if a command inside a Redis transaction fails at execution time, Redis does not roll back the effects of the other commands that already ran. Understand command validation, current data, and Redis transaction specifications.

### 17.1. WATCH for Optimistic Concurrency

~~~redis
WATCH order:status:demo
HGET order:status:demo sourceVersion
# Client checks expected version.
MULTI
HSET order:status:demo status PAID
HINCRBY order:status:demo sourceVersion 1
EXEC
~~~

If a watched key is modified by another writer under conditions aborting the transaction, `EXEC` does not execute the queued commands. The client must detect the aborted transaction, reload data, and perform **bounded** retries.

CLI commands illustrate the flow; in Java, `WATCH → read → MULTI → EXEC` must run on the **same connection**, which is why Spring Data Redis provides `SessionCallback`. Never invoke these commands across random connections fetched from separate template calls and assume they share a transaction.

### 17.2. Spring `@Transactional` Does Not Turn Redis into a MongoDB Transaction

`RedisTemplate` **does not automatically participate** in every Spring-managed transaction by default. To join a Redis transaction in an appropriate Spring context, you must enable transaction support on the template (e.g. `setEnableTransactionSupport(true)`) while understanding connection binding and the active transaction manager.

Even when an application uses MongoDB `@Transactional` and a Redis template with transaction support enabled, **that does not create a coordinated distributed ACID transaction across MongoDB and Redis**. When cache events must be published after a MongoDB commit, use an outbox and idempotent projection handling rather than relying on both APIs appearing inside one annotated method.

**Redis Cluster constraints:** Multi-key operations, scripts, or transactions must satisfy the command's hash-slot/cross-slot rules. To keep keys in the same slot, controlled Redis hash tags such as `order:{O-42}:status` and `order:{O-42}:version` can be used. Overusing hash tags to pack too many hot keys into a single slot can skew load distribution.

## 18. Lua Scripts: Version-Based Atomic Check-and-Write

Suppose a Redis Hash holds the latest status projection of an order:

~~~text
key = order:status:T-01:O-1024
status = PENDING
sourceVersion = 7
~~~

Two separate `HGET version` then `HSET status` commands have a **race condition**. In Redis, a check-and-update on **one key** can run inside a Lua script:

~~~lua
-- KEYS[1] = Redis Hash key
-- ARGV[1] = expectedVersion as string
-- ARGV[2] = nextStatus
if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end
local current = redis.call('HGET', KEYS[1], 'sourceVersion')
if current == false then
    return -2
end
if current ~= ARGV[1] then
    return 0
end
redis.call('HINCRBY', KEYS[1], 'sourceVersion', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[2])
return 1
~~~

Results: `1` = updated; `0` = version mismatch; `-1` = missing key; `-2` = missing version field. Other data errors, such as a non-integer version field, raise a **Redis error** rather than condition-not-met.

### 18.1. Invoking the Script with StringRedisTemplate

~~~java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class RedisOrderCas {
    private static final String SCRIPT_TEXT = """
        if redis.call('EXISTS', KEYS[1]) == 0 then return -1 end
        local old = redis.call('HGET', KEYS[1], 'sourceVersion')
        if old == false then return -2 end
        if old ~= ARGV[1] then return 0 end
        redis.call('HINCRBY', KEYS[1], 'sourceVersion', 1)
        redis.call('HSET', KEYS[1], 'status', ARGV[2])
        return 1
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    RedisOrderCas(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(SCRIPT_TEXT);
        this.script.setResultType(Long.class);
    }

    long update(String key, long expectedVersion, String newStatus) {
        Long code = redis.execute(
            script,
            List.of(key),
            Long.toString(expectedVersion),
            newStatus
        );
        if (code == null) {
            throw new IllegalStateException("No script outcome");
        }
        return code;
    }
}
~~~

Java 17+ example using a text block. In real applications, **register `DefaultRedisScript` as a shared bean** to avoid re-initializing and hashing SHA per request. The template encodes `KEYS` via the key serializer and `ARGV` via the value serializer; thus `StringRedisTemplate` works cleanly when keys and arguments are text.

**Important warning:** Lua executes atomically per Redis's server execution model, but if a script errors after a write command, Redis **does not roll back prior executed commands**. The script places `HINCRBY` before `HSET` so numeric type errors cannot occur after the status is written; schema validation is still required and complex uncontrolled side effects should be avoided. On timeout after `EVAL`, the client can still hit `UNKNOWN_OUTCOME`. Version guards prevent some duplicate writes, but do not identify for certain who performed the previous write.

### 18.2. Latest-State Redis Projection Differs from Source Commands

A consumer receiving `OrderPaid(version=8)` usually wants to **apply only newer events** rather than insisting expected version equals 7; if event v8 arrives before v7, the right rule is `incomingVersion > currentVersion`, rather than requiring exact increments of 1 when the read model is allowed to ingest newer snapshots. Timelines/audit logs need different rules so events are not dropped.

The script above illustrates command-style CAS; for a latest-state projection, replace the guard with **compare incoming sourceVersion greater than current** and update status/version in one script or atomic command. If events can have version gaps and business logic requires strict completeness, implement gap detection/replay.

## 19. Cache-Aside, Stale Reads, and the Authoritative Source

In this module, suppose **MongoDB** is the authoritative order status store; Redis holds a summary cache; Cassandra holds timelines; Neo4j holds relationship read models. A cache-aside read flow:

~~~mermaid
sequenceDiagram
    participant API as Java Order API
    participant RED as Redis cache
    participant M as MongoDB source
    API->>RED: GET cache:order:O-1024
    alt Cache hit and fresh enough
        RED-->>API: OrderSummary
    else Cache miss / stale
        RED-->>API: null or v7
        API->>M: Read authoritative order
        M-->>API: PAID, v8
        API->>RED: Cache v8 with TTL
    end
~~~

### 19.1. A Cache Miss Does Not Mean the Resource Does Not Exist

If `get` returns `null`:

- The key has not been created yet.
- The TTL expired.
- Redis evicted the key under memory pressure.
- A writer used a different serializer/namespace and wrote **different key bytes**.
- The projection has not yet received the latest event.

Therefore, a `GET /orders/{id}` needing an **authoritative 404** must never return 404 solely because Redis missed. It must read from the authoritative source or follow the published read policy.

### 19.2. Cache-Aside Races When Two Requests Populate Concurrently

~~~text
T1 Reader A reads MongoDB version 7
T2 Writer B commits MongoDB version 8
T3 Reader C reads MongoDB version 8, writes Redis v8
T4 Reader A writes Redis v7 (if no version guard exists)
~~~

Redis ends up **regressing to v7** even though the source is at v8. Short TTLs alone do not prevent instantaneous staleness; store `sourceVersion` and enforce **conditional writes** in Redis or proper invalidation rules. An unconditional `SET` is dangerous when concurrent readers populate the cache.

### 19.3. Returning Results Immediately After a Command

If a payment POST returns `status=PAID,version=8` from the MongoDB commit, the UI can use that result directly instead of re-reading a v7 cache. If a subsequent GET requires **read-your-writes**, pass `minVersion=8` and accept Redis only if the cache reaches that version; otherwise, fall back, wait boundedly, or return a pending status per contract.

Redis cache does not replace the MongoDB source for payment decisions, state transitions, or access checks demanding strong correctness.

### 19.4. Cache Stampede and Negative Caching

When a hot key's TTL expires, concurrent requests can stampede MongoDB:

- Add TTL jitter so batches of keys do not expire simultaneously.
- Apply local single-flight/request coalescing per instance or an appropriate refresh strategy.
- Negative caching for not-found **only when read policy allows**, with short TTLs and invalidation when the resource appears.
- Do not use a Redis key with TTL and treat it as a complete distributed lock for critical side effects; if using leases/fencing, use an explicit protocol.

## 20. Classifying Redis Results and Errors in Java

Redis outcomes are not always expressed via exceptions. Several valid checks return `null` or `false`:

| Scenario | Common Signal | Proper Interpretation |
|---|---|---|
| `GET` missing key | `null` | Cache miss / absent key on that read path |
| `HGET` missing field | `null` | Absent field; the key itself may also be absent |
| `SET NX` did not create | `false` | Key already existed when executed |
| `SADD` existing member | `0` | No new member added |
| `ZADD` existing member | Result depends on flags/semantics | May update score rather than adding a new member |
| `LPOP` empty List | `null` | No element to pop |
| Pipelined/transactional queue | Immediate return may be `null` | Not the command result until pipeline/EXEC finishes |
| Connection/TLS/auth timeout | Spring Data/driver exception | Infrastructure error; must not be turned into a miss |
| Wrong Redis data type | Redis error mapped to exception | Wrong command group/schema; not not-found |
| Timeout after write command | Exception, uncertain outcome | Server may have applied it; needs idempotency |

### 20.1. Never Catch All RuntimeExceptions and Return Null

~~~java
// ANTI-PATTERN — DO NOT use in production.
try {
    return redis.opsForValue().get(key);
} catch (RuntimeException failure) {
    return null; // Wrong: timeouts get treated as cache misses.
}
~~~

If a cache read fails, the application may **fall back to the source** for degradable features, but must record `CACHE_UNAVAILABLE` in telemetry and shield the source from thundering herds. Do not let unbounded fallbacks overload MongoDB during a full Redis cluster outage.

### 20.2. Retries Must Follow Operation Semantics

| Operation | Is Retry Unconditionally Safe? | Why |
|---|---|---|
| `GET`, `HGET` | Usually bounded-retryable on transient errors | No write side effects, though still consumes deadline |
| `SET key same value` | Byte-value idempotent | TTL, concurrency, and other side effects must be considered |
| `INCR`, `HINCRBY` | **No** when exact counts are required | Re-execution can double-increment |
| `LPOP` | **No** | May pop/remove an element whose response is lost |
| `XADD` | **No** if generating a new entry ID each time | Duplicate events on lost ACK |
| Versioned CAS script | Blocks some replays, yet outcome can remain unknown | Retry may return version conflict caused by the first attempt |
| Consumer ACK | Must pair with idempotent effects | Repeated ACKs and redeliveries have specific semantics |

When the caller does not know whether a command ran, persist/reuse a **commandId/eventId** at the appropriate source scope and reconcile instead of retrying blindly.

## 21. Performance, Clustering, and Operations

### 21.1. End-to-End Latency Differs from Server Execution Time

Fast Redis execution does not guarantee every endpoint is fast. Latency also includes **connection acquisition, TLS, JSON serialization, round trips, network RTT, blocking calls, and hot-key contention**. Measure p50/p95/p99, throughput, and timeouts per operation; compare single `GET` against Lua scripts, large `SMEMBERS`, deep `ZRANGE`, or thousands of commands in one request.

### 21.2. Never Use KEYS to Explore Large Production Datasets

`KEYS pattern` can cause massive server work on large keyspaces. Use `SCAN` or cursor-based scanning when incremental iteration is required; note that SCAN **does not provide a consistent snapshot** over changing keyspaces and may emit duplicates.

Full-collection reads like `SMEMBERS`, `HGETALL`, `LRANGE 0 -1`, or unbounded `ZRANGE` can return huge payloads. Bound sizes, use cursors/ranges, and enforce API limits.

### 21.3. Redis Cluster and Multi-Key Commands

Redis Cluster shards the keyspace into **hash slots**. For most multi-key operations, transactions, and scripts, keys must share a compatible slot; otherwise Redis returns `CROSSSLOT`. Use hash tags deliberately for groups of keys that must coordinate, without cramming the whole system into one slot.

Redis replication/failover can be asynchronous; a primary acknowledging a write **does not mean every replica has caught up**, and durability guarantees depend on persistence/replication policies. For durable source data, never treat Redis cache as the sole source just because the template returned normally.

### 21.4. Suggested Metrics

| Metric | What to Monitor |
|---|---|
| `redis_command_latency_p95/p99` | Latency by GET/SET/HGET/SCRIPT/STREAM groups |
| `redis_timeout_total` | Timeout errors, split by read/write |
| `redis_pool_wait` | Connection wait times, busy connections |
| `cache_hit_ratio` | Load absorbed by the cache |
| `cache_stale_read_total` | Reads failing minVersion |
| `redis_evicted_keys` | Memory pressure evicting cache keys |
| `redis_memory_used` | RAM growth, fragmentation, and TTL coverage |
| `stream_pending_count` | Slow/non-ACKing consumers |
| `stream_oldest_pending_age` | Age of oldest pending entry |
| `consumer_redelivery_total` | Duplicates/retries in workflows |
| `crossslot_error_total` | Multi-key operations incompatible with topology |
| `serialization_failure_total` | Schema/codec incompatibilities |

Never use raw `userId`, `orderId`, or `eventId` as metric labels; use bounded labels like `operation`, `result`, `serializer`, `dataType`, and `databaseRole`. Access-controlled traces/logs are appropriate for inspecting a specific key.

## 22. Testing Serialization, TTL, Data Structures, and Concurrency

### 22.1. Why Mock Tests Are Not Enough

Mocking `StringRedisTemplate` verifies which method name was called, but cannot prove real Redis will:

- Store keys/values in the expected byte layout.
- Reject a `GET` against a Hash key.
- Apply `SET NX` atomically with two concurrent writers.
- Count TTL accurately and expire keys.
- Execute Lua/CAS without interleaved commands.
- Raise `CROSSSLOT` in Redis Cluster.
- Exhibit pending/redelivery and `XACK` behavior as designed.

Integration tests should run against an isolated test Redis instance or container matching the target version/topology; never test evictions or failovers against production data.

### 22.2. String Serializer Compatibility Test Example

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class RedisStringTemplateIT {
    @Autowired StringRedisTemplate redis;

    @Test
    void valueCanBeReadBack() {
        String key = "test:redis:hello";
        try {
            redis.opsForValue().set(
                key, "xin-chao", Duration.ofSeconds(30)
            );
            assertEquals("xin-chao", redis.opsForValue().get(key));
        } finally {
            redis.delete(key);
        }
    }
}
~~~

This is an **integration test skeleton**: it requires a configured test Redis instance, test isolation, distinct key namespaces per execution to avoid interference, and the matching Spring Boot environment. It **has not been executed** while authoring this lesson.

### 22.3. Required Test Matrix

| Test Case | Expectation |
|---|---|
| String template SET/GET text | Redis CLI shows expected text bytes format |
| Typed RedisTemplate JSON round-trip | Reads DTO back with exact schema/version, no Java serialization |
| Two templates with different keySerializers | Demonstrates distinct key bytes and cause of cache miss |
| Value with TTL | Key expires; distinguishes -1/-2 TTL values |
| Two clients `SET NX` on same key | One succeeds creating, the other is rejected |
| `INCR` retry after lost ACK | Risk of double-counting; app reflects policy |
| Missing Hash field / missing key | `HGET` is not mistaken for infrastructure failure |
| Lua CAS version 7 | One update succeeds; stale snapshot cannot overwrite |
| Lua version field wrong type | Data exception is not converted to conflict |
| List `LPOP` and crash | Exposes pending/recovery requirement if used as a queue |
| Set duplicate add | Member is not duplicated; return count interpreted properly |
| Sorted Set same-member score | Updates member's score instead of adding duplicate |
| Stream consumer crash before ACK | Entry remains pending/redelivered; idempotent consumer |
| Cache populate v7 after v8 | Version guard prevents cache rollback |
| Redis downtime | Bounded fallback; technical error is not turned into 404 |
| Cluster cross-slot | Multi-key command/script rejected across different slots |

### 22.4. Idempotency Testing Requires Two Failure Points

**Point A:** the server applied the command, yet the ACK back to Java was lost. **Point B:** the consumer wrote the effect to Redis or destination store, yet the broker/Stream ACK was not sent. These are the two paths where messages/commands re-execute; a test merely calling `setIfAbsent` twice sequentially does not prove the application handles both.

## 23. Lab Exercise: Designing a Redis Adapter for Order Service

**Context:** A Java service stores authoritative orders in MongoDB. Redis serves as:

- Order summary cache for UI views.
- Hash storing `status` and `sourceVersion` for fast lookups.
- Set storing product tags.
- Sorted Set storing top customers by points.
- Stream acting as a read-model update channel; Cassandra holds timelines, Neo4j holds purchase relationships.

### Requirements

1. Configure `StringRedisTemplate` and a `RedisTemplate<String,OrderSummary>` with explicit key/value serializers. Describe the **byte format** of each template.
2. Create key `cache:order:T-01:O-42` containing JSON `OrderSummary(status=PAID,sourceVersion=8)` with a 2-minute TTL. Try reading that key with a template using a different key serializer and explain the outcome.
3. Use `opsForValue().setIfAbsent` with TTL to mark an event as seen. Distinguish `true`, `false`, and **timeout**. Why is a Redis marker insufficient as payment idempotency?
4. Use a Hash to store `status` and `sourceVersion`. Write a Lua CAS script updating status when expectedVersion matches, then test two concurrent writers.
5. Use `opsForList` to build a FIFO demo. Explain what happens when a worker dies **after LPOP before processing**; compare with Streams.
6. Use `opsForSet` to add tag `gift` twice. Does the second call throw an exception?
7. Use `opsForZSet` to store a leaderboard and fetch the top 10. If two customers have the same score, how should tie-breaking be verified?
8. Use `StreamRecords.string` to publish an `OrderPaid` event with `eventId` and `sourceVersion`; describe how the consumer group ACKs and handles redelivery.
9. Suppose MongoDB already has version 8 while Redis has version 7. Design `GET /orders/O-42?minVersion=8` and a safe fallback path.
10. When event version 7 arrives **after** version 8, write the Redis latest-state update rule so state does not regress. Should Cassandra timeline drop event version 7?
11. Use `executePipelined` to seed 100 independent keys. Explain why pipelining is not a transaction and why batch sizes should be bounded.
12. Define metrics and integration tests for TTL, serializer mismatch, Redis timeout after write, script schema error, cache stampede, and Stream redelivery.

### Solution Guidelines and Evaluation Criteria

- **Templates/serializers:** StringRedisTemplate keys are UTF-8 strings; DTOs use explicit JSON serializers matching the Spring Data version. Requires round-trip tests on real Redis.
- **SET NX:** Atomic conditional command on one key; `false` means condition not met, not network failure; timeout is an indeterminate outcome.
- **Hash CAS:** Use `KEYS[1]`, `ARGV` in Lua; check sourceVersion and update status/version in one script. For latest-state projections, enforce **incomingVersion is newer**.
- **List/Stream:** List pops offer no built-in ACK/durable pending tracking; Stream consumer groups provide pending entries and ACK, yet still require idempotent consumers.
- **Cache consistency:** Cache miss or stale version does not prove MongoDB lacks the order; fall back to source and configure TTL/invalidation per SLO.
- **Projections:** Redis latest-state keeps only the newest state; Cassandra timelines must preserve valid historical events by eventId rather than deleting older events just because v8 arrived.
- **Performance:** Pipelining cuts RTTs but is non-atomic; avoid fetching giant Hashes/Sets/Lists wholesale; measure p95/p99, memory, backlog, and serialization errors.

## 24. Spring Data Redis Deployment Checklist

1. **Purpose:** Is Redis a cache, authoritative store, rate limiter, leaderboard, or event transport? Are consistency/durability guarantees documented?
2. **Templates:** Chosen `StringRedisTemplate` or `RedisTemplate<K,V>` with an explicit format?
3. **Serializers:** Are key/value/hashKey/hashValue all explicitly configured and cross-service tested?
4. **API Versions:** Are Spring Data Redis 3.x/4.x, Jackson 2/3, and Lettuce/Jedis drivers compatible?
5. **Key Namespace:** Tenant-scoped, safe identifiers, stable data type, bounded cardinality?
6. **TTL:** Which keys need expiration; do writes/updates preserve or wipe TTL; tested -1/-2 and eviction?
7. **Values:** Do `GET/SET/INCR` match byte formats; do counter retries account for duplicates?
8. **Hash:** Are field serializers and schemas agreed upon; do multi-command HGET/HSET flows need CAS?
9. **List:** Is ACK/recovery needed? If so, is raw List pop sufficient?
10. **Set:** Not assuming Set order; using SCAN/ranges and bounding large sets?
11. **ZSet:** Is double-precision score appropriate; tie-break and top-N match business rules?
12. **Geo/HLL/Bitmap:** Are approximation error, offset bounds, or coordinate limits understood?
13. **Stream:** Are eventId, consumer groups, pending, ACK, replay, retention, and poison handling addressed?
14. **Pipelining/Transactions:** Distinguished RTT-reducing batches from atomic command groups; proper connection/SessionCallback?
15. **Lua:** Does the script validate data, handle errors/unknown outcomes, and respect key/slot limits?
16. **Cache:** Are source reads, invalidation, cache stampede, negative caching, and minVersion contracted?
17. **Cluster/HA:** Cross-slot, failover, replica lag, persistence, and topology tested?
18. **Errors:** Distinguished null/false/0 from exceptions and indeterminate timeouts?
19. **Security:** TLS, credentials, key/PII hygiene, safe deserialization, log redaction, and Redis ACL permissions?
20. **Operations:** Monitoring p95/p99, pool wait, memory, evictions, hit ratio, Stream lag, and error rates?
21. **Testing:** Integration tests against real Redis covering concurrent writers, scripts, TTL, serializers, and crash/retry?

## 25. Key Takeaways

**`StringRedisTemplate`** is a convenient choice for text keys/values; **`RedisTemplate<K,V>`** offers more flexible Java type mapping, but demands **consistent serializers**. Redis knows nothing about your POJOs; keys, values, and hash fields are ultimately raw bytes, and the Redis data type dictates which command group applies.

Pick **`opsForValue`, `opsForHash`, `opsForList`, `opsForSet`, and `opsForZSet`** by their true semantics instead of flattening everything into JSON Strings. When appropriate, use **Geo, HyperLogLog, Bitmap, or Streams**, remembering that ordering, uniqueness, accuracy, ACK, and retention **differ across structures**.

Redis executes **single atomic commands**, Lua scripts, transactions, and pipelines; yet none of them **create cross-store transactions spanning MongoDB, Cassandra, Neo4j, or external services**. Design key namespaces, TTLs, versions, idempotency, fallbacks, and error observability up front. A solid Redis adapter is not merely fast at reading and writing: it **uses the right data types, enforces explicit serialization, rejects out-of-order updates, and recovers cleanly from timeouts, failovers, and duplicate deliveries**.

### Official References

- [Spring Data Redis – Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html)
- [Spring Data Redis – Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Spring Data Redis – Redis Transactions](https://docs.spring.io/spring-data/redis/reference/redis/transactions.html)
- [Spring Data Redis – Pipelining](https://docs.spring.io/spring-data/redis/reference/redis/pipelining.html)
- [Spring Data Redis – Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html)
- [Spring Data Redis – RedisTemplate API](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/RedisTemplate.html)
- [Spring Data Redis – JacksonJsonRedisSerializer API (4.x)](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/serializer/JacksonJsonRedisSerializer.html)
