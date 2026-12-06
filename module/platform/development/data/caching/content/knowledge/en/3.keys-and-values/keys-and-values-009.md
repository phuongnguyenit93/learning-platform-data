# Choosing Cache Value Structure and Serialization Format

> **Module:** DATA_CACHING · **Chapter:** Keys and Values
>
> Caching reduces latency and data source load, yet values placed in a cache must have **accurate content, reasonable size, cross-version readability, and safe decoding**. This lesson focuses on the question: *What data should be stored, in what structure, and in which serialization format?* These choices directly impact cache hits, bandwidth, memory, TTL, eviction, invalidation, stampede prevention, and operations across Caffeine, Redis, or Spring Cache.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business data model**, **cache value structure**, and **serialization format**.
2. Choose among whole objects, projections, immutable objects, fragmented structures, and Redis data types based on access patterns.
3. Compare JSON, CBOR/MessagePack, Protocol Buffers, Avro, and language-native serialization on size, performance, compatibility, and security.
4. Build versioned data contracts with TTL and decode-error policies so rolling deployments remain stable.
5. Measure encode/decode cost, memory, bandwidth, latency, and origin-load reduction rather than choosing formats by intuition.

## 2. Distinguishing Three Commonly Confused Layers

Suppose an API displays a product card with name, reference price, and thumbnail. The source record may carry many more attributes: long descriptions, revision history, category relationships, admin metadata, and internal fields.

| Layer | Design Question | Example |
| --- | --- | --- |
| **Source model** | How does the authoritative system store data? | `product`, `price`, `image` tables, ORM relations |
| **Cache value** | Exactly which fields must a cache hit return? | `ProductCardV2(productId, title, amount, currency, imageUrl, updatedAt)` |
| **Storage/wire format** | How is the value turned into bytes or cache-store structures? | UTF-8 JSON, Protocol Buffers, Redis Hash, or Java object in Caffeine |

You do not need, and usually should not, copy the entire source entity into the cache. A cache value is a **read contract** serving a specific purpose. Source schemas evolve for storage; cache values evolve for read needs and compatibility policies.

```mermaid
flowchart LR
    A["Authoritative data source"] --> B["Query + map to Cache DTO"]
    B --> C["Value with schema version"]
    C --> D{"Cache provider"}
    D -->|Caffeine| E["In-JVM object"]
    D -->|Redis| F["Serialize / encode"]
    F --> G["Bytes / String / Hash in Redis"]
    G --> H["Decode + validate"]
    E --> I["Serve read path"]
    H --> I
```

**Key distinction:** Caffeine can hold direct references to Java objects, so some cases need no per-read/write serialization. Redis is an external service: data travels over the network and requires agreed encoding/serializer conventions. Spring Cache is an abstraction; physical storage depends on the configured `CacheManager`/provider.

## 3. Choose Value Shape Before Choosing Format

### 3.1. Store Just Enough Value for the Use Case

Suppose an entity has 35 fields, yet a listing page renders only 6. Storing a small projection is usually better than storing the entire entity:

```java
// Cache-specific value for a product card.
public record ProductCardV2(
        int schemaVersion,
        long productId,
        String title,
        String amount,       // Decimal string, avoid double for money.
        String currency,
        String thumbnailUrl,
        long updatedAtEpochMillis
) {}
```

Benefits of DTOs/projections:

- Shrinks each value so more entries fit in the same RAM budget.
- Reduces data serialized, sent over the network, and decoded.
- Prevents accidentally caching sensitive fields, ORM relations, or internal objects.
- Stabilizes reader-facing structure even as storage entities evolve.

**Do not blindly trim fields while ignoring business requirements.** If another API needs more fields, use an appropriate DTO or a separate cache with a clear lifecycle. Avoid a "superset" DTO shared by every screen if most fields go unused.

### 3.2. Whole Object or Split Up?

| Value Structure | Best When | Trade-Offs |
| --- | --- | --- |
| **Whole object** | Almost all fields are read and updated together | Changing one field may require rewriting the whole value |
| **Small screen/API projection** | Each use case needs a small, stable field set | Multiple copies of the same underlying item may live in separate caches |
| **Split by component** | Components have vastly different update rates or TTLs | More reads; must handle partial desynchronization between fragments |
| **Structured collections** | Need element-level operations like add/remove member or ranking | Requires consistency design, bounded item counts, and refresh workflows |
| **Computed / snapshot values** | Expensive aggregations heavily read with identical inputs | Must bind to a period or version to avoid serving overly stale snapshots |

