# Choosing a Redis Data Type for a Cache Item

## 1. Choose the structure by access operations, not just data shape

In the **Redis for Caching** chapter of the **DATA_CACHING** module, a seemingly small decision has a major impact on performance and correctness: **should a cache item be stored as a Redis String, Hash, Set, Sorted Set, or another data type?**

Suppose an e-commerce site needs to store:

- A product detail snapshot `P123`, with a version and validity period.
- Several product attributes read and updated independently.
- The set of product IDs belonging to a category.
- A top-20 list of best-selling products by score.
- The 100 most recent events in a feed.
- A change notification stream for multiple services to synchronize caches.

All of these are **cacheable data**, yet there is no reason to force everything into one Redis key type. The question is not simply "Java object means Redis Hash"; more importantly:

1. Does the application usually **read the whole value** or **a few fields**?
2. Is there a need for **membership checks**, **ranking**, **pagination/slicing**, or **maintaining order**?
3. Is it necessary to **replace an entire snapshot atomically** or **update multiple fields independently**?
4. Do TTL, eviction, and invalidation apply to **the whole key**, individual members, or logical items?
5. Under concurrent updates, which operations must be **atomic** and which revision counts as fresh?
6. Do capacity, cardinality, and response size fit within the application's heap/network budget?

The **DATA_CACHING goal** is to design a cache that reduces latency and data source load while controlling **correctness, freshness, and capacity**. Choosing the right data type reduces round trips, transfers only the needed portion, and avoids unnecessary read–modify–write cycles; choosing poorly can create hot keys, serve stale data, or cause continuous cache eviction.

After this lesson, you will:

- Identify the main Redis types and the operations suited to each.
- Design logical keys, physical keys, TTLs, and clearly scoped invalidation strategies.
- Distinguish a **String containing JSON** from a **Hash containing fields**, and understand when RedisJSON is needed (a separate capability/module, not core Redis String).
- Choose **Set** for membership, **Sorted Set** for score-based ordering, **List** for simple ordered sequences, and **Stream** for event logs with consumers/cursors.
- Avoid pitfalls around atomicity, revisions, memory, and cache stampedes when Redis serves as L2 in a Spring Boot/Caffeine system.
- Practice Redis commands, Spring Data Redis, benchmarking, and fault testing.

## 2. A logical cache item can use one or multiple Redis keys

Before choosing a type, distinguish:

- **Logical cache item:** data the application treats as a single copy with its own lifecycle and correctness, e.g., "product details of P123 for tenant 42".
- **Physical Redis key:** a specific key name with one Redis data type, value, and expiration policy.
- **Field/member/element:** an entry inside a Hash, Set, Sorted Set, List, or Stream.
- **Cache region/namespace:** a group of keys sharing a schema, TTL, ownership, and invalidation policy.

Example of a logical item for product `P123`:

~~~text
Logical item: ProductDetails(tenant=42, product=P123, locale=vi)

Option A, one String key:
  catalog:v4:t:42:loc:vi:p:P123        -> JSON / binary snapshot

Option B, one Hash key:
  catalog:v4:t:42:loc:vi:p:P123        -> fields revision, name, price...

Option C, multiple String keys:
  catalog:v4:t:42:p:P123:price        -> price snapshot
  catalog:v4:t:42:p:P123:description  -> description snapshot
~~~

The three designs are not equivalent. Option A makes updating the entire snapshot easy. Option B reduces transfer size when reading a few fields, but partial updates can create a **mixed-version snapshot** without a synchronization protocol. Option C allows per-part TTL and invalidation, at the cost of more keys, more round trips, and difficulty guaranteeing a consistent view when assembling multiple results.

**A Redis key holds only one data type at a time.** A command like `HGET` on a key holding a String can return a `WRONGTYPE` error. `SET` on an existing Hash key **replaces the entire type/value** rather than "converting JSON to a Hash" semantically. Therefore, key schemas and migrations must be managed in a controlled way.

### 2.1. Scoped and versioned keys

Examples:

~~~text
catalog:v4:tenant:42:locale:vi:currency:VND:product:P123
category-members:v2:tenant:42:category:C17
top-selling:v3:tenant:42:region:SG:day:2026-12-05
feed:v1:tenant:42:user:U77
~~~

Prefix/type/version prevent schema collisions; tenant, locale, currency, and region are dimensions added only when they **actually affect the value**. Do not put sensitive tokens, email addresses, or secret payloads into keys that may be logged. Canonicalize keys consistently with business IDs; avoid blindly stripping leading zeros if the ID is a meaningful string.

## 3. Quick selection table by common operations

| Requirement for a cache item | Type to consider | Typical commands | Things to control |
| --- | --- | --- | --- |
| Read/write whole snapshot as an object | **String** | `GET`, `SET ... EX`, `MGET` | Serializer, schema, whole-key TTL, atomic replace |
| Read/update a few attributes of an item | **Hash** | `HGET`, `HMGET`, `HSET`, `HGETALL` | Version consistency across fields, key TTL, HGETALL size |
| Check whether an ID belongs to a set | **Set** | `SISMEMBER`, `SADD`, `SREM`, `SCARD` | Unordered membership, large sets, and invalidation |
| Top-N by score, rank, time range | **Sorted Set** | `ZADD`, `ZRANGE`, `ZREVRANK`, `ZREM` | Score/tie-break, cardinality, pagination |
| Head/tail list, store N most recent items | **List** | `LPUSH`, `RPUSH`, `LRANGE`, `LTRIM` | No efficient random lookup by member |
| Event log with ID/cursor, consumers, and replay | **Stream** | `XADD`, `XREAD`, `XREADGROUP`, `XACK` | Retention, pending entries, consumer group ≠ broadcast |
| Approximate distinct element count | **HyperLogLog** | `PFADD`, `PFCOUNT` | Estimate; does not enumerate exact members |
| Flag set by integer index | **Bitmap** (on String) | `SETBIT`, `GETBIT`, `BITCOUNT` | Very large index can bloat the value |
| Find items near coordinates | **Geospatial** (on Sorted Set) | `GEOADD`, `GEOSEARCH` | Precision, scope, and index semantics |
| Deep JSON path access/modification | **RedisJSON if deployment supports it** | `JSON.GET`, `JSON.SET` | Not a default core feature; verify module |

This table is a **starting point**, not a substitute for benchmarking. A single logical item may even exist in multiple representations serving different queries, provided each copy has clear **source of truth, invalidation, and memory budget**.

### Decision Tree

~~~mermaid
flowchart TD
    A["What type of data needs caching?"] --> B{"Read/write whole snapshot?"}
    B -->|Yes| S["String + serializer + TTL"]
    B -->|No| C{"Independent field access?"}
    C -->|Yes| H["Hash; check revision/atomic update"]
    C -->|No| D{"Membership check?"}
    D -->|Yes| T["Set"]
    D -->|No| E{"Need score and ranking?"}
    E -->|Yes| Z["Sorted Set"]
    E -->|No| F{"Mainly push head/tail, fetch N items?"}
    F -->|Yes| L["List"]
    F -->|No| G{"Need event log/cursor/replay?"}
    G -->|Yes| X["Stream"]
    G -->|No| O["Re-examine query shape or auxiliary structures"]
~~~

If both product details and ranked search are needed, **do not force both needs into one key**: you can use String for individual product snapshots and Sorted Set for ranked IDs, then batch-fetch details. You must accept or handle the fact that the two representations may update at different times.

## 4. Redis String: monolithic snapshot, atomic replacement

**String** is usually the simplest choice for a cache entry read/written as a whole: JSON, MessagePack, Protobuf, a byte array, or a scalar value.

### 4.1. One product in one key

~~~redis
SET catalog:v4:tenant:42:product:P123 "{\"revision\":21,\"priceMinor\":450000,\"currency\":\"VND\"}" EX 90
GET catalog:v4:tenant:42:product:P123
TTL catalog:v4:tenant:42:product:P123
PTTL catalog:v4:tenant:42:product:P123
~~~

`SET ... EX 90` sets the value and a 90-second TTL **in a single command**. `TTL` returns remaining time in seconds; `PTTL` in milliseconds. `GET` returns the full payload for the client to deserialize according to schema.

**Note:** the JSON payload example is an illustrative string; in Java applications, use a reliable serializer and pass values as parameters rather than concatenating/escaping JSON into command text. If using a binary serializer, `GET` still returns a Redis byte string; Redis does not inspect fields inside.

