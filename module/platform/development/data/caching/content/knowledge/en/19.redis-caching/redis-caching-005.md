# Distinguishing Non-Existent Values from Empty Values

In Redis, a **non-existent key** and a **key that exists with an empty value** are two distinct states. At the business layer, both also differ from **a product not existing in the database**, **a query succeeding with an empty list**, or **Redis failing to respond due to a timeout**.

Confusing these states can have major consequences: the application repeatedly queries PostgreSQL despite having cached a valid empty result; the API returns `404 Not Found` to users when Redis actually errored; a negative cache hides a newly created record; or data is accidentally shared across tenants.

The lesson **"Distinguishing Non-Existent Values from Empty Values"** belongs to the **Redis for Caching** chapter of the **DATA_CACHING** module. It focuses on how Redis represents missing/empty values, how Spring Data Redis and Spring Cache convert data, how to design negative caching, TTLs, invalidation, cache keys, and cache stampede prevention. The module's goal remains **reducing latency and source load** without trading off **correctness, freshness, and capacity**, verified through practical operational metrics.

## 1. Distinguish at least three state layers

Before writing code, clearly separate:

| Layer | Question | Example States |
| --- | --- | --- |
| **Redis storage** | Is there a key/field in Redis? | Key absent; key present with string `""`; key present with non-empty string |
| **Cache protocol** | Did the cache read succeed? | `HIT`, `MISS`, `UNAVAILABLE`, `DESERIALIZATION_ERROR` |
| **Business domain** | Does the source have permissible data? | `FOUND`, `NOT_FOUND`, successful query returning `[]`, `FORBIDDEN` |

Examples:

```text
GET cache:product:42 -> Redis nil
    => Redis key does not exist (cache miss)
    => DOES NOT prove DB lacks product 42

GET cache:description:42 -> ""
    => Redis key exists, value is a 0-byte string
    => May be a valid empty description

GET cache:search:shoes -> "[]"
    => Redis key exists, value is an empty JSON array
    => Previous query may have succeeded with zero results

GET cache:product:404 -> "{\"state\":\"NOT_FOUND\"}"
    => Redis key exists, value represents a negative source conclusion
    => This is a negative cache hit, not a Redis miss

GET cache:product:42 -> timeout
    => Key state cannot be determined from this read
    => MUST NOT be inferred as miss or NOT_FOUND
```

**Core principle:** a Redis command returning no key **speaks only about the cache**, not on behalf of the authoritative data source. Conversely, Redis holding a key with an empty value can still be a **completely valid cache hit**.

## 2. Redis String: `nil` and empty string are two distinct outcomes

Redis Strings are binary-safe; values can have length **0 bytes**. Try these commands:

```redis
DEL demo:absent demo:empty demo:text
SET demo:empty "" EX 60
SET demo:text "hello" EX 60

GET demo:absent
GET demo:empty
GET demo:text

EXISTS demo:absent
EXISTS demo:empty
EXISTS demo:text
```

Expected semantics:

| Command | Logical Result | Meaning |
| --- | --- | --- |
| `GET demo:absent` | Redis nil/null reply | No key exists |
| `GET demo:empty` | 0-length Bulk String | Key exists with empty value |
| `GET demo:text` | String `hello` | Key exists with non-empty value |
| `EXISTS demo:absent` | `0` | No key exists |
| `EXISTS demo:empty` | `1` | Key exists despite empty value |
| `EXISTS demo:text` | `1` | Key exists |

**How `redis-cli` displays** nil, empty strings, and escaped characters can vary by display mode/version. Do not build parsers around terminal output strings; applications must rely on the **reply type decoded by the Redis client**.

### At the RESP2 protocol level

In RESP2, roughly speaking:

```text
GET non-existent key:
    $-1\r\n                 # Null Bulk String

GET existing key with 0-byte value:
    $0\r\n\r\n               # 0-length Bulk String

GET key containing "hello":
    $5\r\nhello\r\n
```

This is a **protocol-level distinction**, not merely a formatting difference. RESP3 has its own null type; properly configured clients map replies to corresponding language representations. Bugs arise when application code **discards this information** by collapsing both to `""` or `null`.

### Pitfalls with emptiness checks

Incorrect pseudocode:

```javascript
const value = await redis.get(key);

if (!value) {
  // Wrong: "" is falsy yet can be a valid cache hit.
  return loadFromDatabase();
}
```

Correct with a JavaScript client returning `null` when a key is absent:

```javascript
const value = await redis.get(key);

if (value === null) {
  return loadFromDatabase();
}
// value === "" is still a cache hit.
return value;
```

**Note:** know your **actual client/serializer contract**. Some clients return byte arrays, optional wrappers, or custom types instead of strings. Do not copy `=== null` logic blindly across languages/libraries without checking.

## 3. Length 0 is not enough to conclude key presence

Some seemingly convenient commands **do not distinguish them**:

```redis
STRLEN demo:absent
STRLEN demo:empty
```

For Redis Strings, `STRLEN` returns **0** when the key does not exist, and also returns **0** when the key exists with an empty value. Therefore:

\[
\operatorname{STRLEN}(k)=0
\quad\not\Rightarrow\quad
k\text{ does not exist}
\]

Nor does it prove the key definitely exists.

Similarly, `PTTL` has its own semantics:

| `PTTL key` | Interpretation |
| --- | --- |
| `-2` | Key did not exist when command checked |
| `-1` | Key exists without an expiration deadline |
| Non-negative number | Remaining time in milliseconds per Redis result |

Do not replace `GET` entirely with `PTTL`: TTL holds no value. And calling `GET`, `EXISTS`, `PTTL` as **three separate commands** lets the key expire or mutate **between commands**.

### Race between `GET` and `EXISTS`

```text
T0 Client GET k -> nil
T1 Other worker SET k ""
T2 Client EXISTS k -> 1

Combining the two into "GET returned nil yet key exists":
    those are two different time snapshots, not a Redis contradiction.
```

When atomic state reading is genuinely required, use a single-key operation/script and understand its cost. For Redis Strings, in most cases **`GET` alone suffices to separate nil from empty strings**; adding `EXISTS` on every request typically just increases network QPS.

## 4. Lua: when needing a snapshot of key state alongside TTL

A single-key script can return presence, value, and TTL in one atomic execution:

```lua
-- KEYS[1]: Redis String key
local value = redis.call('GET', KEYS[1])

if not value then
    return {0, '', -2} -- key absent
end

return {1, value, redis.call('PTTL', KEYS[1])}
```