For example, product descriptions and inventory usually have very different freshness demands. Avoid forcing them into one value with a shared TTL if descriptions refresh hourly while displayed stock refreshes frequently. Even when caching stock for display, **order confirmation must still check and update stock at the authoritative source with proper concurrency controls**.

Conversely, splitting a product card into ten separate keys can multiply Redis calls from one to ten. Weigh round-trip overhead, assembly consistency challenges, and pipelining/batching before splitting.

### 3.3. Prefer Immutable Data at the Cache Boundary

In local Caffeine caches, the exact same object can be shared across threads. If one request mutates a list/map inside the value and another reads it later, cached data gets corrupted without any source update.

```java
// Avoid placing ORM entities with mutable/lazy state directly into cache.
@Cacheable("productCards")
public ProductEntity getProduct(long id) { /* ... */ }

// Better: use a projection without shared mutable state.
@Cacheable("productCards")
public ProductCardV2 getProductCard(long id) { /* ... */ }
```

For collections, use immutable copies (e.g., `List.copyOf(...)` when elements are also safe) or design deeply immutable DTOs. A `record` only prevents reassigning fields via accessors; it does **not** automatically make a `List` containing mutable elements deeply immutable.

Never put Hibernate proxies, lazy associations, or session/transaction-bound objects into a shared cache. Beyond serialization issues, re-accessing them can cause lazy-loading errors, reference cycles, or leaks of internal fields.

## 4. Which Structures Does Redis Store Values In?

Redis supports multiple data types; choosing a structure means more than "Redis holds JSON". The goal is supporting the operations you actually need with bounded lifetime and size.

| Redis Type | Example Usage | Strengths | Considerations |
| --- | --- | --- | --- |
| **String** (binary-safe) | JSON or Protobuf bytes of a DTO; simple counters | One key, one value; convenient whole get/set; per-key TTL | Updating one field typically rewrites whole payload; mind size and bandwidth limits |
| **Hash** | Multiple fields of a small object | `HGET`/`HSET` access fields without fetching the whole object | Field values still need encoding; consider per-field lifecycles and multi-field consistency |
| **List** | Ordered lists, simple queues | Push/pop at both ends, range access | Not the default for every collection; must bound length |
| **Set** | Unordered ID sets, membership checks | Add/remove/membership test | No ordering guarantees; related data may need extra keys |
| **Sorted Set** | Leaderboards, top-N, score-ordered priority | Ordered by score, rank range queries | Scores have floating-point precision limits; requires rank updates and pruning stale members |

Example storing a whole object as a String:

```text
SET catalog:card:v2:tenant:42:id:982
    '{"schemaVersion":2,"productId":982,"title":"Sổ tay","amount":"129000","currency":"VND"}'
    EX 120
```

These lines are **conceptual syntax**: in Redis CLI, `SET` and the JSON value must be passed properly on one command or via a Redis client. Do not copy all three lines verbatim as a finished CLI command. With `StringRedisTemplate`, you can write JSON as a Redis String and set a two-minute TTL in a single `set(key, json, Duration)` call.

If the app needs to update fields like `title` and `thumbnail` independently inside a Redis Hash, a Hash works—but consider that readers may observe fields from different update moments. Redis guarantees single commands are atomic; **multiple separate commands do not form an atomic object update**. Use appropriate atomic operations or pack a full snapshot when cross-field consistency is required.

**Per-key TTL** is the standard Redis rule. Per-field TTL support in Hashes depends on the Redis version and features in use; never assume Hash fields expire identically to keys. Updating a field also does not automatically refresh the key's overall TTL as intended.

## 5. Choosing a Serialization Format

*Serialization* turns values into strings/bytes for storage or transport; *deserialization* reconstructs meaningful application values. The right format depends on consumer languages, schema churn, size, and latency.