### 4.2. Why is String often suitable for snapshots?

- A single `GET` returns an exact serialized version, avoiding assembling data from separately updated fields.
- `SET` replaces the whole value **atomically at the single Redis command level**.
- `EX`/`PX` ensures expiry accompanies the write, leaving no "SET succeeded before EXPIRE" window.
- Easy to version payloads and embed `sourceRevision` and `freshUntil` inside the snapshot.
- Easy to integrate with Spring `RedisCacheManager` when caching one value per logical key via a serializer.

### 4.3. Trade-offs of String

- Changing only `price` usually requires serializing and writing the **entire snapshot**.
- `GET` returns the full value even when a request only needs one small field.
- Client-side read–modify–write can cause **lost updates**.
- Overly large values become **big keys**: increasing network latency, memory, GC/deserialization cost, and easily creating hot keys.
- A `SET` of an old snapshot can overwrite a newer one even though each individual command is atomic.

Do not take "GET is fast" as proof that String is always better than Hash; measure bytes transferred, round trips, patch frequency, and value size.

### 4.4. Important variants

~~~redis
SET cache:product:P123 "..." EX 60 NX
SET cache:product:P123 "..." EX 60 XX
MGET cache:product:P123 cache:product:P124
UNLINK cache:product:P123
~~~

- `NX` writes only if the key does not exist; `XX` writes only if the key already exists. Both check **existence**, **not revision**.
- `MGET` reads multiple String keys in one command and reduces round trips. The command is processed atomically on a single Redis server, but the keys may have been **updated by writers at different source revisions**, so it does not guarantee a single database transaction snapshot; with Redis Cluster it must also satisfy multi-key hash slot rules.
- `UNLINK` allows asynchronous server-side memory reclamation, useful for certain large keys; it is still key-based invalidation and does not automatically clear Caffeine L1.

**Do not call `SET key value` without expiry followed by `EXPIRE` in a later step if the key must have a TTL.** A process crash between the two commands can leave an unexpired key, and a plain `SET` also alters any prior TTL per command semantics. Use `SET ... EX/PX` or an appropriate atomic protocol.

## 5. Redis Hash: independent fields, but not a database row with automatic transactions

**Hash** maps field → value within a single Redis key. It fits when clients often read a subset of fields, update individual fields, or need to split a logical value.

~~~redis
HSET catalog:v4:tenant:42:product:P123 \
    revision 21 name "1TB SSD Drive" priceMinor 450000 currency VND
HGET catalog:v4:tenant:42:product:P123 priceMinor
HMGET catalog:v4:tenant:42:product:P123 priceMinor currency
HGETALL catalog:v4:tenant:42:product:P123
HDEL catalog:v4:tenant:42:product:P123 priceMinor
HLEN catalog:v4:tenant:42:product:P123
~~~

The `\\` line continuations in the example make the command readable; in interactive `redis-cli`, `HSET` can be entered on one line. Redis stores fields/values as bytes/strings and **does not automatically interpret** money amounts, decimals, or domain revisions unless parsed by the client.

### 5.1. When is Hash a good fit?

- An item has many fields, and **subset field reads** outnumber full-object reads.
- Independent fields have different update frequencies and consumers **accept the defined consistency semantics**.
- You want to avoid parsing/serializing the entire object just to read one attribute.
- Values are small enough that per-field storage yields memory/round-trip benefits in the actual deployment.

### 5.2. Hash does not automatically set per-field TTL

In many common Redis configurations, `EXPIRE key 90` applies to the **entire Hash key**:

~~~redis
HSET catalog:v4:tenant:42:product:P123 revision 21 priceMinor 450000
EXPIRE catalog:v4:tenant:42:product:P123 90
TTL catalog:v4:tenant:42:product:P123
~~~

`HSET` on an **existing Hash key** normally does not reset its existing TTL. However, if the key had expired/disappeared, `HSET` creates a new key **without expiration** until you set a TTL again. Therefore, ensure creating/refreshing the full item always attaches a TTL per policy, especially with multiple concurrent writers/workers.

**Hash-field expiration** exists in some newer Redis versions and supporting clients; do not assume every Redis/Spring Data Redis environment supports it. If **per-field TTL** is required, verify server version, commands, replication/persistence, and client compatibility, or use separate keys with explicit TTLs. Do not interpret `EXPIRE hashKey` as per-field TTL.

### 5.3. Mixed-version pitfall

~~~text
DB revision 21: price=450000, currency=VND, label="SSD 1TB"
Thread A HSET price=450000 from revision 21
Thread B HSET label="SSD 512GB" from revision 20
Client HGETALL receives price v21 + label v20
~~~

Each `HSET` is an atomic command, but **two commands updating different fields are not an atomic business snapshot**. For product snapshots requiring uniform revision, consider:

1. Using **String** with the entire versioned value and replacing it at once.
2. Using **Hash** while updating related fields **in a single command or script** with a revision guard.
3. Splitting fields into independent **logical items** if business rules permit differing versions.

### 5.4. HGETALL can become an anti-pattern

`HGETALL` returns **every field and value**, with cost growing with field count. On a Hash holding hundreds of thousands of fields, it can consume substantial memory/network and block Redis longer than a small `HMGET`. Fetch only needed fields with `HGET`/`HMGET`; when iterating large sets, `HSCAN` supports incremental scanning but **is not a consistent snapshot** across concurrent changes.

### 5.5. Comparing String and Hash for the same object

| Scenario | String with JSON/binary | Hash |
| --- | --- | --- |
| Read an entire snapshot | Usually simple | `HGETALL` or `HMGET` with many fields |
| Read only 2/30 fields | Still downloads/parses full value | `HMGET` can reduce data |
| Patch one field | Read–modify–re-serialize, or script | Direct `HSET` |
| Require all fields at same revision | Single whole-snapshot `SET` is easy to reason about | Requires field/version update protocol |
| Whole-item TTL | `SET ... EX` | `EXPIRE` on key; watch atomicity and initial creation |
| Per-field TTL | Not automatic inside String payload | Depends on Redis version; usually design separately |
| Schema evolution | Serializer/versioned DTO | Field names/defaults/missing fields and schema version |
| Measure memory | `MEMORY USAGE` with real payload | `MEMORY USAGE`; depends on encoding and field count |

**Do not pick Hash just because a domain model has many properties.** If 95% of reads need the whole object and updates always follow full-item revisions, String generally has fewer failure modes. If most requests read just two fields and fields are independent, Hash can be more efficient.

## 6. Redis Set: unordered membership

**Set** stores unique members with no guaranteed ordering. It suits product ID sets, tag lists, group memberships, simple filter caches, or sets of processed objects.

~~~redis
SADD category:v2:tenant:42:C17 P123 P124 P125
SISMEMBER category:v2:tenant:42:C17 P123
SMISMEMBER category:v2:tenant:42:C17 P123 P999
SCARD category:v2:tenant:42:C17
SREM category:v2:tenant:42:C17 P125
EXPIRE category:v2:tenant:42:C17 120
~~~

`SADD` automatically deduplicates members. `SISMEMBER` checks one ID; `SMISMEMBER` checks multiple IDs. `SMEMBERS` returns all members but should not be used blindly on huge sets. `SSCAN` helps scan incrementally, still requiring handling for concurrent changes.

### 6.1. Membership example and cache item

A logical item is "the set of product IDs in category C17". Rather than serializing a JSON list and loading the entire list every time just to ask "is P123 in C17?", Set allows direct membership queries.

However, cached membership **does not replace security authorization**: if membership governs permissions, a stale set can grant wrong access; consistency, invalidation, and source verification requirements must be stricter.

### 6.2. Two important risks

1. **Ordering:** Set is unsuitable for displaying top 10 by rank or pages 1–20 in stable order. For score-based order, use Sorted Set.
2. **Whole-set TTL:** `EXPIRE setKey` applies to the whole key and does not expire individual members automatically. If a member needs its own deadline, split keys, store deadlines and check in the application, or use another structure.

### 6.3. A huge Set becoming a hot key

A Set of 10 million user IDs across all tenants can cause memory/network pressure and concentrate traffic. Consider sharding by tenant/region, versioning by snapshot, bounding response size, evaluating cardinality/eviction, and avoiding `SMEMBERS` when only membership is needed.