Meaning:

- First element `0/1` is the **existence flag**.
- Second element is the **value**, possibly an empty string.
- Last element is TTL in milliseconds or `-1`.

If the key holds a non-String type, `GET` can error with `WRONGTYPE`; this script is **not a multi-type reader**.

**Execution note:** Lua scripts must have bounded work and be invoked via an appropriate Redis client. In Redis Cluster, a single-key operation like this routes to the slot's owner node; multi-key scripts must obey hash slot rules. Never use Lua on every `GET` just to compensate for a `null`-check bug: fix the client logic first.

## 5. With Redis Hash, "missing field" differs from "empty field"

A Hash is a collection of field → value pairs. A field can exist with an empty string:

```redis
HSET product:42 description ""
HSET product:42 name "Backpack"

HGET product:42 description
HGET product:42 missingField

HEXISTS product:42 description
HEXISTS product:42 missingField

HGETALL product:42
```

Expected:

| Command | Meaning |
| --- | --- |
| `HGET ... description` | Returns empty string (field exists) |
| `HGET ... missingField` | Returns nil (field absent) |
| `HEXISTS ... description` | `1` |
| `HEXISTS ... missingField` | `0` |
| `HGETALL ...` | Fields/values currently in the hash |

If the **hash key itself does not exist**, `HGET` also returns nil. To separate "hash does not exist" from "hash exists without field X", `EXISTS`/`TYPE`/`HEXISTS` can be used per contract, keeping in mind inter-command race risks.

### Why can `HGETALL` cause ambiguity?

On a non-existent hash key, `HGETALL` returns an empty result set. Some clients convert this to `Map.empty`. If business code only checks `Map.isEmpty()`, it cannot tell:

- The Redis key does not exist, or
- The requested set of fields is empty.

In Redis, a hash whose last field was deleted normally **no longer has a key**; do not rely on "hash exists with zero fields" as a durable state to preserve. If business semantics mean **"computed, and has zero attributes"**, store an **explicit envelope/marker** instead of expecting Redis to retain an empty hash.

## 6. Collection types: empty results do not prove key presence

Several Redis commands return an empty collection when the key does not exist:

```redis
LRANGE list:missing 0 -1
SMEMBERS set:missing
ZRANGE zset:missing 0 -1
HGETALL hash:missing
```

The application may receive:

```text
[]    # or corresponding empty set/map
```

These results **do not carry a "key existed" flag**. A Redis collection whose last element is removed normally disappears as a key; to represent "queried successfully with zero elements", you can:

1. Store a **Redis String containing JSON `[]`**.
2. Store an envelope with `state: FOUND` and `payload: []`.
3. Store metadata/markers with their own TTL representing the computed result.

The choice must weigh storage cost, expiry semantics, and whether collection operations are needed inside Redis. Not every empty query needs a separate key, yet **do not collapse miss and empty-result into the same `[]`** when distinguishing them affects source load and API logic.

## 7. A Redis String containing `"null"` is not Redis nil

Observe:

```redis
SET demo:jsonNull "null" EX 60
SET demo:jsonEmptyArray "[]" EX 60
SET demo:jsonEmptyObject "{}" EX 60
SET demo:literalEmpty "" EX 60
```

All four keys **exist**. Their values are:

| Redis raw value | Meaning after JSON decode (if applicable) |
| --- | --- |
| `null` (four characters) | JSON null |
| `[]` | Empty array |
| `{}` | Empty object |
| `""` (0 bytes) | Empty raw string; **not a standalone valid JSON document** |

A **Redis null reply** for a missing key differs from a stored **JSON `null` text**.

A risk:

```text
Redis GET k -> bytes "null"
JSON.deserialize(...) -> Java null
App checks if (value == null) -> treats as cache miss
```

Information that **the key was present** is lost at deserialization. If `null` is a valid business result or special marker, preserve raw presence state or use a tagged envelope.

### "Empty" values come in many forms

```text
""       0-length string
" "      String with one space
"\t"     String with tab
"0"      String with character zero
"false"  String with text false
[]       Empty array (JSON)
{}       Empty object (JSON)
null     JSON null
false    Boolean false (after decode)
0        Number 0 (after decode)
```

They **are not synonymous**. For instance, a balance of `0`, boolean `false`, and description `""` can all be valid data. Never use `isBlank()`, `isEmpty()`, or truthiness as a universal rule for cache misses.

## 8. Three outcomes commonly conflated in a search API

Suppose the API is:

```text
GET /catalog/products?category=unknown
```

Possible outcomes:

**Case A — first time:** Redis lacks a cache key for this query. This is a **MISS**. The service must read the source (or apply a valid fallback rule).

**Case B — queried successfully:** DB returns a list of 0 products. This is a **successful yet empty business result**. Redis can cache `FOUND([])` so subsequent calls **HIT**.

**Case C — source confirms single resource does not exist:** `GET /products/p-404` can return 404. We can cache `NOT_FOUND` briefly, yet this is a **negative cache hit**, not Redis nil.

**Case D — Redis or DB fails:** It is unknown whether the key/value is valid; return an error, degrade, or fall back within bounds — **do not fabricate `[]` and report success**.

| Case | Redis state | Domain state | Example API result |
| --- | --- | --- | --- |
| Cache unpopulated | MISS | Unknown | Read source |
| Search succeeded, 0 products | HIT with `FOUND([])` | Success, empty list | `200 []` |
| Product missing in DB | HIT with `NOT_FOUND` | Not found | `404` per contract |
| Product has `description=""` | HIT with `FOUND` | Product exists, empty field | `200`, empty description |
| Redis timeout | UNAVAILABLE | Unknown | Bounded fallback / `503` |
| Unauthorized | Must not leak arbitrarily | FORBIDDEN or masked 404 per policy | Controlled `403`/`404` |

**An empty list is data, whereas a Redis miss is a storage state.** Conflating the two leads to wrong caching, monitoring, and source protection.

## 9. Designing an explicit envelope instead of inferring from payload

A stable format should carry:

- `schemaVersion` to support serializer changes.
- `state` for the business outcome.
- `payload` which may be an empty string, empty array, or empty object.
- `validatedAt` or `observedAt` to interpret freshness.
- `hardExpiresAt` if multiple tiers must enforce one logical deadline.
- `sourceRevision` or generation when the source provides appropriate versioning.

### Present data with an empty field

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "id": "p-42",
    "name": "Backpack",
    "description": ""
  }
}
```

### Successful query, empty result list

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": []
}
```