| Format | Advantages | Limitations / Prerequisites | Best Fit |
| --- | --- | --- | --- |
| **JSON (UTF-8)** | Easy to inspect and debug; ubiquitous cross-language; flexible field additions | Repeated field names, larger payloads than binary; CPU parse cost; requires number/date rules | Small-to-medium DTOs, polyglot services, operational transparency |
| **MessagePack / CBOR** | More compact binary than JSON on many datasets; preserves data types | Not human-readable directly; libraries and type conventions must align | Larger/high-volume payloads when services agree on an explicit codec |
| **Protocol Buffers** | Defined schema; compact binary; polyglot support; disciplined field evolution | Requires managing `.proto`, field numbers, schema compatibility; raw bytes harder to inspect | Multi-service shared caches/values or size/CPU-sensitive paths |
| **Avro** | Explicit schema, well-suited to data systems and schema evolution | Requires agreed schema distribution/resolution; heavier operations than JSON | Data pipelines and platforms with existing schema registries |
| **Java native serialization** | Convenient in some legacy Java setups | Tightly coupled to classes and JVM versions, high compatibility and untrusted-deserialization security risks | **Should not be the default** for Redis/shared caches |

No format is fastest or smallest across all data. For tiny DTOs, JSON may perform well enough that debuggability outweighs saving a few bytes. Across millions of large values, a stable binary codec can cut costs markedly. Decide using benchmarks on **representative data, target environment, and matching compression**.

### 5.1. JSON: Easy to Adopt, Requires Explicit Type Rules

Example payload:

```json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "title": "Sổ tay",
  "amount": "129000.00",
  "currency": "VND",
  "updatedAtEpochMillis": 1796000000000
}
```

- **Money:** use `BigDecimal` or decimal strings with explicit rounding rules; avoid `double` for monetary values needing decimal precision. Document unit conventions (dong, cents, minor units).
- **Time:** use ISO 8601 with offset/UTC or epoch timestamps with units in the field name. `1796000000000` must be read as **milliseconds**; confusing it with seconds produces wrong dates.
- **Large integers:** when JavaScript clients consume JSON, integers exceeding IEEE-754 safe precision may need string encoding; do not assume every consumer handles arbitrary 64-bit `long`s.
- **Unicode:** standardize on UTF-8 and string normalization rules if comparing/hashing; never truncate strings by arbitrary byte offsets.
- **Nulls and missing fields:** distinguish "field absent", "field present with null", and "empty value". Define default behavior on deserialization.

JSON field order usually does not matter when reading objects. However, if hashing/checksumming raw payload bytes, field order, number formatting, and whitespace alter results; use a strictly specified canonical encoding there.

### 5.2. Binary Codecs and Schema Evolution

With Protocol Buffers, keep field numbers stable and follow schema add/remove/type-change rules. Example:

```proto
syntax = "proto3";

message ProductCard {
  int64 product_id = 1;
  string title = 2;
  string amount_decimal = 3;
  string currency = 4;
  int64 updated_at_epoch_millis = 5;
}
```

Keep field numbers unchanged across schema edits; never reuse retired field numbers for new meanings. Adding fields can stay compatible for many consumers under Protobuf rules, yet changing the meaning of an existing field causes silent business bugs even when parsing succeeds. Test older readers before rollout.

With MessagePack/CBOR, binary compactness does not automatically yield a stable schema contract. Writing named-field maps needs versioning and unknown-field rules; writing positional arrays breaks if field order shifts. Choosing binary never replaces schema management.

### 5.3. Never Deserialize Arbitrary Untrusted Objects

Never deserialize untrusted bytes with mechanisms capable of instantiating arbitrary classes or executing dangerous gadgets. For JSON, deserialize into **explicitly defined DTOs**, bound payload size and nesting depth, and avoid enabling global polymorphic default typing on untrusted data. With Java native serialization, gadget/deserialization vulnerabilities are a major reason to avoid it as a default.

Redis sitting on an internal network does not make every payload unconditionally trusted: misconfigurations, wrong-key writes, operational mistakes, or multiple services sharing access can all introduce invalid payloads.

## 6. Key Versions and Value Versions Are Distinct

Consider the key:

```text
catalog:card:key-v3:tenant:42:id:982
```

Here `key-v3` is the version of the **key convention**. The payload may carry `schemaVersion: 2` — the version of the **value structure**. Manage these two versions independently.