## 7. Redis Sorted Set: ranking, top-N, and score ranges

**Sorted Set (ZSet)** stores unique members with scores, supporting ranking and score-ordered queries. Suitable for product leaderboards, top-N recommendations, activity timestamps, and ranked items.

~~~redis
ZADD top-selling:v3:tenant:42:day:2026-12-05 87 P123 65 P124 102 P125
ZRANGE top-selling:v3:tenant:42:day:2026-12-05 0 9 REV WITHSCORES
ZREVRANK top-selling:v3:tenant:42:day:2026-12-05 P123
ZSCORE top-selling:v3:tenant:42:day:2026-12-05 P123
ZREM top-selling:v3:tenant:42:day:2026-12-05 P124
EXPIRE top-selling:v3:tenant:42:day:2026-12-05 3600
~~~

`ZRANGE ... REV WITHSCORES` reads N elements in descending score order on Redis versions supporting that syntax. When scores are equal, ordering among members depends on ZSet's member comparison rules; **do not assume insertion order is the tie-breaker**.

### 7.1. Choosing Set or ZSet?

| Question | Set | Sorted Set |
| --- | --- | --- |
| Only need member presence/absence? | Simpler | Works, but has score overhead |
| Need top 10 by popularity? | No ordering | Suitable |
| Need a member's rank? | Rank not supported | `ZRANK`/`ZREVRANK` |
| Need time/score range? | No | `ZRANGE ... BYSCORE` |
| Each member's score changes frequently? | No | `ZADD`/`ZINCRBY` |
| Individual per-member TTL? | Not built-in | Not built-in just because score is a timestamp |

### 7.2. Score is a floating-point number, not an arbitrary exact decimal

ZSet scores are represented as floating-point numbers; do not arbitrarily store exact monetary amounts, large nanosecond timestamps, or large integers exceeding exact representable range. For money, usually store **minor units** in the source snapshot and use scores only when compatible with ranking policy; if time-based ordering is required, consider resolution and tie-breakers.

### 7.3. Sorted Set does not automatically delete members when scores grow old

Putting a timestamp into the score **is not per-member TTL**. To cache events within 5 minutes:

~~~redis
ZADD recent-views:v1:tenant:42:product:P123 1700000000 view-001
ZREMRANGEBYSCORE recent-views:v1:tenant:42:product:P123 -inf 1699999700
EXPIRE recent-views:v1:tenant:42:product:P123 3600
~~~

These are illustrative timestamp/threshold numbers; the application must compute the proper cutoff from current time and check budgets. `ZREMRANGEBYSCORE` deletes only when **called**; Redis does not watch scores and delete members automatically. `EXPIRE` still expires **the whole key**, not individual members.

### 7.4. Paging also requires considering stability

Page 1 has top 20, page 2 has ranks 21–40. When scores change between two requests, items can shift, duplicate, or be skipped. If the UI requires stable snapshot paging, use ranking versions, score/cursor pagination, and a tie-break strategy, rather than treating two `ZRANGE` calls as a transactional snapshot.

## 8. Redis List: ordered sequence, optimized for head/tail operations

**List** stores ordered elements, allowing push/pop at the head or tail and range reads by position. Example caching the 100 most recent notifications:

~~~redis
LPUSH recent-notices:v1:tenant:42:user:U77 notice-301
LPUSH recent-notices:v1:tenant:42:user:U77 notice-302
LTRIM recent-notices:v1:tenant:42:user:U77 0 99
LRANGE recent-notices:v1:tenant:42:user:U77 0 19
LLEN recent-notices:v1:tenant:42:user:U77
EXPIRE recent-notices:v1:tenant:42:user:U77 600
~~~

With `LPUSH`, new elements sit at the **head**, so `LTRIM ... 0 99` keeps the 100 newest elements. However, `LPUSH` and `LTRIM` as two separate commands leave a gap: a process crash after `LPUSH` or concurrent writers can let the List temporarily exceed 100 items. If invariants must be strict, use a transaction/script matching evaluated atomicity needs.

### 8.1. How List differs from Set/Sorted Set

- List **can contain duplicate values**; Set deduplicates.
- List preserves push order, **does not automatically rank by score**; ZSet fits ranking.
- `LRANGE` at far offsets on a very large List can be costly to traverse; do not treat List as an efficient random pagination index for millions of entries.
- If you need a **queue path with consumer groups, ACK, and replay**, Stream or a dedicated message broker is usually more suitable than a List used as a cache.

### 8.2. A cache item is not synonymous with a job queue

A List storing "100 most recent notifications" can be a **cache rebuildable** from the DB. A List holding **unprocessed jobs** carries delivery/durability responsibilities; you must not casually apply TTL/eviction like an ordinary cache and accept losing jobs.

## 9. Stream, HyperLogLog, Bitmap, and GEO: choose only when semantics fit

### 9.1. Redis Stream: event log, not a default object cache

~~~redis
XADD cache-events:v1 MAXLEN ~ 10000 * type ProductChanged productId P123 revision 21
XREAD COUNT 10 STREAMS cache-events:v1 0
~~~

Stream stores entries with IDs and fields, supporting cursor reads, retention, and consumer groups:

~~~redis
XGROUP CREATE cache-events:v1 cache-workers 0 MKSTREAM
XREADGROUP GROUP cache-workers worker-A COUNT 10 STREAMS cache-events:v1 >
XACK cache-events:v1 cache-workers 1700000000000-0
~~~

The ID in `XACK` is illustrative; production must ACK the **exact ID returned by `XREADGROUP`**. If multiple workers share **one consumer group**, entries are distributed among workers in the group, **not broadcast per event to every worker**. That is a critical mistake if expecting every Spring Boot pod to clear Caffeine L1.

Stream works well for a **replayable invalidation/event log path** when topology and retention are designed properly, but should not be chosen to represent product snapshots merely because it has TTL/consumers. Stream also requires managing pending entries, dead consumers, reclaiming, and memory.

### 9.2. HyperLogLog: approximate counting, not enumerating users

~~~redis
PFADD unique-viewers:v1:tenant:42:day:2026-12-05 U1 U2 U2 U3
PFCOUNT unique-viewers:v1:tenant:42:day:2026-12-05
EXPIRE unique-viewers:v1:tenant:42:day:2026-12-05 172800
~~~

HyperLogLog fits when estimating distinct user counts with small memory and **tolerating estimation error**, without needing to inspect all user IDs. Do not use it for business queries requiring exact membership, permission revocation, or financial counting.

### 9.3. Bitmap: flags for integer IDs

~~~redis
SETBIT seen-flags:v1:tenant:42 12 1
GETBIT seen-flags:v1:tenant:42 12
BITCOUNT seen-flags:v1:tenant:42
EXPIRE seen-flags:v1:tenant:42 86400
~~~

Bitmap leverages String as a bitset and can be compact when IDs map to dense indices. However, the index is an offset; setting a huge offset can force the String to allocate a large sparse span. Check index bounds, user→offset mapping, and deletion/freshness policies.

### 9.4. GEO: location queries are a different problem

Redis geospatial uses commands like `GEOADD` and `GEOSEARCH` on an underlying structure related to Sorted Set. Choose it when searching for places near coordinates and its accuracy/error model satisfies business requirements; do not use GEO to cache an ordinary object.

### 9.5. Bloom filters and JSON paths may require separate modules

Bloom filter/RedisBloom and RedisJSON are capabilities that may appear in specific **modules, distributions, or managed services**; do not assume every Redis core endpoint supports `BF.ADD`, `BF.EXISTS`, or `JSON.GET`. Verify supported commands, client serializers, persistence/replication compatibility, and cost before choosing.

## 10. JSON String, Redis Hash, and RedisJSON: three easily conflated options

A JSON object is a **data representation**, not a guarantee that Redis uses the same storage type. Three options have different semantics:

~~~text
Redis String:
  key = product:P123
  value = '{"revision":21,"priceMinor":450000,"tags":["ssd","sale"]}'

Redis Hash:
  key = product:P123
  fields:
    revision -> "21"
    priceMinor -> "450000"
    tags -> serialized string or auxiliary keys

RedisJSON (if module supported):
  key = product:P123
  structured JSON document, supports querying/modifying JSON paths
~~~

### 10.1. String containing JSON