### Source confirms a resource does not exist

```json
{
  "schemaVersion": 1,
  "state": "NOT_FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z",
  "payload": null
}
```

If an item was **DELETED** and has a tombstone revision, that revision can be included. If it is simply "never saw this ID", **do not invent a sourceRevision** the source does not support. `observedAt` reflects when the negative conclusion was obtained, not a promise the resource will remain absent forever.

### Envelope reading rules

```text
Redis nil:
    => CACHE_MISS

Redis has value:
    decode envelope
    validate schema, tenant/key scope, deadline, revision
    state == FOUND:
        => CACHE_HIT_FOUND, payload may be "", [], or {}
    state == NOT_FOUND:
        => CACHE_HIT_NOT_FOUND, if still within negative deadline
    invalid state:
        => CACHE_PROTOCOL_ERROR / CORRUPT_ENTRY

Redis timeout/connection error:
    => CACHE_UNAVAILABLE, must not create NOT_FOUND
```

Explicit metadata keeps code from branching on `payload == null` and accidentally conflating a missing product with a legitimately nullable business field.

## 10. Spring Data Redis: `StringRedisTemplate` can separate nil from empty string

With `StringRedisTemplate`, using `opsForValue().get(key)` and a standard String serializer:

- **Key does not exist:** call typically returns `null`.
- **Key exists with empty string:** call returns `""`.
- **Key contains `"null"` text:** returns `"null"`.

An illustrative adapter:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

enum RawReadKind { HIT_VALUE, HIT_EMPTY, MISS }

record RawCacheRead(RawReadKind kind, String raw) {}

class RawRedisReader {
    private final StringRedisTemplate redis;

    RawRedisReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RawCacheRead get(String key) {
        try {
            String value = redis.opsForValue().get(key);

            if (value == null) {
                return new RawCacheRead(RawReadKind.MISS, null);
            }
            if (value.isEmpty()) {
                return new RawCacheRead(RawReadKind.HIT_EMPTY, "");
            }
            return new RawCacheRead(RawReadKind.HIT_VALUE, value);
        } catch (DataAccessException ex) {
            // CacheUnavailableException is a custom application exception.
            throw new CacheUnavailableException("Redis read failed", ex);
        }
    }
}
```

This snippet assumes `CacheUnavailableException` is defined in the application. Some codec/driver errors may be wrapped in different exception classes; production adapters must handle the actual library and exception hierarchy.

**Never write:**

```java
String raw = redis.opsForValue().get(key);
if (raw == null || raw.isBlank()) {
    return loadFromDatabase();
}
```

Because `""` or `"   "` may be valid data. Furthermore, an adapter reading **raw Strings** should not guess JSON business nulls or 404s; decoding and domain interpretation belong to another layer.

## 11. When using JSON serializers, preserve key presence information

A `RedisTemplate<String, MyDto>` using a JSON serializer can return `null` when the key does not exist. Yet if the Redis raw value encodes JSON `null`, some deserializers also produce `null`. A lone Java `null` then **loses whether the key existed**.

Three design options:

1. **Disallow serialized JSON null as a standalone cache value:** always store explicit `FOUND`/`NOT_FOUND` envelopes.
2. **Read raw bytes or presence state in the adapter layer** prior to decoding, if a special design truly needs valid bare null.
3. **Return a dedicated result type** (`HIT`/`MISS`/`ERROR`) and use a serializer with an explicit null contract instead of returning bare `T|null` to the business layer.

If code calls `EXISTS` after `GET` to disambiguate, note the **TOCTOU race**. Two separate commands are not an atomic snapshot. For ordinary caches, **envelopes + clear serialization conventions** are simpler and more reliable.

### Avoid mixing serializers

```text
Service A:
    SET product:p-42 "" (raw String)
Service B:
    EXPECTS product:p-42 as JSON object
Service C:
    EXPECTS product:p-42 as Java-serialized object
```

Sharing a key across different codecs is a design bug. An empty entry can cause a deserialization error, which then gets misread as a cache miss or business NOT_FOUND. Use versioned keys/cache regions and consistent serializers:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42
```

**Decode errors must be observed** with an appropriate invalidation/rebuild plan; never silently convert them into "no product".

## 12. Spring Cache: `null`, `Optional.empty`, and null caching

Spring Cache provides the `Cache`/`CacheManager` abstraction and `@Cacheable`. At the abstraction level, `cache.get(key) == null` normally indicates **no cache entry**, whereas a cached null requires a provider-supported wrapper/sentinel to distinguish.

Spring Cache defines `ValueWrapper`; depending on how the cache is accessed, `get(key)` and `get(key, type)` have different return contracts. Thus **do not infer** how a `null` was serialized into Redis just by seeing a Java method return `null`.

### Example disabling null caching

```java
@Cacheable(
    cacheNames = "productByIdV3",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductView find(UUID tenantId, UUID productId) {
    return repository.findView(tenantId, productId).orElse(null);
}
```

`unless = "#result == null"` prevents storing null results per the annotation, assuming compatible expression semantics and return type. Without caching nulls, repeated lookups for a non-existent ID will **constantly miss** (unless another layer handles negative caching).

### RedisCacheConfiguration

```java
RedisCacheConfiguration configuration =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(60))
        .disableCachingNullValues();
```

This instructs the Redis cache region **not to store nulls** per Spring Data Redis mechanisms. If the application wants negative caching, do not merely enable null caching assuming you automatically get a negative cache with **short TTL, explicit state, and post-CREATE invalidation**. Define and test the semantics explicitly.

### With `Optional<ProductView>`

`Optional.empty()` can receive special handling in supporting versions of the Spring Cache abstraction, such as unwrapping when evaluating cache operations. Thus, never assume:

```text
Optional.empty() = Redis key does not exist
```

nor assume:

```text
Optional.empty() = a negative cache hit
```

**Integration-test** your exact Spring Boot, Spring Framework, Spring Data Redis, cache manager, serializer, TTL, and annotations. When three clear states are needed, return/store a **DTO separating `Found` and `NotFound`**, rather than relying on bare null/empty.

## 13. A cache result type should capture all states

A simple yet expressive cache interface:

```java
sealed interface CacheRead<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheRead<T> {}
record CacheMiss<T>() implements CacheRead<T> {}
record CacheUnavailable<T>(String reason) implements CacheRead<T> {}
```

Here, `CacheHit` only states that **the cache command returned a valid value**. That value can contain:

```java
sealed interface DomainLookup<T>
    permits Found, NotFound {}

record Found<T>(T value) implements DomainLookup<T> {}
record NotFound<T>() implements DomainLookup<T> {}
```

Conceptual types:

```text
CacheRead<DomainLookup<ProductView>>

CacheMiss
    => Redis lacks an entry

CacheHit(Found(productWithEmptyDescription))
    => Object exists, empty description

CacheHit(NotFound())
    => Negative cache hit previously confirmed by source

CacheUnavailable("timeout")
    => Unknown whether cache holds an entry
```

This pattern demonstrates **two independent state layers**. Concrete Java code should adapt types/generics/imports to the project's Java version. An architecture needing `HIT_EMPTY_COLLECTION` can inspect `Found(List.of())` at the business layer **without treating it as a cache miss**.

### Read-path state machine

```mermaid
flowchart TD
    A[GET Redis cache key] --> B{Cache protocol outcome}
    B -->|Missing key| C[Cache MISS]
    B -->|Value present| D[Decode envelope]
    B -->|Timeout/error| E[Cache UNAVAILABLE]
    D --> F{Schema, deadline, scope valid?}
    F -->|No| G[Corrupt/stale entry policy]
    F -->|Yes| H{Domain state}
    H -->|FOUND| I[Return payload: may be empty]
    H -->|NOT_FOUND| J[Return unexpired negative conclusion]
    C --> K[Read source with load limits]
    G --> K
    E --> L{Fallback permitted?}
    L -->|Yes, within budget| K
    L -->|No| M[Degraded/error, never fake NOT_FOUND]
    K --> N[Map to FOUND or NOT_FOUND]
    N --> O[Cache admission/TTL/version guard]
    O --> P[Return API contract result]
```

**Not every schema error should trigger unconditional immediate key deletion:** if multiple service versions use different serializers, an old client deleting a key can drop valid data written by a new client. Use namespace/schema versioning and migration strategies.

## 14. Cache-aside: handling "queried but empty" properly

Suppose listing products in a category:

```text
GET /catalog/categories/c-9/products
```

On the first Redis miss, PostgreSQL returns **0 rows**. If code caches `[]` as a valid result, subsequent requests do not re-run the query.

Pseudocode:

```text
listProducts(tenant, category):
    authorizeQuery(tenant, category)

    key = buildKey(tenant, category, viewVersion)
    cacheRead = readEnvelopeFromRedis(key)

    if cacheRead is HIT(FOUND(payload)):
        return payload      # payload may be []

    if cacheRead is HIT(NOT_FOUND):
        # Only valid if this endpoint's domain truly has that concept.
        return domainNotFound()

    if cacheRead is MISS:
        rows = repository.queryProducts(tenant, category)
        envelope = FOUND(rows)  # even when rows.length == 0
        maybeCacheWithTTLAndRevision(key, envelope)
        return rows

    if cacheRead is UNAVAILABLE:
        return boundedFallbackOrError()
```

### Why is an empty list not always a negative cache?

A valid search endpoint returning 0 results normally means **"query succeeded with an empty result set"**, not **"the queried resource does not exist"**.

- `GET /products/p-404` can use `NOT_FOUND`.
- `GET /categories/c-9/products` for an existing category can use `FOUND([])`.
- If category `c-9` genuinely does not exist, API policy may return 404 or another outcome, **distinct from an existing category with no products yet**.

Pick the state per **endpoint contract**, rather than treating `rows.isEmpty()` as "key absent".

## 15. Negative caching: caching `NOT_FOUND` conclusions under control

**Negative caching** stores a source-validated negative result to avoid repeating source queries for the same absence.

Example: a non-existent ID queried 5,000 times/sec:

```text
Without negative caching:
  If every miss calls source: up to 5,000 queries/s

With negative caching:
  First request confirms NOT_FOUND
  Redis stores short-TTL marker
  Subsequent reads hit marker and return 404 per policy
```

However, negative values easily become **stale**: a record may be created right after the check.

### Do not use an empty string as a `NOT_FOUND` sentinel if it is also valid data

Wrong:

```text
Redis value "":
    sometimes means product.description is empty
    sometimes means product does not exist
```

Better:

```json
{
  "schemaVersion": 1,
  "state": "NOT_FOUND",
  "observedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

### Positive TTL and negative TTL should not match by default

Suppose:

- Positive cache TTL: 60 seconds.
- Negative cache TTL: 5 seconds.
- When CREATE succeeds: invalidate the negative key after commit.

These are **illustrative test values**, not universal defaults. Negative TTL must come from requirements on "how soon newly created records become visible", miss costs, and source load.

| Data category | Policy direction |
| --- | --- |
| `FOUND`, rarely changes | Longer TTL if freshness SLO permits |
| `FOUND([])` for volatile queries | TTL matching how often the list changes |
| `NOT_FOUND` for IDs often created later | Short negative TTL and invalidate on CREATE |
| `FORBIDDEN` due to permissions | Never negative-cache globally and unconditionally |
| Timeouts, Redis errors, DB errors | **Never cache as `NOT_FOUND`** |

### Negative caches can suffer cardinality attacks

If clients send millions of random IDs, caching every `NOT_FOUND` for 5 seconds can still create hundreds of thousands of keys, evicting valuable entries. You need:

- Admission control based on repeat-read likelihood.
- Key cardinality and TTL limits.
- Rate limiting for invalid-ID requests.
- Metrics for negative hits/writes and evictions.
- Proper tenant scope and permissions.

**Reducing source queries is not a reason to cache every error or every missing ID indefinitely.**

## 16. Cache keys must reflect the scope of empty and negative results

A negative cache is safe only if the key separates conditions affecting whether an item is found or visible.

Dangerous example:

```text
product:42
```

If tenant A owns product 42 while tenant B does not, a shared `NOT_FOUND` cache can hide A's product, or conversely leak information.

Structured keys:

```text
catalog:prod:productById:v3:t:tenant-A:id:p-42
catalog:prod:productById:v3:t:tenant-B:id:p-42
```

For query results:

```text
catalog:prod:categoryProducts:v2:t:tenant-A:c:c-9:lang:vi:page:1:filterHash:abc
```

Include all dimensions affecting **returned data**: tenant, visibility, locale, filters, sorting, pagination, schema/representation version. If results depend on the actor or rapidly changing permissions, use a dedicated strategy; do not dump raw tokens/PII into keys.

### `FORBIDDEN` is not `NOT_FOUND`

Some APIs deliberately return 404 for resources the caller is unauthorized to know exist. That is an **API-layer security decision**, not permission for Redis to cache a shared `NOT_FOUND` across all actors.

A negative cache created under actor A's permissions may be invalid for actor B. **Authorization must run before consuming any cache hit**, especially when Spring `@Cacheable` skips the method body on hits.

## 17. CREATE, UPDATE, DELETE, and invalidation of negative results

If a non-existent product is cached as `NOT_FOUND` at 10:00:00 with a 30-second TTL, then created in the DB at 10:00:03, users can keep getting 404 until 10:00:30 without invalidation.

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis
    participant DB as Database
    participant W as Writer
    R->>C: GET product:p-42
    C-->>R: MISS
    R->>DB: SELECT p-42
    DB-->>R: No rows
    R->>C: SET NOT_FOUND EX 30
    W->>DB: INSERT p-42; COMMIT
    W->>C: Invalidate key
    R->>C: GET product:p-42
    C-->>R: MISS -> can read new version
```