| Change | Key Version | Value Schema Version |
| --- | --- | --- |
| Adding tenant to key for data isolation | Usually needs change | Can remain unchanged |
| Adding optional field old readers safely ignore | Can remain unchanged | May bump per compatibility policy |
| Changing `amount` unit from dong to cents while keeping field name | May need new namespace to separate data | **Must treat as semantic change**; rename field/schema explicitly |
| Switching from JSON to Protobuf | May change key or codec marker | Must identify format and test cross-version reads |
| Raising TTL only from 2 to 5 minutes | Not necessary | Not necessary |

For multi-instance rolling deployments:

1. Determine **how long old and new app versions coexist**.
2. Pick a reader strategy: new readers understand old payloads, or switch namespaces and allow cache misses to reload.
3. Choose when writers begin emitting new payloads. Never let new writers write payloads into a shared namespace that old readers cannot decode.
4. Bound TTLs on old payloads and plan cleanup of old namespaces; monitor hit/miss and decode errors during rollout.

**Do not rely solely on Java class names** as long-lived schemas in distributed caches. Renaming packages, moving classes, or running two releases concurrently can break deserialization of older payloads.

## 7. Spring + Redis Illustration: Caching a Contracted JSON DTO

The example below illustrates boundaries across DTO, JSON, and Redis. The cached value carries a version and screen-specific fields; the source remains the system of record.

```java
// ProductCardPayloadV2.java
public record ProductCardPayloadV2(
        int schemaVersion,
        long tenantId,
        long productId,
        String title,
        String amount,
        String currency,
        long updatedAtEpochMillis
) {}
```

Assume `ProductCardSource` exposes `load(long tenantId, long productId)` returning `ProductCardPayloadV2`. A Redis String cache reader/writer can look like:

```java
// ProductCardCache.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCardCache {
    private static final int SCHEMA = 2;
    private static final Duration TTL = Duration.ofMinutes(2);

    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final ProductCardSource source;

    public ProductCardCache(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            ProductCardSource source
    ) {
        this.redis = redis;
        this.mapper = mapper;
        this.source = source;
    }

    public ProductCardPayloadV2 get(long tenantId, long productId)
            throws JsonProcessingException {
        // tenantId must come from authenticated context and pass authorization.
        String key = "catalog:card:key-v3:tenant:"
                + tenantId + ":id:" + productId;

        String json = redis.opsForValue().get(key);
        if (json != null) {
            try {
                ProductCardPayloadV2 cached =
                        mapper.readValue(json, ProductCardPayloadV2.class);
                if (cached.schemaVersion() == SCHEMA
                        && cached.tenantId() == tenantId
                        && cached.productId() == productId) {
                    return cached;
                }
            } catch (JsonProcessingException badPayload) {
                // Record decode_error metric; treat as miss and reload from source.
            }
        }

        ProductCardPayloadV2 fresh = source.load(tenantId, productId);
        if (fresh.schemaVersion() != SCHEMA
                || fresh.tenantId() != tenantId
                || fresh.productId() != productId) {
            throw new IllegalStateException("Invalid source projection");
        }
        redis.opsForValue().set(key, mapper.writeValueAsString(fresh), TTL);
        return fresh;
    }
}
```

This is an architectural illustration, not production-ready code. Pieces to complete:

- Enforce **authorization** before reading/returning results; the code here only illustrates verifying scope encoded inside the value.
- Catch and measure Redis connection errors, timeouts, and deserialization errors; decide source fallback vs. error return per business criticality. Never let corrupted payloads cause uncontrolled retry loops.
- Handle concurrent misses on hot keys (single-flight or equivalent) to prevent cache stampedes.
- Configure timeouts, TTL, and `maxmemory`/eviction on Redis per operational targets; never cache all errors or nulls by default.
- Define **after-commit invalidation** when product data changes; the 2-minute TTL is illustrative, not universal.
- Address races: a slow stale read can write an old snapshot after another request invalidated the key. For strict freshness, use source revisions/versions or controlled updates.

With Spring Cache, `@Cacheable` methods can return DTOs directly while `RedisCacheManager` uses a JSON value serializer. Choose an **explicit serializer and verify compatibility** rather than assuming every `CacheManager` uses JSON or identical encodings. With Caffeine, returning immutable DTOs avoids per-read serialization, though you must guard against multiple threads sharing the same object.

## 8. Payload Compression: When Is It Worth Trying?

Compression shrinks Redis memory and network bytes, yet costs CPU for compression/decompression, memory allocations, and potentially higher p95/p99 latency.

Illustrative example for a 40 KiB value:

```text
Original JSON:   40 KiB
Compressed:      12 KiB
Bytes saved:     28 KiB
Added overhead:  compress + decompress + header/codec
```

Actual results depend on content, codec, compression level, CPU, network, and value size. A 200-byte JSON payload can grow **larger** after compression due to headers and metadata.

If compressing:

1. Benchmark separately by payload size bucket and data type; set a compression size threshold from measurements.
2. Include a **codec identifier/version** in the envelope so readers know how to decode.
3. Enforce decompressed size limits and structure depth caps to prevent resource-exhaustion payloads.
4. Track encode/decode latency and CPU, not only Redis memory.
5. Verify rolling-deploy compatibility: can older readers decode the new envelope?

Compression does not fix bloated values, unbounded cardinality, or flawed TTL/invalidation. Optimize value structure first.

## 9. Value Size, Memory, and Lifecycle

A rough memory estimate:

```text
Payload RAM ≈ active entries × average payload size
Actual RAM  > Payload RAM
```

For example, 200,000 keys × 6 KiB/value ≈ **1.14 GiB payload alone** (200,000 × 6,144 bytes ≈ 1.23 GB decimal). Redis also spends memory on keys, internal structures, allocators, hash tables, fragmentation, and operational buffers. Caffeine adds JVM object headers and GC overhead. Payload calculations alone **are not** actual RAM sizing.

Practical rules:

- Never cache unbounded objects or collections; cap element counts and byte sizes.
- Match TTL to business freshness; longer TTLs raise hit rates yet keep stale data and occupy RAM longer.
- Choose eviction policies matching access patterns and test behavior when full; frequent evictions trigger repeated origin queries.
- For oversized values, consider caching compact summaries or ID lists and batch-loading details, **provided** round trips and consistency stay controlled.
- Test cold starts, cache loss, and simultaneous key expirations; origin reads must survive miss bursts.

### Frequently Changing Objects

Do not bundle stable data and rapidly changing data into one value with a long TTL just because the stable part gets high hits. For instance, `ProductDescription` rarely changes while `StockDisplay` changes frequently; splitting caches by lifecycle reduces staleness risk. Still, **prices/stock used for checkout decisions** must be verified at the authoritative source with proper concurrency controls.

## 10. Null, Not Found, and Corrupted Data

These states are distinct:

| State | Meaning | Handling |
| --- | --- | --- |
| **Cache miss** | Key absent or expired/evicted | Read source and consider populating cache |
| **Key present, valid value** | Usable snapshot per contract | Return when scope, schema, and freshness match |
| **Not found at source** | Object truly does not exist at read time | May short-term negative-cache if business allows |
| **Not authorized to view** | Object may exist yet caller lacks permission | Do not confuse with "does not exist"; never share across permission scopes |
| **Unreadable payload / schema mismatch** | Serializer error, deploy mismatch, wrong-key write, or corruption | Record metric, discard payload, reload source or handle safely |
| **Source timeout / 500 error** | Unknown whether business data exists | Never default-cache as null/404 |

If caching nulls, verify how the provider represents null; Spring Cache and Redis configs vary in allowing or skipping nulls. A "not-found" *sentinel* should carry an explicit status type, short TTL, and access-scoped key. Never cache a 403 as a shareable 404.

Corrupted values must be handled safely. Treating incompatible schemas as misses and reloading from source is usually reasonable, yet if every instance repeatedly fails decoding the same hot key, delete/quarantine the broken key or throttle retries. Never deserialize unconstrained types just to "make it parse".

## 11. End-to-End Performance Measurement

The cost of a distributed cache hit is not merely Redis reading bytes:

```text
L_hit ≈ network round-trip
      + lookup
      + transfer(value)
      + deserialize/decompress
      + post-read processing

L_miss ≈ cache lookup
       + source query/compute
       + serialize/compress
       + cache write
       + other overhead
```

If the source takes 3 ms while Redis read + large value transfer + decoding takes 5 ms, a cache hit can be slower than a direct read. Evaluate origin load, stability, and high-traffic throughput before concluding. With Caffeine, network cost is zero yet object size affects heap, GC, and eviction.