`GET product:P123` returns the whole JSON string. The client parses it into a DTO; `SET ... EX` replaces the whole snapshot. You can store nested arrays/objects depending on the serializer. To update one field, the application typically reads–modifies–writes the entire object, or implements a custom script/strategy to avoid lost updates.

### 10.2. Hash containing flat fields

`HGET product:P123 priceMinor` returns just the needed field. For nested structures like tags, Hash does not natively provide JSON paths; you must serialize that field, split out an auxiliary Set/List, or use another data model.

Do not mirror a JSON schema into a Hash expecting **every nested modification** to be cheap: serializing multiple fields, syncing revisions, and managing schemas can be more complex than String.

### 10.3. RedisJSON if deployed

The following commands apply only when the endpoint supports RedisJSON:

~~~redis
JSON.SET product-json:P123 $ "{\"revision\":21,\"priceMinor\":450000,\"tags\":[\"ssd\",\"sale\"]}"
JSON.GET product-json:P123 $.priceMinor
EXPIRE product-json:P123 90
~~~

`JSON.GET` by path can read part of the document, and other JSON commands can modify paths directly. However:

- It is **not a native String or Hash** and not all Redis installations include it.
- JSON path updates also require a **revision guard** when multiple writers modify concurrently.
- Key expiration in the example still applies to the **entire Redis key**; do not infer JSON fields automatically have separate TTLs.
- Serialization, numeric types, query complexity, memory overhead, and module version strongly affect results.
- Do not assume Spring `RedisCacheManager` uses RedisJSON just because the application has an `ObjectMapper`.

**Selection takeaway:** if reading/writing whole snapshots and high compatibility are needed, String is usually the simplest path. If flat-field operations dominate, Hash can be good. If heavy nested JSON updates/queries occur and infrastructure supports the module, **benchmark RedisJSON** rather than choosing by intuition.

## 11. One large key or many small keys? Choose by the logical item's lifecycle

For 10,000 products, you can have:

**Option A — one String key per product:**

~~~text
catalog:v4:tenant:42:product:P1  -> serialized ProductSnapshot P1
catalog:v4:tenant:42:product:P2  -> serialized ProductSnapshot P2
...
~~~

**Option B — one large Hash containing all products:**

~~~text
catalog:v4:tenant:42:all-products
    P1 -> serialized ProductSnapshot P1
    P2 -> serialized ProductSnapshot P2
    ...
~~~

**Option C — one Hash per product, with fields as attributes:**

~~~text
catalog:v4:tenant:42:product:P1
    revision -> 21
    priceMinor -> 450000
    currency -> VND
~~~

The options differ beyond key count:

| Aspect | One key/item | One Hash containing many items | One Hash/item |
| --- | --- | --- | --- |
| Per-logical-item TTL | Easy via `SET EX`/`EXPIRE` | Hard if members need separate TTL; depends on field-TTL version | Item-level TTL clear; individual fields differ |
| Invalidate one item | `DEL itemKey` | `HDEL field`, but key TTL remains shared | `DEL hashKey` or replace fields |
| Memory eviction | One item evicted | Can evict the **entire set** if key is evicted | One item evicted |
| Hot key | Distributed by item | Easily creates one **huge hot key** | Distributed by item |
| Redis key overhead | Many keys | Few keys; field overhead | One key per item plus field overhead |
| Load whole set | Batchable via `MGET` | One `HGETALL` can be very heavy | Multiple reads/multi-key |
| Redis Cluster sharding | Can partition by slot | All fields reside in one slot | Partitioned by item |

### 11.1. "Fewer Redis keys" does not automatically mean less memory

A small Hash can be internally encoded compactly by Redis depending on size and config, but a giant Hash incurs other costs: many fields, a single hot key, lack of independent TTLs, and huge `HGETALL` calls. Conversely, one key per logical item increases key metadata, but provides clear expiration boundaries, eviction isolation, and load distribution.

Measure **retained memory per logical item** and request bytes on real workloads; do not choose solely for a lower `DBSIZE`.

### 11.2. One overly large Redis key affects the whole cluster

A big key can cause:

- `GET`, `HGETALL`, `SMEMBERS`, or `LRANGE 0 -1` to transfer large amounts of data.
- Network/serializers in Spring Boot to consume CPU and heap.
- Deleting/modifying a large key to create latency spikes.
- A cluster slot holding a hot key being unable to split **that single key** across shards.
- When memory eviction triggers, losing the entire logical collection instead of a small portion.

Measure using `MEMORY USAGE key`, sampling value sizes, and producer/consumer latency. Use `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` for incremental iteration rather than running `KEYS *` or fetching whole collections on the request path. Scan commands do not provide transactional snapshots and may return duplicate members if data mutates.

### 11.3. When a logical item should split into multiple keys

Split if components **genuinely have different lifecycles**:

~~~text
product-description:v2:tenant:42:product:P123  -> String, TTL 1h
product-display-price:v4:tenant:42:product:P123 -> String, TTL 10s
product-availability:v3:tenant:42:product:P123  -> String, TTL 2s
~~~

These TTLs are examples; freshness budgets must be defined. If a response requires **three attributes at the exact same revision**, reading three separate keys can assemble information from different versions. In that case, you need application-level atomic snapshot/version validation or a return to a monolithic representation.

## 12. TTL and eviction: Redis manages keys, not component ages automatically

Redis provides basic expiration commands:

~~~redis
EXPIRE catalog:v4:tenant:42:product:P123 90
PEXPIRE catalog:v4:tenant:42:product:P123 90000
TTL catalog:v4:tenant:42:product:P123
PTTL catalog:v4:tenant:42:product:P123
PERSIST catalog:v4:tenant:42:product:P123
~~~

`PERSIST` **removes a key's expiration**, so it must never be called blindly in a cache that must always have a TTL. With `TTL`, `-2` indicates the key does not exist, while `-1` indicates the key exists without a TTL. Do not treat every negative number as "the key just expired" and infer business state.

### 12.1. Where is TTL measured from?

**Redis key TTL** measures how long the key stays alive in Redis. **Business freshness** may be measured from the source read or DB commit. A String/Hash with a 90-second TTL reloaded from an **80-second-old snapshot** can still violate a hard freshness budget if the application simply grants 90 fresh seconds.

A versioned value can carry:

~~~json
{
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "data": {
    "productId": "P123",
    "priceMinor": 450000
  }
}
~~~

When publishing to Redis:

~~~text
remaining = freshUntil - trustedNow
redisTtl = min(cacheRegionConfiguredTtl, remaining)
if remaining <= 0:
    do not publish as fresh
~~~

When Caffeine L1 loads from Redis L2, it must also preserve `freshUntil`, **not reset** it to the L1 TTL.

### 12.2. Eviction when Redis runs low on memory

Redis has `maxmemory` and `maxmemory-policy`; common policies include:

| Policy | General meaning | Cache consequence |
| --- | --- | --- |
| `allkeys-lru` | Can evict keys across the whole set by approximate recency | Suitable when most of the dataset is expendable cache |
| `allkeys-lfu` | Estimates access frequency | Can retain hot keys well in certain workloads |
| `volatile-lru` | Considers only keys with TTL for recency eviction | Keys without TTL are not candidates |
| `volatile-ttl` | Prioritizes eligible keys with shorter TTLs | Does not guarantee optimal reuse-value selection |
| `noeviction` | Does not evict keys to accept new writes at limit | Writes may fail due to memory; cache misses/loads affected |

Behavior depends on server version and configuration. Eviction normally applies to **the entire Redis key**, not picking a random field inside a Hash or a Set member just because it is "less read".

If the same Redis instance holds both expendable cache and non-expendable sessions/leases/counters, `allkeys-*` can evict those critical keys too. **Do not share a single eviction domain** for data with different loss consequences without clear isolation and evaluation.

### 12.3. TTL, eviction, and invalidation are not the same event

- **Expiration:** upon deadline, Redis considers the key no longer valid.
- **Eviction:** Redis removes a key due to capacity policy.
- **Business invalidation:** writer/consumer decides a copy is no longer accurate after a change.

Redis keyspace notifications can reflect certain commands/expirations when configured, but they are not reliable revisioned domain events and offline subscribers do not automatically replay them. Do not rely on a "key expired" event to infer that source data changed.

### 12.4. TTL jitter to avoid simultaneous expiration

If 10,000 keys are created during a deployment with an exact 120-second TTL, many keys may expire together. With a **120-second hard freshness cap**, you can use:

~~~text
jitter = random integer in [0, 20] seconds
effectiveTTL = 120 seconds - jitter    # 100..120 seconds
~~~

Do not add jitter **above 120 seconds** if 120 is a hard limit. TTL jitter spreads out miss times; retry jitter spreads out retries on source errors. Neither replaces **single-flight/bulkheads/retry budgets**.

## 13. Atomicity: one Redis command is atomic, a workflow is not automatically atomic

Redis executes a single command like `SET`, `HSET`, `SADD`, or `ZADD` on the server according to its atomic command semantics. However, a multi-step workflow:

~~~text
GET snapshot
deserialize
modify
serialize
SET snapshot
EXPIRE snapshot
~~~

does not automatically become an atomic transaction across clients.

### 13.1. Read–modify–write loses updates

~~~text
Client A: GET product v10 (price=100, label=old)
Client B: GET product v10
Client B: updates label, SET v11
Client A: updates price on v10, SET v10' after B
Result: label written by B can vanish.
~~~

Choose the solution by business case:

- If the operation is a **counter in Redis**: `INCR`, `HINCRBY`, or `ZINCRBY` avoids client read–modify–write lost increments within key scope.
- If the operation is **replacing a snapshot from DB**: use source revisions and appropriate conditional publishing; do not increment a cache revision and treat it as truth.
- If coordinating multiple Redis commands: `MULTI/EXEC`, `WATCH` optimistic transactions, or Lua/Redis Functions within supported semantics.
- If requiring atomicity with a **PostgreSQL commit**: Redis transactions **cannot** replace source transactions; use DB versions/outbox and an appropriate state machine.

### 13.2. Lua example: updating a Hash with revision and TTL

Assume `sourceRevision` is a positive integer within the range Lua doubles can represent accurately; the application has verified the snapshot from the DB. Script:

~~~lua
-- KEYS[1]: product hash key
-- ARGV[1]: source revision (fits tonumber)
-- ARGV[2]: priceMinor
-- ARGV[3]: currency
-- ARGV[4]: ttl seconds
local incoming = tonumber(ARGV[1])
local previousRaw = redis.call("HGET", KEYS[1], "revision")
local previous = previousRaw and tonumber(previousRaw) or nil

if previous and incoming < previous then
    return 0  -- reject regressive revision snapshot
end

redis.call("HSET", KEYS[1],
    "revision", ARGV[1],
    "priceMinor", ARGV[2],
    "currency", ARGV[3])
redis.call("EXPIRE", KEYS[1], tonumber(ARGV[4]))
return 1
~~~

Because the script executes atomically on the respective Redis server, `HSET` and `EXPIRE` are not interleaved by another Redis command. However, limitations must be evaluated:

1. **Empty key has no previous revision:** if a newer revision was already removed via `DEL`/expiry/failover, an old loader can still publish a lower revision because no watermark remains; a reliable minimum revision must be stored elsewhere if the contract forbids stale values.
2. **Other fields are not updated:** if the Hash had an extra `label` field from a prior version, the script does not edit/remove it; there is a risk of mixing snapshots. Full replacements must clean up obsolete fields, combined with the revision guard inside the same atomic unit.
3. **`tonumber` has precision limits:** if revision is a large 64-bit long, do not blindly use numeric comparisons like this; design fixed-width lexical comparisons, ordered tokens, or provably correct comparisons.
4. **Lua script does not commit with the DB:** concurrent source changes can still cause read–invalidate–put races; the script only serializes clients using the same Redis protocol.
5. **Asynchronous Redis failover:** acknowledged cache/revision state can still regress if promotion picks a replica that did not receive the write.
6. **Cluster:** multi-key scripts must obey hash slot rules; they do not automatically guarantee transactions across multiple shards.

### 13.3. Optimistic update with WATCH

Another approach is `WATCH key`, reading data, computing the new value, and conditionally writing via `MULTI/EXEC`; if the key changed between watch and commit, the transaction may not execute and the caller must retry **within bounds**. Understand connection affinity, timeouts, cluster constraints, and retry storms under hot-key contention. Do not put an unbounded WATCH retry loop on every request.

### 13.4. Type safety during migration

~~~redis
TYPE catalog:v4:tenant:42:product:P123
MEMORY USAGE catalog:v4:tenant:42:product:P123
~~~

`TYPE` verifies whether the key is currently String/Hash/...; `MEMORY USAGE` measures the approximate footprint of a key on the Redis server. When migrating from JSON String to Hash:

- Bump schema/namespace version or establish an explicit migration protocol.
- Do not let old services `GET` a Hash and receive `WRONGTYPE`, or new services `HGET` a String.
- Do not mix serializers between `RedisCacheManager` and `RedisTemplate` if physical keys collide.
- During parallel deployment of old/new versions, document key ownership and read retirement order.
- Do not run `KEYS *` followed by `DEL` across the cluster to "clean up", which is both dangerous and causes cold misses.

## 14. Serialization, schema, and "missing data" are also type decisions

### 14.1. Redis structure does not replace domain schema

With a String snapshot, the application can use JSON, a schema-backed binary format, or another serializer. With a Hash, every field name, field type, and default value also forms a schema. Version them:

~~~text
namespace: catalog:v4:...
payload schemaVersion: 4
sourceRevision: 21
freshUntil: absolute timestamp
~~~

**Schema version** describes the format, not the product's **source revision**. A deploy changing the serializer while the product stays at revision 21 gives these two numbers different meanings. If multiple application versions access Redis concurrently, enforce backward/forward compatibility or use a new namespace with a migration strategy.

### 14.2. JSON, binary, and compression

| Option | Strengths | Costs/Risks |
| --- | --- | --- |
| JSON String | Easy to debug, multi-language readable | Payload can be large, parse/serialize costs CPU |
| Schema binary (e.g., Protobuf) | Compact for some workloads, contracted schema | Harder to debug manually, needs versioning/migration |
| Hash fields | Read only a few fields, update fields without serializing whole object | Field values still need encoding, multi-field consistency management |
| JSON document in module | JSON path read/update | Depends on module, version, and memory/CPU |
| Compress String value | Saves network/memory for large compressible payloads | Compression/decompression CPU, increases p99 for small items, decompression risks |

Do not extrapolate a 200-byte payload benchmark to 200 KiB payloads. Measure p50/p95/p99, serialized size, memory, throughput, and GC. With untrusted user data, avoid serializers capable of arbitrary object instantiation or uncontrolled deserialization.

### 14.3. Caching "non-existence" also needs a type representation

Redis `GET key` returns nil/null when **no String key exists**. However, an application may have three different states:

~~~text
MISS: cache has never known P404 or key expired/evicted.
NOT_FOUND: DB confirmed P404 does not exist.
UNAVAILABLE: Redis/DB timeout; cannot determine if P404 exists.
~~~

If negative caching is desired:

~~~json
{"kind":"NOT_FOUND","sourceRevision":47,"freshUntil":"..."}
~~~

Store an **envelope/equivalent** with a short policy-driven TTL, distinct from a Found snapshot. Do not write an empty string assuming all clients interpret it as NotFound. **Do not turn timeouts or Redis unavailability into NOT_FOUND**, and invalidate negative entries when the entity is created.

### 14.4. Relationship between Redis data types and Java types

`StringRedisTemplate` works conveniently with String keys/values and exposes operations by data type. `RedisTemplate<K,V>` lets you choose key/value/hash serializers. However, Java generic types **do not automatically turn Redis keys into matching types**; for example, `RedisTemplate<String,ProductSnapshot>` does not automatically store values as Redis Hash fields.

A Java DTO with ten fields can still be stored as **one serialized Redis String**. Conversely, using Hash requires clearly specifying how each field is serialized/deserialized. Do not base Redis type selection on Java type names.

## 15. Spring Data Redis in practice: String snapshot, Hash, and collection structures

### 15.1. Defining domain key and snapshot

~~~java
import java.time.Instant;
import java.util.Objects;

record ProductKey(String tenantId, String productId) {
    ProductKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(productId);
        if (tenantId.isBlank() || productId.isBlank()) {
            throw new IllegalArgumentException("Invalid product key");
        }
    }
}

record ProductSnapshot(
    String productId,
    long revision,
    long priceMinor,
    String currency,
    Instant freshUntil
) {}
~~~