Crucial rule: **post-commit invalidation** — do not delete keys prematurely before the transaction actually commits.

### What needs to be invalidated?

When creating a product:

- Negative cache of `productById`.
- Category product lists possibly shifting from `FOUND([])` to `FOUND([p-42])`.
- Related counts/aggregates and search results.
- Caffeine L1 if the same key exists across multiple JVMs.
- Metadata/generations if consistency policy requires it.

A `DEL productById:p-42` in Redis **does not automatically update** `categoryProducts:c-9` caches or Caffeine copies on other instances.

### DELETE can create negative caches, yet must block resurrection

After DELETE, a slow reader that previously read `FOUND` pre-commit can write back the positive value after invalidation. If the contract forbids this, use tombstones/source revisions/sufficiently durable generations or an appropriate source-check path.

## 18. Dangerous race: negative cache stale fill after CREATE

Invalidation alone is not enough in every scenario:

```mermaid
sequenceDiagram
    participant R as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis cache
    R->>DB: SELECT p-42
    DB-->>R: Absent (before CREATE)
    W->>DB: INSERT p-42; COMMIT revision=18
    W->>C: DEL negative cache key
    R->>C: SET NOT_FOUND (arrives late)
    Note over C: Negative cache resurrects after invalidation
```

Consequence: a user who just created a product can get 404 for that very product.

### Protection levels to choose from

**Basic level — bounded eventual consistency:** short negative TTL, post-commit invalidation, and visibility lag tracking. Accepts a clearly documented stale window.

**Moderate level — generation versioning:** loads write against a generation; CREATE advances the generation so loaders from earlier generations are rejected. Requires a reliable generation store.

**Strict level — revision floor/tombstone/CAS:** after commit, store a minimum floor that candidates must meet; cache puts compare atomically and reject older results. For an item that **never existed**, the source might not have a per-item revision for "not found"; use a dataset/tenant/partition revision or system-generated token/epoch with an explicit contract.

**Never assume a `NOT_FOUND` always carries a monotonically increasing `sourceRevision`** if the source does not actually provide one.

### A deleted key retains no history

Suppose an old reader carries revision 17 and a consumer already `DEL`eted the rev17 entry after rev18 committed. The cache is empty; comparing candidates solely against existing cached values fails to spot that rev17 is stale. When strong protection is needed, maintain a **version floor surviving DEL** or check the source.

In Redis Cluster, multiple keys participating in a Lua/CAS script must share the same hash slot per the key contract; if eviction/failover drops the version floor, provide a recovery path from a trustworthy source.

## 19. Multi-tier reads: Redis miss differs from Caffeine miss

In a system with:

```text
Request -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

distinguish:

- **Caffeine L1 miss:** no valid entry **in this JVM**.
- **Redis L2 miss:** no valid entry in the shared cache tier.
- **Source NOT_FOUND:** the entity truly does not exist per verified query/authorization.

A valid flow:

```text
L1 miss -> L2 hit FOUND("")
    => return valid empty string, may promote to L1

L1 miss -> L2 hit FOUND([])
    => return valid empty list, do not call DB

L1 miss -> L2 hit NOT_FOUND
    => negative cache hit; do not call DB if unexpired and in scope

L1 miss -> L2 miss
    => read DB within load limits

L1 miss -> L2 timeout
    => CACHE_UNAVAILABLE; fallback per policy, never treat as NOT_FOUND
```

**Never let a Caffeine `Optional.empty` wrapper swallow the difference between "Redis has no key" and "Redis holds a negative value".** If needed, cache an explicit `DomainLookup` type rather than an unannotated `Optional<Product>`.

### Preserve source hard deadlines

If Redis L2 holds a `NOT_FOUND` confirmed 4 seconds ago with a 5-second hard deadline, L1 must not promote it with a new 30-second TTL and serve 404 for another half-minute. Keep `hardExpiresAt` or cap L1 residency to **remaining time**.

Likewise, a `FOUND([])` just copied from L2 **was not** re-verified at the DB. Never reset source validation timestamps merely because data moved up a tier.

## 20. Redis Cluster, failover, and network errors must not turn into empty results

An application can encounter:

- `MOVED`: slot changed owner.
- `ASK`: temporary redirect during slot migration.
- `TRYAGAIN`: transient state requiring bounded retry.
- `CLUSTERDOWN`: cluster unable to serve per cluster state.
- `READONLY`, connection resets, timeouts after failover.
- `WRONGTYPE` when issuing wrong-type commands.
- Deserialization errors when key schemas change.
- Valid Redis nil when the key is genuinely absent.

Only the last case is a **normal cache miss**. A Cluster-aware client should handle routing/redirects within **timeout and retry budgets**. Once budgets expire, report `CACHE_UNAVAILABLE` rather than returning a generic `null`.

### Why do fallbacks need limits?

Suppose 12,000 GET/s with an 80% Caffeine hit rate. Redis L2 receives roughly:

\[
12.000\times(1-0{,}80)=2.400\ \text{GET/s}
\]

If Redis suffers an outage and the app treats every error as a miss sending 2,400 requests/s to the DB, while the DB safely sustains only 300 loads/s, the source faces multi-fold overload.

You need:

- Short timeouts matching the SLO.
- Per-key single-flight.
- Source bulkheads/concurrency limiters.
- Bounded queues, rate limits, and retries with backoff/jitter.
- Stale serving strictly **within permitted windows**.
- Error/degraded responses when the source cannot be verified and policy forbids stale data.

**A Redis failure is an infrastructure state, not a business value.**

## 21. `MGET` and pipelining: distinguish each element's result

When reading multiple String keys:

```redis
MGET demo:absent demo:empty demo:text
```

The ordered results contain three states:

```text
[ nil, "", "hello" ]
```

A batch adapter must preserve **key positions** and keep nil distinct from empty. Normalizing via:

```java
String normalized = value == null ? "" : value;
```

destroys the ability to separate misses from empty values. If putting results into a `Map` while skipping nil elements, document clearly that **omitted keys are misses**, not empty values.

### With Redis Cluster

Keys in `MGET` may belong to **different hash slots**. Sending a multi-key command as one standard Redis Cluster operation must obey same-slot constraints; some clients **split requests per slot**, which must not be mistaken for a cluster-wide atomic snapshot read.

If keys span slots, choose **bounded parallel GETs** or driver batch APIs with verified semantics. Never interpret `CROSSSLOT`/redirect failures as "all keys absent".

### Pipelining and per-command errors

A pipeline can return heterogeneous results: values, nils, and per-command errors. When Redis/network fails mid-pipeline, unreceived responses must not be filled in as `""` or `NOT_FOUND`; represent them as **UNAVAILABLE/UNKNOWN** per command or for the whole batch depending on contract.

## 22. Cache stampede on empty and negative results

A hot query consistently returning `[]` can overload the DB if coded as:

```text
cachedRows = redis.get(queryKey)
if cachedRows is null or cachedRows is empty:
    return db.query(query)