| Measurement Group | Metrics to Collect | What to Learn |
| --- | --- | --- |
| Payload | Size p50/p95/p99, total bytes per cache name, compression ratio | Does the format/structure duplicate excessive data? |
| CPU | Serialize/deserialize duration, GC, allocation rate | Does the codec bottleneck under high throughput? |
| Latency | End-to-end p50/p95/p99 for hits/misses, Redis time | Does caching actually improve user experience, including tail latency? |
| Memory | Redis used memory, fragmentation, key/eviction counts; JVM heap for Caffeine | Does footprint fit operational budgets? |
| Reuse | Hit rate, miss rate, key cardinality, hot keys | Are values reused often enough to pay off? |
| Correctness | Decode errors, schema mismatches, stale reads over threshold | Are rollout, serializers, and invalidation working? |
| Source protection | Origin QPS, CPU, latency, and errors | Does cache reduce real load or merely shift it elsewhere? |

### A Minimal Benchmark

1. Pick three representative value tiers: small (hundreds of bytes), medium (a few KiB), large (tens of KiB), with production-like types and values.
2. For each tier, measure JSON and an alternative codec (if justified): byte size, encode/decode time, allocations, and old/new version readability.
3. Test with Caffeine and/or Redis matching your target architecture; measure hits, misses, cold starts, and high load.
4. Verify source updates, key deletions, TTL expiration, evictions, malformed payloads, and Redis disconnects.
5. Select an option only when latency/origin-load gains outweigh RAM, CPU, bandwidth, and operational complexity.

Never rely on one local microbenchmark with trivial synthetic data as final proof; re-verify under representative key distributions, value sizes, and concurrency.

## 12. Applied Scenarios

### Scenario A — Caffeine for Internal Lookup Tables

A Java app reads a small, rarely changing status-code table heavily across threads. Recommendation: cache an immutable `Map`/DTO with TTL or update invalidation; set `maximumSize`; measure hit rate, RAM, and GC. Do not force objects into JSON per read when cross-instance sharing is not needed.

### Scenario B — Redis for Multi-Instance Product Cards

Multiple Spring instances serve a product card with ID, name, reference price, and image. Recommendation: compact DTO with `schemaVersion`, keys scoped by tenant and locale if applicable, Redis String JSON or a benchmarked binary codec; finite TTL and post-update invalidation. For checkout price confirmation, verify through the authoritative business path. Measure value size, parse time, bandwidth, and rolling-deploy compatibility.

### Scenario C — Continuously Updated Leaderboards

An API fetches the top 100 from thousands of items whose scores change frequently. Recommendation: consider a Redis Sorted Set to update scores and read ranks directly instead of re-serializing a large JSON list on every change. Verify score type suitability, tie-breaking rules, element bounds, TTL, and synchronization with the authoritative source. If updates are extremely frequent or strictly transactional, evaluate the data architecture before relying on Redis as sole storage.

### Scenario D — Caching Full ORM Entities

A team stored `OrderEntity` objects containing lazy relations, payment info, and internal fields in Redis using Java native serialization. After deployment, decode errors spiked and sensitive fields appeared in cache. Recommendation: stop caching raw entities directly; define data actually required by the view; build a field-restricted DTO, safe serializer, schema version, and new namespace; apply TTL and clean up old data per policy. Strictly enforce authorization and never use cache as the transactional decision source.

## 13. Checklist Before Choosing Value/Serializer

- [ ] Cache value is defined from the **read use case**, not blindly copying source entities.
- [ ] Evaluated whole object, projection, splitting, or Redis structures by access pattern.
- [ ] Quantified value size, key count, mutation frequency, and freshness targets.
- [ ] Standardized representations for money, time, large integers, Unicode strings, null, and not-found states.
- [ ] Chose format based on consumers, benchmarks, and compatibility; justified binary/compression clearly.
- [ ] Cache DTO/value is versioned with a rolling-deploy plan; not coupled to language class names.
- [ ] Secured deserialization and stripped unnecessary sensitive fields.
- [ ] Partitioned cache keys by tenant/context and enforced authorization before returning values.
- [ ] Covered TTL, eviction, invalidation, cache misses, decode errors, cold starts, and stampedes.
- [ ] Measured size, encode/decode CPU, RAM, p95/p99, hit rate, and origin load.

**Remember:** Cache value structure decides *what is stored*; the serializer decides *how it is represented and exchanged*. A good design keeps payloads compact enough for fast access, explicit enough for safe evolution, and controlled enough that stale or corrupted data never breaks business logic.