Domain IDs must be strictly canonicalized and validated against the business schema; this example only checks for blankness. If `productId` can contain uncontrolled delimiters, encode explicitly to avoid key concatenation collisions; if caching by locale/currency, include them in `ProductKey`.

### 15.2. Adapter using Redis String as a snapshot cache

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
final class ProductStringRedisCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final Clock clock;
    private final Duration regionTtl = Duration.ofSeconds(90);

    ProductStringRedisCache(
        StringRedisTemplate redis, ObjectMapper mapper, Clock clock
    ) {
        this.redis = redis;
        this.mapper = mapper;
        this.clock = clock;
    }

    private String redisKey(ProductKey key) {
        return "catalog:v4:tenant:" + key.tenantId()
            + ":product:" + key.productId();
    }

    Optional<ProductSnapshot> get(ProductKey key) {
        String raw = redis.opsForValue().get(redisKey(key));
        if (raw == null) return Optional.empty(); // Actual Redis MISS

        try {
            ProductSnapshot value =
                mapper.readValue(raw, ProductSnapshot.class);
            if (!clock.instant().isBefore(value.freshUntil())) {
                return Optional.empty(); // Do not serve expired snapshot
            }
            return Optional.of(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Invalid Redis cache schema", ex);
        }
    }

    void put(ProductKey key, ProductSnapshot value) {
        Duration remaining =
            Duration.between(clock.instant(), value.freshUntil());
        if (remaining.isZero() || remaining.isNegative()) return;

        Duration ttl = remaining.compareTo(regionTtl) < 0
            ? remaining : regionTtl;
        try {
            redis.opsForValue().set(
                redisKey(key),
                mapper.writeValueAsString(value),
                ttl
            );
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Cannot encode snapshot", ex);
        }
    }
}
~~~

**Intentional limitations of the example:**

- `StringRedisTemplate` must be connected and configured with appropriate TLS/timeouts/auth; `Clock` bean and Jackson date/time modules must be present in the application.
- `null` from `opsForValue().get` on a normal synchronous path is a miss; **Redis timeout/connection exceptions are not swallowed as misses**.
- Expired values or invalid schemas must not be treated as NotFound. Error handling must follow policy, potentially alerting and conditionally evicting.
- `put` ensures TTL accompanies the Redis String write operation; however, it **does not check revision against the existing value**. An old loader can still overwrite a newer snapshot.
- Checking `freshUntil` must account for clock skew, clock trust, and actual deadline semantics when data passes across multiple systems.

The adapter is written to illustrate **data type and TTL**, not a production-grade cache-aside with fencing, retries, bulkheads, or invalidation fanout.

### 15.3. Adapter operating on Redis Hash fields

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

void writeProductFields(
    StringRedisTemplate redis, String key, ProductSnapshot snapshot
) {
    redis.opsForHash().putAll(key, Map.of(
        "revision", Long.toString(snapshot.revision()),
        "priceMinor", Long.toString(snapshot.priceMinor()),
        "currency", snapshot.currency()
    ));
    redis.expire(key, Duration.ofSeconds(90));
}

List<Object> getPriceAndCurrency(
    StringRedisTemplate redis, String key
) {
    return redis.opsForHash()
        .multiGet(key, List.of("priceMinor", "currency"));
}
~~~

The two operations `putAll` and `expire` above **are not atomic with each other**. If the process crashes immediately after `putAll` on a new key, the key can persist **without a TTL**; with concurrent field writers, mixed-version snapshots can occur. This is a Hash option skeleton, not something to copy verbatim into a cache with strict freshness. Lua/Redis Functions or properly designed transactions can combine update + TTL and source revision, as in Section 13.

`multiGet` can return `null` elements for missing fields; callers must distinguish missing fields from valid values, validate schemas, and not assemble incomplete business responses as if they were complete snapshots.

### 15.4. Set and Sorted Set in Spring Data Redis

~~~java
// Category membership
redis.opsForSet().add("category:v2:tenant:42:C17", "P123", "P124");
Boolean member =
    redis.opsForSet().isMember("category:v2:tenant:42:C17", "P123");

// Top selling products
redis.opsForZSet().add("top:v3:tenant:42:daily", "P123", 87.0);
redis.opsForZSet().add("top:v3:tenant:42:daily", "P124", 65.0);
var topTen =
    redis.opsForZSet().reverseRange("top:v3:tenant:42:daily", 0, 9);
~~~

These commands demonstrate the `StringRedisTemplate` API; if keys need TTL, set expiry according to the collection lifecycle. `Boolean member` may need null checks per actual API/context; do not use an uncertain cache answer to make authorization decisions.