```

Even when Redis holds a valid `[]`, the application queries the DB on **every single request**.

With 5,000 requests/second hitting that empty query, that is **5,000 wasted loads**. Properly caching `FOUND([])` with suitable TTL and invalidation cuts source hits down to actual revalidation intervals.

### When a key genuinely misses

Within one JVM, Caffeine `cache.get(key, loader)` or `LoadingCache` can coalesce loads for the same key. Across multiple JVMs, there can still be one leader per JVM. Redis L2 helps share results after one leader writes, yet **does not automatically coalesce concurrent misses**.

Options by cost:

- Local single-flight for multiple threads hitting one key on a JVM.
- Redis shared negative caches/empty-hits to increase cluster-wide reuse.
- Distributed single-flight when the source is very expensive or many JVMs miss concurrently.
- TTL jitter if many keys expire together.
- Early refresh if business logic allows and a hard deadline exists.
- Backpressure when the source errors or query caches are bypassed.

**Longer negative-cache TTLs are not automatically better.** Stale `NOT_FOUND` can hide newly added products from users; balance source load against freshness SLOs.

## 23. Inspecting states in tests and debugging tools

A small test fixture in Redis:

```redis
DEL test:missing test:empty test:spaces test:zero test:false test:jsonNull test:emptyArray
SET test:empty "" EX 60
SET test:spaces " " EX 60
SET test:zero "0" EX 60
SET test:false "false" EX 60
SET test:jsonNull "null" EX 60
SET test:emptyArray "[]" EX 60
```

Verification:

| Key | Key exists in Redis? | Raw `GET` | Adapter behavior |
| --- | --- | --- | --- |
| `test:missing` | No | nil | MISS |
| `test:empty` | Yes | `""` | HIT_EMPTY |
| `test:spaces` | Yes | `" "` | HIT_VALUE, never treated as missing |
| `test:zero` | Yes | `"0"` | HIT_VALUE |
| `test:false` | Yes | `"false"` | HIT_VALUE |
| `test:jsonNull` | Yes | `"null"` | Raw HIT_VALUE; separate JSON decode step |
| `test:emptyArray` | Yes | `"[]"` | HIT_VALUE; empty array if JSON-decoded |

### Testing TTL and eviction

- When `PTTL` nears 0, verify entries can expire right between two commands.
- On `PTTL=-1`, locate the write path missing a TTL and fix it per policy; never assume infinite-lived values are valid.
- Under `maxmemory`/eviction, a key that previously held an empty value can turn into a **MISS** before TTL.
- When rewriting an empty value with `SET`, verify TTL is not reset/dropped accidentally.

### Testing Redis Hash

```redis
HSET test:hash field ""
HGET test:hash field
HEXISTS test:hash field
HGET test:hash absent
HEXISTS test:hash absent
HGETALL test:missingHash
```

Confirm `HGET` of an empty field differs from nil, whereas `HGETALL` on an absent key lacks a dedicated "key missing" marker.

### Test adapters without relying on terminal output

Tests should assert types/values from a **real Redis client** (or Redis integration tests) rather than `redis-cli` display strings like `(nil)`, `""`, or blank lines. Display formatting is not the application's API contract.

## 24. JUnit verification of StringRedisTemplate against real Redis

An integration test can run against Redis Testcontainers or a clearly configured test Redis, calling `StringRedisTemplate`:

```java
@Test
void distinguishesAbsentKeyFromEmptyString() {
    String absent = "test:absent:" + UUID.randomUUID();
    String empty = "test:empty:" + UUID.randomUUID();

    try {
        redis.delete(absent);
        redis.opsForValue().set(empty, "", Duration.ofSeconds(30));

        assertNull(redis.opsForValue().get(absent));
        assertEquals("", redis.opsForValue().get(empty));

        assertEquals(Boolean.FALSE, redis.hasKey(absent));
        assertEquals(Boolean.TRUE, redis.hasKey(empty));
    } finally {
        redis.delete(List.of(absent, empty));
    }
}
```

The snippet needs JUnit imports, `redis` injected as `StringRedisTemplate`, and a real Redis environment. Two calls (`GET`/`hasKey`) only verify state in a stable test; they **do not create an atomic snapshot** under concurrent writers.

Another test should ensure **JSON null is not treated as a miss** if the application allows it:

```java
@Test
void literalJsonNullIsNotRedisNil() {
    String key = "test:json-null:" + UUID.randomUUID();
    try {
        redis.opsForValue().set(key, "null", Duration.ofSeconds(30));
        String raw = redis.opsForValue().get(key);

        assertNotNull(raw);       // Redis key exists
        assertEquals("null", raw); // raw string has four characters
    } finally {
        redis.delete(key);
    }
}
```

Avoid sequential `Thread.sleep(60_000)` to test TTLs: use controlled short TTLs, suitable clocks/test fixtures, or fault injection for deadline logic. Concurrency tests should use latches/barriers to force timing of reads, CREATEs, invalidations, and stale fills.

## 25. Observability: separating empty hits, negative hits, and errors

A single `cache_hit_rate` metric can mask critical issues:

- `FOUND([])` hits may be successes saving DB queries.
- `NOT_FOUND` hits may be good optimizations, yet overly long TTLs cause false 404s after CREATE.
- Redis timeouts logged as misses **distort hit rates** and hide cache outages.
- Invalid JSON treated as empty can yield wrong responses while keeping hit rates looking healthy.

Recommended metrics:

| Metric | Meaning |
| --- | --- |
| `redis_cache_lookup_total{outcome="hit_found"}` | Hits containing valid non-empty business values |
| `redis_cache_lookup_total{outcome="hit_empty"}` | Hits with empty values/collections as defined by region |
| `redis_cache_lookup_total{outcome="hit_not_found"}` | Negative cache hits |
| `redis_cache_lookup_total{outcome="miss"}` | Redis lacked a valid entry |
| `redis_cache_lookup_total{outcome="unavailable"}` | Timeouts/connection/cluster failures after budget |
| `redis_cache_decode_failure_total` | Value present but failed decoding/validation |
| `cache_negative_write_total` | Negative entries written |
| `cache_negative_stale_detected_total` | Reconciliations finding `NOT_FOUND` when source is `FOUND` |
| `cache_load_total{result="found/empty/not_found/error"}` | Source loads categorized by business result |
| `cache_load_duration_seconds` p95/p99 | Source loading cost |
| `source_query_qps` | Source load after cache logic changes |
| `redis_evicted_keys` / memory | Keys dropped due to capacity |
| `commit_to_visible_lag` | Time after commit for users to see updates |

**Do not put raw keys, tenantId, or actorId into unbounded metric labels.** Group by cache region, status, and endpoint; use bounded top-K sampling only when investigating hot keys.

### Two rates to compute separately

\[
\text{CacheHitRate}
=\frac{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}}
{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}+M}
\]

This is the hit rate for reads with **definite outcomes** in a cache region. `UNAVAILABLE`/decode errors should be reported separately, never silently added to `M`.

\[
\text{NegativeHitShare}
=\frac{H_{\text{not-found}}}
{H_{\text{found}}+H_{\text{empty}}+H_{\text{not-found}}}
\]

A high negative-hit share may fit workloads checking missing IDs, or signal bot scans/namespace bugs. Combine with **freshness SLOs** and access patterns.

## 26. Common anti-patterns

### Anti-pattern A — overloading `null` with too many meanings

```java
ProductView find(String key) {
    try {
        return redisRead(key); // null means miss?
    } catch (Exception ex) {
        return null;           // null also means error?
    }
}
```

Callers cannot tell if `null` means **Redis miss, source not found, JSON null, or Redis unavailable**. Fix using explicit outcome types and domain states.

### Anti-pattern B — returning `[]` on Redis error

```text
GET cache -> timeout
catch -> return []
API returns 200 []
```

The system returned a **plausible-looking yet potentially false** business result. Unless the contract allows an explicitly flagged degraded empty response, fall back within limits or fail with an error.

### Anti-pattern C — `value.isBlank()` ⇒ miss

A product description of `""` or `" "` may be valid. Separate **raw presence** from **business validation**; do not use `isBlank()` for both.

### Anti-pattern D — treating empty lists as NOT_FOUND

A successful list query with zero elements normally returns `200 []`. Encoding it as `NOT_FOUND` can cause the API to wrongly return `404` and skew metrics.

### Anti-pattern E — sharing negative caches across tenants

One user not seeing data does not mean no user sees it. Partition scopes and check permissions.

### Anti-pattern F — caching DB errors as negative entries

A DB timeout does not confirm absence. Negative caching may only happen from **valid source results**.

### Anti-pattern G — overly long negative TTLs without invalidation

After CREATE, cached `NOT_FOUND` hides new data. Choose justified negative TTLs, invalidate after commit, and measure commit-to-visible lag.

### Anti-pattern H — using `EXISTS` after `GET` to "fix" all nulls

Adds a network round trip and still races. If the serializer loses the distinction, fix the **serialization/envelope contract**.

### Anti-pattern I — skipping caching empty values as "worthless"

A `FOUND([])` can represent a 200 ms query hit thousands of times per second. Skipping caching can cause stampedes.

### Anti-pattern J — forgetting Redis Cluster states

`MOVED`, `ASK`, timeouts, and serializer failures are not Redis nil. Use topology-aware clients and classify failures.

## 27. Correctness test matrix

| Scenario | Expected Outcome |
| --- | --- |
| Redis key never created | Cache MISS |
| Redis key contains `""` | Cache HIT_EMPTY or HIT_VALUE with empty string; do not hit DB for being "empty" |
| Redis key contains `" "` | Value exists; never auto-treated as miss |
| Redis key contains `"0"` | Value exists; 0 is valid data |
| Redis key contains `"false"` | Value exists, distinct from Redis nil |
| Redis key contains `"null"` | Key exists; JSON null decode must not silently turn into miss |
| Redis key contains `"[]"` | Key exists; valid empty list result |
| Redis key contains `"{}"` | Key exists; empty object differs from absent key |
| `STRLEN` returns 0 | Do not infer key existence |
| `HGET` empty field | Returns empty string, `HEXISTS` returns 1 |
| `HGET` non-existent field | Returns nil, `HEXISTS` returns 0 |
| `HGETALL` absent key | Empty result; does not convey business state alone |
| `PTTL` returns -2 | Key did not exist when checked |
| `PTTL` returns -1 | Key exists without TTL; investigate policy |
| Key expires right after `GET` | Read path handles per freshness/hard deadline |
| Redis connection timeout | UNAVAILABLE, not NOT_FOUND |
| `WRONGTYPE` | Schema error/bug, not empty result |
| JSON deserialization failure | Decode failure; must not impersonate business NOT_FOUND |
| Spring `@Cacheable` returns `null` | Verify actual cache-null policy |
| Spring `Optional.empty()` | Verify unwrapping/serializer and negative semantics |
| Redis negative cache after CREATE | Invalidate or TTL satisfies freshness SLO |
| Old loader fills NOT_FOUND after CREATE | Stale-fill guard or bounded stale contract |
| Caffeine L1 promotes nearly expired negative | Must not extend hard deadline |
| Two tenants share product ID | Never mix negative/positive caches |
| User permissions revoked | Authorization still runs before cache hit |
| Multiple JVMs miss negative hot key | Single-flight/backpressure protects source |
| Redis eviction before TTL | Cache miss, never auto-return 404 |
| MGET contains nil and empty | Adapter preserves positions and distinguishes each element |
| Redis Cluster CROSSSLOT/redirect | Never impersonate nil for keys |
| Valid cached value with old source revision | Freshness/version policy handles properly |

Include integration tests **reading real data via real Redis and serializers**, plus latch/barrier race tests. Unit tests merely mocking `redis.get` to return `null` do not prove JSON null paths, negative caching, or Redis Cluster work correctly.

## 28. Exercise: Catalog API with Empty Values, New Products, and Redis Outages

An API has:

```text
12 Spring Boot instances
Caffeine L1: TTL=10s
Redis L2: positive TTL=60s
PostgreSQL: authoritative source