### 15.5. Spring Cache `@Cacheable` does not automatically use Hash fields

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot get(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

When configuring `RedisCacheManager`, a cache entry is usually stored as **one serialized value under a Redis key** formed by the cache name/key prefix. Returning a Java object from the method **does not mean each property automatically becomes a Hash field**. To use Hash/Set/ZSet, use explicit Redis operations adapters or a custom abstraction with tested semantics.

Do not assume `RedisCacheManager` and `CaffeineCacheManager` automatically create two tiers. If the application has multiple `CacheManager`s, configuration/qualifiers must select the right one; Spring `@Cacheable(sync=true)` also does not automatically provide a distributed lock across all pods.

## 16. Redis L2, Caffeine L1, and correctness when choosing representations

A multi-pod system often combines:

~~~mermaid
flowchart TD
    A["API request"] --> B{"Caffeine L1 has valid snapshot?"}
    B -->|Yes| R["Return L1"]
    B -->|No| C{"Redis L2 has suitable entry?"}
    C -->|Yes| D["Deserialize/validate revision and freshUntil"]
    D --> E["Populate L1 with remaining TTL"]
    E --> R
    C -->|Miss| F["Source loader with coordination/bulkhead"]
    F --> G["DB/source of truth"]
    G --> H["Conditional Redis publish + TTL"]
    H --> E
    C -->|Unavailable| I["Bounded fallback or error per policy"]
~~~

Choosing **String for ProductSnapshot** usually makes implementing this path easy because one `GET` returns the full snapshot with revision/freshUntil. Choose **Hash** if requests usually fetch only a few fields, but returning a valid `ProductSnapshot` requires reading/validating a consistent set of fields. With **Set/Sorted Set** storing ID lists, you also must fetch details for each ID from another snapshot cache; at that point **the ID list and product details may be at different revisions**.

### 16.1. One view using multiple representations

Example "Top 10 best-selling SSDs" page:

~~~text
Redis ZSet:
  top-selling:v3:tenant:42:day:2026-12-05
    P123 -> score 87
    P124 -> score 65
    ...

Redis String snapshots:
  catalog:v4:tenant:42:product:P123 -> {...revision:21...}
  catalog:v4:tenant:42:product:P124 -> {...revision:33...}
~~~

Flow:

1. `ZRANGE ... REV` fetches the top 10 IDs.
2. `MGET` the String keys to fetch product snapshots if keys reside on a supported topology, or use appropriate pipelining via the Redis Cluster client.
3. For cache misses, load from the source with **bounded concurrency**, without firing one DB query per identical request.
4. Check TTL/revision per product, filter out invalid IDs, and handle products whose count changes between rank and detail reads.
5. Do not assume rank scores and product details were computed from **the same transaction snapshot** unless the application enforces such a version/constraint.

**Do not stuff the entire top-10 product JSON into a Sorted Set member** just to "read once" if product details update independently of ranking: invalidation becomes complicated, data duplication grows, and field staleness becomes hard to detect.

### 16.2. Redis miss differs from Redis unavailable

`GET` returning nil or `HGET` missing a field only reflects that the key/field is absent on the queried Redis instance. Conversely, connection timeouts, `READONLY` due to role changes, `MOVED/ASK` in Redis Cluster, or serializer exceptions are **failures/routing events**, and must never all be interpreted as "product does not exist".

If Redis fails and every pod falls back to the DB independently, a Redis outage can turn into a DB outage. You need:

- Bounded source loaders and queue sizes.
- Local per-key single-flight in Caffeine.
- Cluster-level coordination on L2 misses when the benefit justifies it.
- Request/source deadlines, retry budgets, backoff+jitter.
- Circuit breakers or stale fallback within **business-permitted windows**.

### 16.3. Read–invalidate–put is independent of data type

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant D as Database
    participant W as Writer
    participant C as Redis cache
    A->>D: Read P123
    D-->>A: Snapshot revision 20
    Note over A: Pauses before writing cache
    W->>D: COMMIT revision 21
    W->>C: DEL or HDEL/refresh P123
    A->>C: Late SET/HSET revision 20
    Note over C: Old version can reappear
~~~

With String, `SET` can replace the newer version. With Hash, `HSET` can mix fields or write a regressive revision. With Set/ZSet, a removed member can be re-added by a loader using an old membership snapshot. **Atomic commands do not automatically stop stale loaders**, because the application still lacks commit/revision awareness at the exact publish moment.

If stale publishing must be forbidden, you need reliable version/fencing metadata and an atomic check at the protected resource; after `DEL` or failover, the cache key no longer holds a watermark, so source/version state must exist elsewhere if strong guarantees are required. Asynchronous Redis replication can also lose acknowledged keys or values on failover, so **do not treat a Redis cache as a source of truth**.

### 16.4. L2 invalidation does not automatically clear L1

After DB commit:

~~~text
DB transaction: UPDATE source + INSERT outbox, COMMIT
Relay/CDC:      publish ProductChanged(revision=21)
Redis consumer: DEL L2 snapshot key / update derived Set/ZSet
Each API pod:   invalidate local Caffeine L1 or revalidate revision
~~~

If using Redis Pub/Sub for fast fanout, offline pods can miss events; if using Redis Streams where **one consumer group shares work**, a message generally goes to one member rather than **broadcasting to all pods**. Choose topology, replay, and freshness fallbacks according to consistency level. Deleting a String snapshot also does not remove the corresponding ID from a ZSet/category Set, so the dependency map of cached representations must be explicit.

## 17. Evaluating choices by measurement, not data type names

### 17.1. Common relative costs

| Command | Qualitative algorithmic cost | When it becomes a problem |
| --- | --- | --- |
| `GET` String | Proportional to value bytes returned | Overly large String, heavy parse/deserialization |
| `HGET`, `HSET` | Usually efficient for one field, depends on encoding/hashing | Huge Hash, contention, or large field size |
| `HGETALL` | Proportional to field count and returned bytes | Fetching all fields when only 2 are needed |
| `SISMEMBER` | Fast on average for member lookup | Very hot key, large memory, and high network QPS |
| `SMEMBERS` | Proportional to member count/returned bytes | Huge set, hard-to-bound response |
| `ZADD`, `ZREM` | Typically logarithmic in element count | Huge ranking set, high write QPS |
| `ZRANGE` | Depends on offset/range and members returned | Far offset, fetching too many elements |
| `LPUSH`/`RPUSH` | Suited to head/tail operations | Very long List, many concurrent producers |
| `LRANGE` | Depends on traversal to offset and elements returned | Deep paging offsets or `0 -1` on large Lists |
| `XADD`/`XREADGROUP` | Depends on entry count and consumer metadata | Retention/pending backlog, missing cleanup |

This is a **qualitative** cost model, not an SLA or absolute big-O guarantee across every encoding/version. Redis usually executes commands quickly on a single server, but **network round trips, serialization, key size, value size, contention, and cluster topology** can outweigh data structure differences.

### 17.2. Benchmarks must use real workloads

For the same logical product item, build three options:

~~~text
A: JSON String, GET full snapshot.
B: Hash per product, HMGET 2 fields.
C: RedisJSON, JSON.GET a path (if endpoint supports it).
~~~

Run at least four workloads:

1. **95% full-object reads**, 5% writes.
2. **95% reading two fields**, 5% field updates.
3. **50% reads, 50% updates**, multiple concurrent writers on the same key.
4. **Long-tail key distribution**, many items read only once, then increasing hot-key skew.

Record:

| Metric | Why it is needed |
| --- | --- |
| Redis p50/p95/p99 and command rate | Server round trip/CPU and tail latency |
| Client end-to-end latency | Includes network, JSON parsing, Java allocations/GC |
| Payload bytes sent/received | Does full-snapshot String cost more bandwidth than HMGET? |
| Sampled `MEMORY USAGE` + `INFO memory` | How key count, fields, and encoding grow footprint |
| Cache hit/miss and eviction | Does the representation help the working set fit memory? |
| Source DB QPS and load attempts | Does it reduce source load or merely shift cost to Redis? |
| Error rate, timeouts, reconnects | When Redis is busy/failing over, does the service fall back safely? |
| Revision mismatch / served stale age | Does the representation compromise consistency/freshness? |

Do not make full cache keys/product IDs metric labels due to cardinality and privacy; use namespace, command family, dependency, shard/zone, and status. Investigate specific keys via sampled and protected traces/logs.

### 17.3. Actual memory usage often differs from multiplying payload size

Suppose 100,000 products, each a 1 KiB JSON string. `100,000 × 1 KiB` is **raw payload**, excluding:

- Redis key/value metadata, allocator fragmentation, and expiration metadata.
- String/Hash/ZSet internal representations depending on server/encoding.
- Copies of the same product in other rankings/indexes/lists.
- Replicas, AOF/RDB if enabled, and memory for rehash/replication buffers.
- Caffeine L1 across multiple pods, each with its own heap and object graph.

Measure `MEMORY USAGE` using samples with a realistic distribution, and inspect `used_memory`/`maxmemory` and Java GC. A small Hash may have a compact encoding, but once field counts/values cross thresholds its encoding changes and footprint shifts; do not claim Hash is "always smaller than String".

### 17.4. Why is hit ratio not the sole metric?

A structure can achieve a 99% hit ratio while returning stale category IDs or rankings after an update; a String snapshot with an overly long TTL can return old prices. The goal is **low latency + reduced source load + data with valid scope/version/freshness + bounded memory**, not maximizing hit rate at any cost.

## 18. Lab: Designing Redis Cache for a Catalog on Eight Spring Boot Pods

### 18.1. Context

You are building a DATA_CACHING system with:

- 8 Spring Boot pods, each with Caffeine L1; shared Redis L2; PostgreSQL as the source of truth.
- 500,000 products across multiple tenants and locales; 1,000 hot products receive 70% of requests.
- One product page needs the **full snapshot**; another API needs only `priceMinor` and `currency`.
- A category page needs to check whether `productId` belongs to a category.
- A "best sellers" page needs **top 20 by score** with rankings, updated every few minutes.
- A feed needs to store the **100 most recent notifications**; another stream uses events for invalidation.
- Product description allows staleness within an approved budget; checkout prices must be verified from a DB transaction.
- Redis occasionally evicts some hot keys or switches primary; requests arrive continuously during recovery.

### Task 1 — choose types by operation, not by object name

Complete the design below and explain:

| Logical item | Proposed Redis type | Main read/write commands | TTL/invalidation |
| --- | --- | --- | --- |
| Full product snapshot | String, or Hash with justification | `GET/SET EX` or `HMGET/HSET` | Revision/freshUntil, per-product event |
| Two price/currency fields | Hash if field reads dominate; or small separate String | `HMGET` / `GET` | Short business freshness, no mixed revisions |
| IDs belonging to category | Set | `SISMEMBER`, `SADD`, `SREM` | Event on membership change, whole-Set TTL |
| Top 20 best-selling products | Sorted Set | `ZADD`, `ZRANGE REV` | Ranking revision/day, key TTL |
| 100 most recent notifications | List if feed display only | `LPUSH`, `LTRIM`, `LRANGE` | TTL + length cap |
| Replayable invalidation events | Stream or durable broker | `XADD`/`XREADGROUP` | Retention + consumer lifecycle; clear fanout |
| Approximate unique viewers | HyperLogLog | `PFADD`/`PFCOUNT` | Time-bucket TTL |

**Not every row has only one answer:** if a system has different requirements or consistency models, the representation may differ; what must be proven is **read/write pattern, cost, expiration, and fault semantics**.

### Task 2 — practice Redis commands with hypothetical keys

**A. String snapshot with TTL in the same command**

~~~redis
SET lab:catalog:v1:P123 "{\"revision\":21,\"priceMinor\":450000}" EX 60
GET lab:catalog:v1:P123
TTL lab:catalog:v1:P123
TYPE lab:catalog:v1:P123
~~~

**B. Hash field reads**

~~~redis
HSET lab:product-hash:P123 revision 21 priceMinor 450000 currency VND
EXPIRE lab:product-hash:P123 60
HMGET lab:product-hash:P123 priceMinor currency
HGETALL lab:product-hash:P123
TTL lab:product-hash:P123
~~~

**C. Set membership**

~~~redis
SADD lab:category:C17 P123 P124 P125
SISMEMBER lab:category:C17 P123
SREM lab:category:C17 P125
SCARD lab:category:C17
~~~

**D. Ranking with Sorted Set**

~~~redis
ZADD lab:top-selling 87 P123 65 P124 102 P125
ZRANGE lab:top-selling 0 1 REV WITHSCORES
ZSCORE lab:top-selling P125
ZREVRANK lab:top-selling P123
~~~

**E. Bounded feed List**

~~~redis
LPUSH lab:feed:U77 n301 n302 n303
LTRIM lab:feed:U77 0 1
LRANGE lab:feed:U77 0 -1
LLEN lab:feed:U77
~~~

Run these commands only in an **authorized local/test Redis namespace**, never on production Redis or against real data. Not all demo commands include TTLs yet; the goal is to pick types and observe behavior, then **add proper TTLs to every cache key** when finalizing the design. `lab:*` keys must be cleaned up cleanly in the test environment.

### Task 3 — analyze consistency and memory

Suppose the database is at revision 22, but loader A fetched revision 21 before commit:

1. With an unconditional String `SET`, what happens if A writes after a consumer already published v22?
2. With a Hash, could `HSET priceMinor` from v22 and `HSET currency` from v21 produce a mixed-revision snapshot?
3. If you `DEL` the key, does the Lua revision guard in Section 13 still remember v22? What more reliable source metadata is needed?
4. If a category Set holds 1,000,000 IDs, why is `SMEMBERS` on the request path more dangerous than `SISMEMBER`?
5. If all 500,000 products are placed into **one Hash key**, what happens on single-key eviction compared to 500,000 String keys?
6. If a Redis key TTL is 120 seconds while the snapshot is already 119 seconds old, may L1 grant itself 30 fresh seconds?

Answer with a **risk → mitigation → residual risk** table rather than merely naming commands.

### Task 4 — fault injection

Create tests covering these scenarios:

~~~text
T1: Redis GET key -> nil; loader loads DB successfully.
T2: Redis GET timeout; do not turn into NotFound or fall back every request to DB.
T3: 1000 concurrent requests miss P123; bound source loader count.
T4: Writer commits revision 22; loader revision 21 finishes late.
T5: Hash updates only priceMinor, new revision, other fields remain from old version.
T6: Redis maxmemory evicts a large key.
T7: Redis Cluster routes an MGET/script across multiple hash slots.
T8: Pod A receives invalidation, offline pod B misses fanout.
T9: JSON module absent; do not send JSON.GET to Redis core.
T10: Redis failover causes ACKed key/revision to be missing on new primary.
~~~

Measure **response correctness**, not just Redis status codes. Check metrics: `sourceRevision`, `freshUntil`, payload bytes, Redis p95/p99, source QPS, hit/miss, heap/GC, key size, retry attempts, and load concurrency.

### Task 5 — benchmark String vs Hash vs JSON module

With 100,000 products, run two distributions:

- **A:** 90% full-object reads, 10% full-snapshot updates.
- **B:** 90% `HMGET` of two fields, 10% price-only updates.

Measure in the same environment, with identical source/value size, TTL, and client/pod counts. Do not rely solely on median Redis command latency; measure **end-to-end Spring API latency**, CPU/GC, serialized bytes, memory, and invalidation capability. If RedisJSON is absent in the deployment, record "unsupported"; do not simulate `JSON.GET` with `GET` and report it as a same-structure benchmark.

**Expected reasoning:** a simple String may win on full-snapshot workloads; Hash may win when only a few fields are usually needed; every choice still requires TTL, version checks, and capacity policy.

## 19. Selection checklist, common pitfalls, and self-check questions

### 19.1. Pre-deployment checklist

| Check item | Question |
| --- | --- |
| Logical item | Which snapshot/collection does the cache item represent, and which service owns it? |
| Access pattern | Full value read, field read, membership, rank, feed, or event log? |
| Key scope | Are tenant/locale/currency/segment/schema version accurate and complete? |
| Data type | Does Redis String, Hash, Set, ZSet, List, or Stream reflect the semantics? |
| Serializer | How is the Java value encoded, and are schemas/versions compatible? |
| TTL | Whole-key expiration or per-field/member requirement? Do client and Redis version support it? |
| Freshness | Are `sourceRevision` and `freshUntil` carried across tiers? |
| Invalidation | Are DB commit, outbox, Redis L2, and Caffeine L1 protocols clear? |
| Atomicity | Is a single command enough? Are there read–modify–write/lost update/stale fill issues? |
| Memory | Do key count, big keys, `maxmemory`, eviction domain, and replicas fit the budget? |
| Cluster | Do multi-key ops/scripts share hash slots when required? Does the client handle routing? |
| Failure modes | Is Redis miss distinct from unavailable; can failover lose values/revisions? |
| Stampede | Are single-flight, bounded loading, and timeout/retry budgets in place? |
| Observability | Are hit/miss, Redis p99, DB QPS, bytes, stale mismatches, and evictions measured? |

### 19.2. Misconceptions to avoid

1. **"Java objects must use Redis Hash."** False; an object can be a serialized String snapshot, and Hash is only suitable when access patterns need fields.
2. **"HSET on a new field automatically sets the configured TTL."** False without an explicit policy/appropriate command; a new Hash key may have no TTL.
3. **"Set preserves insertion order."** False; use List for push order or Sorted Set for score ranking.
4. **"ZSet score is member expiration time."** False; cleanup by cutoff or another policy is required; `EXPIRE` applies to the whole key.
5. **"XREADGROUP delivers an event to every pod in the group."** False; consumer groups have work-sharing semantics.
6. **"A String containing JSON is RedisJSON."** False; JSON path commands depend on deployed modules/capabilities.
7. **"HGETALL is always cheap because Redis is in memory."** False for very large keys; network and deserialization costs remain.
8. **"Redis commands are atomic so DB and cache stay consistent."** False; source transactions and version/freshness remain necessary.
9. **"Evicting Redis L2 clears Caffeine L1 too."** Not automatically; each JVM has its own cache.
10. **"A 90s TTL from cache load equals a 90s source age."** False when snapshots are carried across tiers or restored from older versions.

### 19.3. Self-check questions

1. When 95% of requests read the full ProductSnapshot, why can Redis String be more suitable than Hash?
2. When each request reads only two fields of a 40-field object, what are the benefits and risks of Hash?
3. Can a Redis key be both String and Hash? What happens if `HGET` targets a String?
4. How do you choose between Set and Sorted Set when a feature both checks membership and displays top-N?
5. How do `LPUSH`/`LTRIM` differ from `XADD`/`XREADGROUP` in data goals and delivery?
6. Why cannot RedisJSON be assumed present on every Redis endpoint?
7. Does Redis `EXPIRE hashKey` apply to the entire Hash or expire individual fields automatically?
8. Why can updating several fields sequentially produce a snapshot mixing two revisions?
9. Why do atomic `SET ... NX` or `HSET` not automatically prevent an older-revision loader from overwriting?
10. Once a key is `DEL`eted, can a Lua guard comparing the old revision inside that key still protect against stale fills?
11. Why should all product IDs of a tenant not be kept in one giant Hash key?
12. How does Redis Cluster affect `MGET` and multi-key scripts?
13. If Redis L2 holds a 119-second-old snapshot and Caffeine L1 just loaded it, which timestamp should determine L1's TTL?
14. Why must a Redis outage be handled differently from a cache miss in error handling?
15. Which metrics prove a data type choice lowers bytes, latency, and source QPS while preserving revision/freshness?

**Completion criterion:** you select a **Redis data type by the access pattern and lifecycle of the logical cache item**, not by Java object names; knowing to use String for snapshots, Hash for field access, Set for membership, Sorted Set for ranking, List for simple feeds, and Stream for event logs when requirements match. You control TTL, eviction, serialization, atomic updates, invalidation, read–invalidate–put, and cache loss on failover; integrating Spring Data Redis/Caffeine with timeouts and source load budgets. Finally, you **prove your choice with measurements** of Redis bytes/p95/p99, memory, cache hit/miss, DB QPS, and data age — so the **DATA_CACHING** module achieves performance while safeguarding correctness, freshness, and capacity.