Product p-10:
    Exists, description=""

Category query c-9:
    Succeeds, returns [] because no products exist yet

Product p-404:
    Does not exist at T=0
    Created at T=3s

Redis:
    Intermittent 200ms timeouts on some shards

Traffic:
    GET /products/p-404: 4,000 req/s
    GET /categories/c-9/products: 2,000 req/s

Requirements:
    Do not return false 404 beyond business freshness limit
    Do not turn Redis failures into NOT_FOUND
    Do not let negative misses overload PostgreSQL
```

### Questions

1. How does Redis `GET` on a non-existent key differ from `GET` on a key holding `""` in RESP2?
2. Is p-10's `""` description a cache miss? What is the risk if code uses `isBlank()`?
3. Should query c-9 returning `[]` be represented as `FOUND([])` or `NOT_FOUND`? Why?
4. When p-404 is absent from DB, how should the negative cache be stored? What should the TTL consider?
5. When p-404 is CREATED at T=3s, which keys besides `productById` must be invalidated?
6. If a reader received `NOT_FOUND` from DB before T=3s yet writes to Redis after the invalidation event, how do you handle it?
7. If Redis times out, why is `catch(Exception) { return null; }` dangerous?
8. If `StringRedisTemplate` reads the string `"null"`, what does Java receive before JSON deserialization?
9. With Spring `@Cacheable(unless="#result == null")`, do you automatically have finite-TTL negative caching?
10. Does `HGETALL` returning an empty map prove a hash key exists with zero fields?
11. If 4,000 requests/s ask for p-404 and DB load takes 100 ms, roughly how many requests arrive before one loader finishes?
12. If each of the 12 JVMs has local single-flight without cluster-wide coordination, up to how many loaders can still fire for one same-key miss wave?
13. If Redis L2 holds `NOT_FOUND` with 2 seconds TTL left, may Caffeine L1 cache that negative result for 10 fresh seconds?
14. Which metrics differentiate a negative-hit spike due to bots from degraded Redis availability?

### Suggested Guidance

**Raw Redis:** `GET missing` returns nil, `GET empty` returns a 0-length String; two distinct states. `STRLEN=0` cannot tell them apart. JSON `[]`, `{}`, and `null` are present texts/values in Redis when stored as Strings.

**Business domain:** p-10 is `FOUND` with empty description, c-9 is `FOUND([])`, p-404 can be short-TTL `NOT_FOUND` once source confirms. CREATING p-404 invalidates the negative entry, derived lists, and L1 copies. Never turn timeouts into negative values.

**Source load:** at 4,000 req/s and 100 ms, roughly:

\[
4.000\times0{,}1=400\text{ requests}
\]

arrive before one load finishes. Local single-flight across 12 JVMs can drop this to roughly **12 loads** in an ideal wave, yet does not guarantee one load cluster-wide; Redis L2/shared markers or distributed coalescing can reduce it further if needed.

**Two-tier TTL:** when `NOT_FOUND` in L2 has 2 seconds remaining, L1 must not reset hard freshness to 10 seconds. Keep `hardExpiresAt` from the source/negative confirmation.

**Metrics:** hit_found/hit_empty/hit_not_found, miss, unavailable, decode errors, source QPS, negative stale, cache eviction, p95/p99, commit-to-visible; all observed by region and workload with bounded label cardinality.

### Implementation Checklist

- [ ] Distinguish Redis nil from 0-byte empty string per client protocol.
- [ ] Distinguish `FOUND("")`, `FOUND([])`, `NOT_FOUND`, and `MISS`.
- [ ] Do not use `STRLEN=0` or truthiness to check for misses.
- [ ] Do not confuse JSON `null` with Redis nil after serialization.
- [ ] Non-existent hash fields differ from empty-valued fields; understand `HGETALL` limits.
- [ ] Use versioned/schema envelopes and consistent serializers when multiple states are needed.
- [ ] Test Spring null caching/`Optional.empty` against a real cache manager.
- [ ] Justify short negative cache TTLs and invalidate after CREATE/DELETE.
- [ ] Include stale-fill protection if freshness SLO requires it.
- [ ] Include tenant and output-affecting dimensions in cache keys.
- [ ] Ensure authorization is never bypassed on cache hits.
- [ ] Never turn Redis unavailable/WRONGTYPE/decode failures into `NOT_FOUND`.
- [ ] Provide single-flight/backpressure for negative hot keys.
- [ ] Ensure L1 never extends hard deadlines of empty/negative values fetched from L2.
- [ ] Track hit_empty, hit_not_found, miss, unavailable, and source QPS separately.
- [ ] Test missing/empty/JSON-null keys, Redis outages, CREATE races, and multi-instance behavior.

## Conclusion

**Absent in Redis, present with an empty value, and non-existent in the business domain are three different concepts.** `GET` on a missing key returns nil, whereas `GET` on a key holding `""` returns a 0-length value; `[]`, `{}`, `"null"`, `0`, and `false` can all be valid data. Redis only reports **storage state**. Whether an object truly exists in the database, a query succeeded with empty results, or a user lacks access must be decided at the business layer.

A reliable cache design keeps **HIT_FOUND, HIT_EMPTY, HIT_NOT_FOUND, MISS, UNAVAILABLE** distinct; uses well-contracted envelopes/serializers, proper negative TTLs/invalidation, tenant-scoped keys, and mandatory authorization checks. Across multiple JVMs or Redis L2/Caffeine L1, preserve hard deadlines, block stale fills when needed, and shield sources with single-flight/backpressure. Evaluate using **source load, p95/p99, hit/miss/negative-hit rates, Redis errors, and change-visibility lag**, rather than treating every `null` or empty string as the same answer.
