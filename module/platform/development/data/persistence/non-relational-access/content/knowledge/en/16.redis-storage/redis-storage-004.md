# Grouping Data in One Key vs. Splitting Across Multiple Keys

## 1. Design Problem: A Java Object Does Not Necessarily Equal One Redis Key

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications work with document stores (MongoDB), key-value stores (Redis), wide-column stores (Cassandra), and graph stores (Neo4j). This lesson belongs to the **Redis Storage** chapter: choosing how to lay out data between **one key holding multiple fields/elements** and **multiple independent keys** to satisfy access patterns, updates, TTL, performance, and scalability.

Suppose a system has a user profile:

```json
{
  "userId": "u-42",
  "displayName": "An",
  "email": "an@example.test",
  "locale": "vi-VN",
  "avatarUrl": "/avatars/u-42.png",
  "lastSeenAt": "2026-11-29T10:00:00Z"
}
```

There are at least three ways to store it:

**Option A — One String key holding JSON:**

```text
SET user:u-42 '{"displayName":"An","email":"an@example.test",...}'
```

**Option B — One Hash key holding multiple fields:**

```text
HSET user:u-42 displayName "An" email "an@example.test" locale "vi-VN"
HSET user:u-42 avatarUrl "/avatars/u-42.png" lastSeenAt "2026-11-29T10:00:00Z"
```

**Option C — Multiple keys, one attribute or attribute group per key:**

```text
SET user:u-42:displayName "An"
SET user:u-42:email "an@example.test"
SET user:u-42:lastSeenAt "2026-11-29T10:00:00Z"
```

All three approaches can read the data, yet their **semantics differ completely**: Redis call counts, TTL, atomic operations, key distribution in Redis Cluster, memory overhead, per-field update capability, and risk of observing inconsistent state.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Determine the unit of data to group under one key using **access patterns** and business invariants.
2. Compare Redis String, Hash, Set, List, Sorted Set, and JSON modules in how they organize grouped data.
3. Decide how to partition keys based on **TTL, lifecycle, concurrent updates, memory, and cardinality**.
4. Understand that **same key**, **same Redis hash slot**, and **same transaction** are three distinct concepts.
5. Design key naming, secondary indexes, cache invalidation, and desynchronization protections.
6. Implement with Redis CLI, Spring Data Redis in Java, test, and optimize.

## 2. Redis's Actual Unit of Design

Redis stores **keys** and one value of a corresponding Redis data type. The value can be a String, Hash, List, Set, Sorted Set, Stream, or an extended type supported by a module. One Hash key holds many fields; one Sorted Set key holds many members. That differs from having many independent keys.

| Concept | Example | Scope |
|---|---|---|
| **Redis key** | `user:u-42` | Name identifying a single Redis value |
| **Field in a Hash** | `displayName` | Component inside **one Hash key** |
| **Member in a Set/ZSET** | `product:p-7` | Element inside one Set/ZSET key |
| **Multiple keys by prefix** | `user:u-42:*` | Multiple independent Redis values; prefixes do not create transactions |
| **Redis Cluster hash slot** | Keys sharing a hash tag like `{u-42}` | Logical partitioning location of **multiple keys** on a cluster |
| **Document in MongoDB** | `{_id, name, ...}` | Document unit of another model; does not automatically correspond to one Redis key |

For example, `user:u-42` is a Hash containing 5 fields, yet at the Redis level it is still **one key**. `user:u-42:email` and `user:u-42:locale` are **two keys**, each with its own TTL, key metadata, creation/deletion, and slot routing.

**One key does not mean one field**; "grouping into one key" does not necessarily mean serializing the whole object into a JSON String. A Redis Hash or collection structure can allow partial operations while remaining a single key.

## 3. Five Questions That Decide Grouping vs. Splitting

Before writing `RedisTemplate` or `StringRedisTemplate`, map out the actual operations:

1. **Read together?** Does the API fetch the whole profile, or do most requests only need `displayName`?
2. **Write together?** Must fields change atomically under one decision, or is `lastSeenAt` written hundreds of times per minute while email rarely changes?
3. **Expire together?** Do sessions and OTPs have very different TTLs? Must the key remain when one field expires?
4. **Scale and contention?** Does the key have a few fixed fields or millions of members, turning into a hotspot under concurrent client writes?
5. **Distribution and querying?** Is Redis standalone or Cluster? Do you need atomic multi-key operations, or queries by email/score/relationships?

| Signal | Favors **One Key** | Favors **Multiple Keys** |
|---|---|---|
| Read together | Most requests need multiple fields at once | Each request only needs a distinct subset |
| Lifecycle | Same TTL and deleted as one object | Different TTLs, access permissions, or deletion times |
| Updates | Want atomic combined/conditional ops on one Hash or value | Independent update groups not needing the same transaction |
| Cardinality | Reasonably bounded field/member count | Unbounded data growth requiring bucketing/partitioning |
| Cluster | Want single-key operations easily confined to one slot | Want to spread load across multiple slots/nodes |
| Security | All fields share the same access scope | Sensitive data requires separate permissions and TTL |
| Cost | Can leverage compact representations and less key metadata | Can avoid reading/writing unnecessarily huge payloads |

Do not turn this table into a rigid law: a single-key Redis Hash supports reading individual fields via `HGET`, so **needing to read one field does not require one key per field**. Conversely, multiple keys in the same slot can still be operated on atomically via an appropriate script, without forcing everything into one Hash.

## 4. One Key as JSON String, Hash, or Collections?

### 4.1. JSON String: Good for Small, Relatively Immutable Snapshot Caches

```text
SET product:p-42:summary '{"id":"p-42","name":"Tai nghe","price":125000}'
GET product:p-42:summary
EXPIRE product:p-42:summary 600
```

Pros:

- One `GET` returns the full snapshot, convenient when the API always needs the whole object.
- The payload can be rebuilt from an authoritative system like MongoDB, reducing per-field sync logic.
- A single `SET key value EX seconds` sets both the value and the key's TTL.

Trade-offs:

- Redis String does not natively support updating a single JSON field with `HSET`; applications usually read–parse–modify–serialize–rewrite the entire value, risking **lost updates** if multiple writers act concurrently.
- If the JSON is very large and only one attribute is needed, every `GET` still transfers the whole payload over the network.
- Querying by a field inside a JSON String has no automatic secondary index.

RedisJSON/Redis Stack (if installed and supported) provides path-based commands such as `JSON.GET`/`JSON.SET`, though **that is not an equivalent feature in every vanilla Redis deployment**. Never design around a module that is not present.

### 4.2. Hash: One Key, Multiple Updatable Fields

```text
HSET user:u-42 displayName "An" locale "vi-VN" avatarUrl "/avatars/u-42.png"
HGET user:u-42 displayName
HMGET user:u-42 displayName locale
HGETALL user:u-42
HDEL user:u-42 avatarUrl
EXPIRE user:u-42 3600
```

Pros:

- Fetch one or a few fields via `HGET`/`HMGET`, avoiding sending the entire Hash unnecessarily.
- A single `HSET` can update multiple fields of the same key without exposing half-finished state to other commands.
- Suits aggregates with a relatively stable field count and shared lifecycle.
- Small Hashes can use memory-optimized encodings depending on Redis version and configuration.

Limitations:

- `HGETALL` returns **every field**; on large Hashes it causes high payload/CPU/network cost and should not be called by default on keys with unbounded cardinality.
- **Key-level** TTL applies to the whole Hash. Newer Redis versions support Hash field-level expiration, yet **capabilities, commands, and semantics depend on version**; do not assume `EXPIRE hashKey` expires a single field. To stay compatible with Redis deployments lacking field TTL, use separate keys or custom field cleanup.
- Hash fields have no built-in secondary indexes, uniqueness, or schema validation; the application must validate formats and manage secondary indexes.

### 4.3. Set, Sorted Set, and List: Grouping Elements by Access Pattern

Example Set key for a user's granted roles:

```text
SADD user:u-42:roles "READER" "EDITOR"
SISMEMBER user:u-42:roles "EDITOR"
SMEMBERS user:u-42:roles
```

Sorted Set for a score leaderboard:

```text
ZADD leaderboard:season-2026 1200 "u-42" 980 "u-51"
ZREVRANGE leaderboard:season-2026 0 9 WITHSCORES
ZSCORE leaderboard:season-2026 "u-42"
```

List for a sequence of elements in a suitable model:

```text
LPUSH user:u-42:recent-products "p-7" "p-9"
LRANGE user:u-42:recent-products 0 19
LTRIM user:u-42:recent-products 0 99
```

**Group by operation**: a bounded list of 100 recent products fits a capped List/ZSET far better than 100 keys storing each slot. Yet a single ZSET holding **all activity of millions of users** can create a hot key and unstable operation latencies. Growth must be evaluated.

### 4.4. Choosing a Structure by Data Characteristics

| Requirement | Commonly Considered Structure |
|---|---|
| Cache entire small object, invalidate as a whole | String containing JSON or standardized binary encoding |
| Read/update individual fields of an entity | Hash |
| Check member presence without ordering | Set |
| Rank by score or timestamp | Sorted Set |
| Ordered list with push/pop and managed size | List |
| Event stream with consumer groups | Redis Stream, with retention policy and delivery handling |
| Many objects requiring complex conditional queries | Consider a dedicated read model or MongoDB/Elasticsearch/... per problem |

Redis does not automatically act as a document query engine when data lives in plain Strings or Hashes. Do not add dozens of secondary keys/indexes solely to mimic MongoDB queries when the system actually needs a document store.

## 5. One Hash for Profile, Separate Keys for Data with Different Lifetimes

A commonly reasonable Redis model:

```text
user:{u-42}:profile       -> Hash(displayName, locale, avatarUrl)
user:{u-42}:presence      -> String(online / lastSeen), short TTL
user:{u-42}:roles         -> Set(READER, EDITOR), cache-driven TTL
user:{u-42}:session:s-1   -> String(session state), session TTL
user:{u-42}:session:s-2   -> String(session state), session TTL
```

Why?

- `profile` changes infrequently and is typically read as a group of fields.
- `presence` updates frequently and can expire after a few dozen seconds.
- `roles` have their own cache/invalidation policy; actual permissions must be verified against the authoritative source and security design.
- Each `session` has **its own expiration and revocation actions**; packing all sessions into one key with a shared TTL easily lets one active session keep others alive.

The `{u-42}` hash tag puts a user's keys onto the **same Redis Cluster hash slot**. This is an intentional choice when multi-key scripts scoped to a user are needed, **not a rule to apply blindly to every system**. For an extremely hot user, putting all their keys on one slot concentrates load on a single shard.

### 5.1. "One User" Does Not Mean "One TTL"

If the profile cache should live 12 hours while presence should live only 30 seconds, storing both in one Hash and calling `EXPIRE profile 30` deletes the profile too. Setting 12 hours keeps presence appearing online far too long if code only checks whether the field exists.

Options:

1. **Split into two keys** with independent TTLs—simple, explicit, and easy to observe.
2. **Store timestamps and check logical expiration** per field in the same Hash—requires field cleanup/stale handling, since key TTL will not remove individual fields.
3. **Use Hash-field expiration** when the Redis deployment supports it—verify commands, versions, backup/replication behavior, and Java client/serializer compatibility.

If the requirement is "when presence expires, profile remains," splitting keys is usually easier to reason about and operate.

## 6. Shopping Cart Example: One Hash or Many Keys per Item?

Suppose a cart holds `cartId = c-77`, with each product having a quantity. Required operations: view the full cart, increment/decrement quantity of one SKU, remove one SKU, and expire the entire cart after 30 minutes of inactivity.

### 6.1. Option A: One Hash Key for Product Quantities

```text
HSET cart:c-77:items p-101 2 p-102 1
HGET cart:c-77:items p-101
HINCRBY cart:c-77:items p-101 1
HDEL cart:c-77:items p-102
HGETALL cart:c-77:items
EXPIRE cart:c-77:items 1800
```

Suitable because:

- The cart is a **lifecycle unit**: it can expire together.
- Updating one SKU's quantity can use `HINCRBY`, without rewriting the entire cart's JSON.
- Reading the whole cart via one `HGETALL` is convenient when SKU count is **bounded** (e.g., no more than 100 distinct items).
- Deleting the cart only takes `DEL cart:c-77:items`, without hunting/deleting hundreds of keys.

However, `HINCRBY` **does not automatically reject negative quantities or purchase-limit violations**. To enforce invariants, use an appropriate script/transaction or move inventory checks to an authoritative source. Moreover, a cart shared across thousands of concurrent writers can cause contention on the same key.

### 6.2. Option B: One Key per SKU

```text
SET cart:c-77:item:p-101 2 EX 1800
SET cart:c-77:item:p-102 1 EX 1800
INCR cart:c-77:item:p-101
```

Pros: each product quantity is an independent key, allowing distinct TTLs and slot distribution across Redis Cluster. Yet problems arise:

- There is no default way to "fetch the entire cart" with just `GET cart:c-77`. You must **obtain the SKU list** from elsewhere or maintain an index.
- Per-item TTLs can drift; the cart retains some items even after the user goes inactive.
- Deleting the entire cart requires knowing all keys or scanning by prefix; running `KEYS cart:c-77:*` in production can block and behave poorly on Cluster.
- Adding a Set index `cart:c-77:sku-index` means every SKU addition/removal must **sync both the index and the item key**, opening an inconsistency window if written separately.
- Multi-key metadata generally consumes more memory than a small Hash, though exact overhead depends on version/config.

**Conclusion for this example:** if carts are small, share one TTL, and are usually read as a whole, **one Hash** is a good starting point. If each item is an entity with an independent lifecycle, large payload, or needs explicit write partitioning, splitting keys may fit—provided full-cart querying is designed too.

### 6.3. Should Cart Metadata Live in the Same Key?

You could store `updatedAt` alongside SKU fields in one Hash:

```text
HSET cart:c-77:items p-101 2 _updatedAt 1764410400
```

This forces parsers to distinguish "SKU fields" from "metadata fields." A cleaner separation:

```text
cart:{c-77}:items    -> Hash(p-101=2, p-102=1)
cart:{c-77}:meta     -> Hash(ownerId=u-42, updatedAt=...)
```

If all data always changes atomically and shares the same TTL, grouping them into one Hash with a clear schema can make sense too. If metadata has a different lifecycle/access scope than items, **two keys** allow independent control. Key names should describe structure and semantics, not just mirror Java class names.

## 7. Atomicity: One Key Does Not Protect Every Invariant

Redis executes commands sequentially on the server, and a single command on one Hash carries that command's atomic semantics. However, a sequence of **multiple Redis commands** sent by a Java application is not automatically a transaction.

For example:

```text
HGET cart:c-77:items p-101  -> 2
Java computes quantity = 3
HSET cart:c-77:items p-101 3
```

Two clients both reading 2 and writing 3 can cause a **lost update**. Therefore, when simply incrementing quantity, use:

```text
HINCRBY cart:c-77:items p-101 1
```

This command atomically increments a Hash field on the key, yet it is not a business check like "do not exceed 5" or "increment only if stock remains."

### 7.1. Check-and-Update via Lua Script

Suppose a cart allows at most 5 units per SKU. A script executing on **one Hash key**:

```lua
-- KEYS[1] = cart:{c-77}:items
-- ARGV[1] = SKU, ARGV[2] = quantity to add
-- ARGV[3] = validated per-SKU limit
local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = tonumber(raw) or 0
local delta = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])

if not delta or delta <= 0 or delta % 1 ~= 0 then
  return {err = 'INVALID_DELTA'}
end
if not maximum or maximum < 1 or maximum % 1 ~= 0 then
  return {err = 'INVALID_LIMIT'}
end
if current < 0 or current + delta > maximum then
  return {err = 'LIMIT_EXCEEDED'}
end
return redis.call('HINCRBY', KEYS[1], ARGV[1], delta)
```

This script illustrates **check-and-update** without other client commands interleaving. For production, validate stored field types, integer bounds, numeric precision in Lua, key types, and runtime errors. Redis Lua scripts execute atomically on the server yet **do not automatically roll back prior changes before a runtime error** like SQL transactions. Validate before writing and avoid overly long scripts.

### 7.2. Multiple Keys Have No Default Atomicity

Suppose placing an order requires:

```text
DECR stock:p-42
SADD reservations:u-42 order-100
```

If the first command succeeds and the second fails, state becomes inconsistent. You can use Redis scripts or transactions under supported conditions, yet **Redis Cluster requires related keys to reside on the same hash slot** for many multi-key operations and scripts.

If the authoritative inventory store is actually MongoDB, a Redis script **cannot create a transaction spanning MongoDB and Redis**. Instead, perform the conditional update in MongoDB and emit an outbox event to update the Redis cache; the cache may lag, yet order validity must never be decided solely from cached numbers.

### 7.3. WATCH/MULTI/EXEC vs. a Single Hash Update

Redis allows `WATCH` on keys followed by `MULTI/EXEC` for optimistic transactions. If a watched key changes before `EXEC`, the transaction is aborted. This helps when scripts are unsuitable or client-side computation is needed first, though:

- `WATCH` is bound to the **same connection**, requiring care with Java connection pools.
- You must inspect `EXEC` results and implement bounded retries/backoff.
- There is no SQL-style rollback if an inner command raises a runtime error after prior commands executed.
- Grouping into one Hash can simplify certain operations without transferring ownership of business invariants.

## 8. TTL: Lifecycle Boundaries Matter More Than Class Boundaries

Redis applies TTL per key; how you group data determines the **unit that can expire**.

| Data | Illustrative TTL | Considerations |
|---|---:|---|
| Profile cache | 12 hours | Single Hash/String key per user |
| Presence heartbeat | 30 seconds | Separate key, refreshed by heartbeat |
| OTP | 5 minutes | Separate key per purpose/challenge, not shared with profile |
| Session | 30 minutes idle | Key per session ID, with revocation mechanism |
| Shopping cart | 30 minutes idle | Hash per cart, refresh TTL per policy |
| Catalog price cache | 5 minutes | Key per product/view |
| Idempotency receipt | Per business retry window | Separate key/ledger, never share TTL with cache |

These are **illustrative** TTLs, not Redis defaults or fixed recommendations. Security-sensitive values (OTPs, sessions, permissions) must be chosen according to threat models, compliance requirements, and sources of truth.

### 8.1. Basic TTL Commands

```text
SET user:u-42:presence online EX 30
TTL user:u-42:presence
EXPIRE cart:c-77:items 1800
PTTL cart:c-77:items
PERSIST cart:c-77:items
```

`TTL` returns remaining expiration time in seconds (or special values when missing/no TTL). `PTTL` measures in milliseconds. `PERSIST` **removes the TTL**, keeping the key from auto-expiring; be very cautious with sensitive data like sessions/OTPs.

An easy mistake: on a String key, plain `SET` **overwrites the value and drops the old TTL** unless an appropriate TTL option/`KEEPTTL` is used. Meanwhile, updating a field with `HSET` on a Hash that already has a TTL normally **does not extend the key's TTL**. Thus:

```text
SET presence:u-42 online EX 30
SET presence:u-42 online      # Does not preserve prior TTL.

HSET cart:c-77:items p-101 2
EXPIRE cart:c-77:items 1800
HINCRBY cart:c-77:items p-101 1 # Does not reset TTL back to 1800.
```

To achieve **sliding expiration** on a cart, add logic to refresh the TTL upon valid activity. If "update cart and refresh TTL" must be one atomic decision, combine them in a Lua script/transaction on the same key per policy.

### 8.2. Do Not Share a TTL When One Field Refreshes Continuously

For example, `lastSeenAt` changes every 10 seconds while a profile cache should expire after 1 hour. If every presence update runs `EXPIRE user:profile 3600`, the profile is kept alive indefinitely just because the user is online. That can obstruct **invalidation** when source data changes.

Splitting presence into its own key avoids conflating the **freshness** of a volatile field with the **cache lifetime** of relatively stable data.

### 8.3. Hash Field TTL Can Help but Does Not Replace Lifecycle Design

Some modern Redis versions support per-field Hash expiration with dedicated commands. Before adopting it, verify:

- Redis versions across the entire cluster and managed environment.
- Whether your driver/Lettuce/Jedis and Spring Data Redis version support those commands.
- How reads, scans, persistence/replication, and field mutations are handled.
- Whether the key still exists once its last field expires under actual semantics.

If the application must run across varied Redis versions, **splitting keys with independent TTLs remains the simplest portable solution**. Field TTL does not create cross-key transactions or solve overly hot keys.

## 9. Redis Cluster: Same Slot Does Not Mean One Key

Redis Cluster distributes keys into **hash slots**. Different keys can reside in different slots, so certain multi-key commands, Lua scripts, or transactions may be rejected with `CROSSSLOT` if keys are not in the same slot.

Example key names:

```text
user:u-42:profile
user:u-42:roles
user:u-42:presence
```

They share a prefix yet **have no guarantee of sharing a slot**. To intentionally place them in the same slot, use a **hash tag**:

```text
user:{u-42}:profile
user:{u-42}:roles
user:{u-42}:presence
```

Redis Cluster computes the slot from the substring inside valid curly braces (`u-42` here), placing these keys in the same slot. However:

1. They are still **three keys**; TTL/memory/key metadata remain independent.
2. Same slot does not turn three separate commands into a transaction; scripts/`MULTI` are still required when atomicity is needed.
3. All keys of a hot user can concentrate load on one shard, causing a **hot slot/hot key**.
4. Using a **tenant-wide** hash tag like `{tenant-7}` puts every key of that tenant into one slot, potentially defeating load distribution.

### 9.1. Choose Hash Tags by Operation Boundary

Typically pick a hash tag at the **smallest aggregate requiring multi-key atomicity**, such as `{cart-77}` instead of `{tenant-7}`, if carts are operated on independently. Keys that never need joint operations do not need to share a slot just because they share an owner.

When hitting `CROSSSLOT`, do not blindly fix it by moving the entire system under one fixed hash tag; that trades a correctness error for a scalability failure. Analyze whether multi-key atomicity is truly needed and revisit data boundaries.

### 9.2. One Large Key Cannot "Auto-Split" Across Multiple Shards

A huge Hash/ZSET/Stream is still **one key** belonging to one hash slot. Redis Cluster does not automatically split fields/members of a single key across multiple nodes. To spread load, you may need explicit **bucketing**:

```text
feed:tenant-7:2026-11-29:bucket-0
feed:tenant-7:2026-11-29:bucket-1
feed:tenant-7:2026-11-29:bucket-2
```

Bucketing by date, user, entity hash, or business segment should be chosen based on query patterns and load uniformity. Once split, a query like "top 20 across the whole tenant" may need to **merge data from multiple buckets** and manage pagination cursors; complexity does not vanish, it shifts to the read path.

## 10. Memory and Network: Both Key Count and Value Size Matter

Two layouts for storing 10,000 fields:

```text
Option A:
  1 Hash key, 10,000 small fields

Option B:
  10,000 String keys, each holding one small value
```

Option B typically incurs more **key metadata, key names, and TTL metadata**. Option A can leverage compact encodings for small Hashes, though past certain field thresholds the internal representation/cost changes and fetching the whole Hash becomes expensive. **There is no universal formula "1 Hash always uses X% less RAM than 10,000 keys"** across all versions and value distributions.

### 10.1. Operations Have Different Costs

| Command | Meaning | Performance Note |
|---|---|---|
| `GET key` | Read full String value | Network cost scales with payload size |
| `HGET key field` | Fetch one Hash field | Avoids sending the whole Hash |
| `HMGET key f1 f2 ...` | Fetch selected fields | Cost scales with requested field count |
| `HGETALL key` | Fetch all fields/values | Cost scales with Hash size; avoid on unbounded keys |
| `HSCAN key cursor ...` | Traverse Hash by cursor | Not a snapshot; can duplicate/miss during mutations |
| `SMEMBERS key` | Fetch all Set members | Avoid on huge Sets in unbounded requests |
| `SSCAN`/`ZSCAN` | Traverse Set/ZSET gradually | Suits incremental traversal, not snapshots |
| `ZREVRANGE key 0 19` | Fetch top by rank | Measure when ZSET is hot/large and members update |
| `DEL key` | Delete key | Deleting huge values can incur memory-freeing overhead |
| `UNLINK key` | Request asynchronous memory reclamation when appropriate | Can reduce blocking when deleting large values |

Command choice must consider **average and tail latency**, key sizes, returned field counts, network RTT, and concurrent load. A small Hash with `HMGET` is often nicer than a series of `GET` calls, whereas if data must spread across nodes, splitting keys can help scale.

### 10.2. Pipelining: Reduces RTT Without Creating Transactions

For multiple keys:

```text
GET product:p-1
GET product:p-2
GET product:p-3
```

A Java client can pipeline commands or use `MGET` where keys fall within supported scope. This reduces network round-trips, yet **does not create a consistent snapshot** across multiple keys under concurrent updates. In Redis Cluster, multi-key commands also face slot/routing constraints, and libraries may split independent commands with semantics you should verify.

**Grouping data into one key** can reduce RTT and key overhead; **splitting into multiple keys** can improve load distribution, TTL management, and independent updates. Measure server CPU, bytes transferred, memory, RTT, and p95/p99.

## 11. Key Naming and Aggregate Boundaries in Java Applications

A Redis key is not merely a naming detail: key structure affects operations, TTL, Cluster partitioning, scan/cleanup ability, and observability. Adopt a versioned convention:

```text
<system>:<environment>:<domain>:<entity-id>:<purpose>:<schema-version>
```

Examples:

```text
shop:prod:user:u-42:profile:v2
shop:prod:user:u-42:presence:v1
shop:prod:cart:{c-77}:items:v1
shop:prod:cart:{c-77}:meta:v1
shop:prod:product:p-42:summary:v2
```

**Note:** a key string with colons does not automatically create hierarchy, enforce folder quotas, or isolate namespaces inside Redis. It is just a byte string interpreted by client and server per contract. Curly braces in Redis Cluster keys carry **hash tag meaning**, so use them intentionally rather than letting them appear randomly from user data.

### 11.1. Good Key Naming Avoids Several Classes of Conflict

| Rule | Benefit |
|---|---|
| Prefix by system and environment | Avoid mixing local, staging, and production keys on shared infrastructure |
| Include domain and normalized ID | Easy to identify owner and data scope |
| Include clear `purpose` | `profile`, `presence`, and `roles` have different lifecycles |
| Include schema version when needed | Supports controlled migrations/rollouts |
| Exclude emails, tokens, or passwords | Reduces sensitive data leaks via key listings/logs/metrics |
| Use hash tags deliberately | Supports multi-key co-location or avoids hotspots |
| Bound key length | Caps memory overhead and abusive inputs |

If keys are built from client-supplied IDs, validate/encode them to prevent collisions. For instance, concatenating `tenant:resourceId` when an ID can contain `:` lets distinct input pairs produce the same key name unless boundaries are encoded. Use a centralized formatter, normalized IDs, or a stable hash of the structured tuple.

### 11.2. Never Use Redis Keys as an Authorization Source

The existence of `user:u-42:profile` does not prove the current request has permission to read u-42's profile. Redis does not automatically check tenant/field-level business permissions inside a Hash. Application services must enforce authorization before choosing keys, apply ACLs/network policies to Redis, and never let HTTP clients send arbitrary raw keys directly.

For data like sessions/OTPs, consider avoiding storing plaintext secrets in Redis or logs. If access permissions are cached inside the same Hash as the profile, permission TTL and invalidation can drift from the profile; separating purposes can be safer.

## 12. Spring Data Redis: One Hash + Separately TTL'd Keys Pattern

A Spring Boot/Java application can use `StringRedisTemplate` to demonstrate String and Hash clearly. The examples below assume Redis connections are configured and use **the exact same serialization rules** across all operations on those keys.

### 12.1. Writing/Reading a Profile Hash

```java
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class UserProfileCache {
    private final StringRedisTemplate redis;

    UserProfileCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void putProfile(String userId, String displayName,
                    String locale, String avatarUrl) {
        String key = "user:" + userId + ":profile";
        redis.opsForHash().putAll(key, Map.of(
            "displayName", displayName,
            "locale", locale,
            "avatarUrl", avatarUrl));
    }

    String readDisplayName(String userId) {
        String key = "user:" + userId + ":profile";
        Object value = redis.opsForHash().get(key, "displayName");
        return value == null ? null : value.toString();
    }

    List<Object> readNameAndLocale(String userId) {
        String key = "user:" + userId + ":profile";
        return redis.opsForHash().multiGet(
            key, List.of("displayName", "locale"));
    }
}
```

Notes on the example:

- `putAll` corresponds to a multi-field `HSET` on **one key**.
- `readDisplayName` corresponds to `HGET`, avoiding loading avatar/email.
- `multiGet` corresponds to `HMGET`, which can return `null` for missing fields.
- Using `StringRedisTemplate` means keys and hash fields/values are strings under its serializer; never unexpectedly store binary Java serialization into the same key and expect string reads to work.
- This illustrative code **does not yet validate userId/authorization** and does not set a TTL. Production code needs a key-naming service that prevents colliding inputs.

Do not place a profile Hash alongside keys that differ only by another repository's serializer. When a Java app has multiple `RedisTemplate` beans, verify the serializer for keys, hash keys, hash values, and values; reading with the wrong serializer can make existing data look missing.

### 12.2. Separating Keys with Different TTLs

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class UserPresenceCache {
    private final StringRedisTemplate redis;

    UserPresenceCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void heartbeat(String userId) {
        String key = "user:" + userId + ":presence";
        redis.opsForValue().set(
            key, "online", Duration.ofSeconds(30));
    }

    boolean isOnline(String userId) {
        String key = "user:" + userId + ":presence";
        return "online".equals(redis.opsForValue().get(key));
    }
}
```

This is an **ephemeral presence cache**, not an identity verification mechanism. Redis failures or network partitions can make the key unreadable; the API should distinguish **unknown** from offline when accuracy matters, rather than treating every exception as offline.

If periodic heartbeats keep the key alive while the user is active, that is intentional TTL behavior for presence without extending profile TTL.

### 12.3. Shopping Cart with Hash and TTL

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class CartCache {
    private final StringRedisTemplate redis;

    CartCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void initialize(String cartId, String sku, int quantity) {
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        String key = "cart:" + cartId + ":items";
        redis.opsForHash().put(key, sku, Integer.toString(quantity));
        redis.expire(key, Duration.ofMinutes(30));
    }

    Map<Object, Object> readItems(String cartId) {
        return redis.opsForHash().entries(
            "cart:" + cartId + ":items");
    }
}
```

The `HSET` and `EXPIRE` calls in `initialize` are **two independent commands**. If the process crashes between them, the key may be created without a TTL. For data that must receive a TTL **upon creation**, use an appropriate script/transaction or a data type/command supporting TTL within the same operation.

Also, `entries` reads the entire Hash and should only be used when SKU count is bounded. If clients update quantities concurrently, prefer `HINCRBY` or a guarded script over read–modify–write.

### 12.4. Lua Script from Spring Data Redis

Example invoking the script from section 7 on a single Hash key:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class CartQuantityWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> incrementScript;

    CartQuantityWriter(StringRedisTemplate redis) {
        this.redis = redis;
        String lua = """
            local raw = redis.call('HGET', KEYS[1], ARGV[1])
            local current = tonumber(raw) or 0
            local delta = tonumber(ARGV[2])
            local maximum = tonumber(ARGV[3])
            if not delta or delta <= 0 or delta % 1 ~= 0 then
              return -1
            end
            if not maximum or maximum < 1
                or current < 0 or current + delta > maximum then
              return -2
            end
            return redis.call('HINCRBY', KEYS[1], ARGV[1], delta)
            """;
        this.incrementScript = new DefaultRedisScript<>(lua, Long.class);
    }

    long add(String cartId, String sku, int delta, int maximum) {
        if (delta <= 0 || maximum <= 0 || delta > maximum) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        String key = "cart:{" + cartId + "}:items";
        Long result = redis.execute(incrementScript,
            List.of(key), sku, Integer.toString(delta),
            Integer.toString(maximum));
        if (result == null) {
            throw new IllegalStateException("No Redis result");
        }
        if (result < 0) {
            throw new IllegalStateException("Cart quantity rejected");
        }
        return result;
    }
}
```

This is an **illustrative pattern** using integer error codes `-1/-2`; production code should map them to distinct domain errors. Verify that raw fields are valid integers, cap values well within Redis integer limits, validate userId/cartId, and **never blindly retry when the script outcome is unknown**. If a request times out after incrementing successfully, re-running the script can increment a second time. When an operation must be idempotent, include an operation ID and deduplication inside the same verifiable atomic scope.

Also, creating a Hash key via `HSET` inside the script **does not automatically set a TTL**; any sliding TTL logic must be added to the script itself if required and tested.

## 13. Secondary Indexes: Splitting Keys Often Increases Synchronization Problems

Key-value Redis does not natively support finding users by email like a MongoDB indexed query. If profiles are stored as:

```text
user:u-42:profile -> Hash(email=an@example.test, ...)
```

and the API needs "find user by email," the application can maintain a secondary index:

```text
SET lookup:email:an@example.test u-42
HGET user:u-42:profile email
```

These are **two keys**. If the email changes, both the profile and the lookup must be updated, and the old email index deleted. Possible failures:

- Profile stores the new email while the old lookup still points to the user.
- New lookup is created while the profile update fails.
- Two users simultaneously claim the same email and plain `SET` overwrites one with the other.
- Lookup key TTL expires before the profile; email lookup misses an existing user.
- Sensitive email data is exposed in **key names** or logs/metrics.

If email uniqueness is a **critical invariant**, consider letting a datastore with proper uniqueness constraints (such as a MongoDB unique index) be the **authoritative source**, while the Redis lookup is a cache/read model rebuilt or invalidated via events.

### 13.1. Splitting an Index Does Not Create Multi-Key Transactions Automatically

If Redis itself is the authoritative source, you can evaluate `SET ... NX` for a lookup, `WATCH`/Lua scripts, and co-located hash-slot keys to check and update multiple keys conditionally. However, a tenant-wide index keyed by email may not share a slot with a user-keyed profile, while forcing every index into one slot creates a **hotspot and bottleneck**.

This is a sign that **unique indexes/complex queries may belong in MongoDB or another datastore** rather than juggling competing Redis keys. Never optimize by dropping uniqueness checks.

### 13.2. List Indexes and Lookup Indexes Can Have Different TTLs

A Set like `tenant:t-7:active-users` may store user IDs. If each user's profile has a short TTL while the Set persists indefinitely, the Set can hold IDs **pointing to expired keys**. Queries must handle cache misses alongside Set cleanup or rebuilds.

Another option is a Sorted Set scored by activity timestamp and pruned under a condition, yet score/time and key TTL are not the same thing. Redis does not automatically remove a Sorted Set member simply because its score is "old."

## 14. Snapshots, Freshness, and Cache Invalidation When Splitting Data

Suppose MongoDB is the canonical data source:

```text
MongoDB Product p-42:
  name=Tai nghe, price=125000, revision=7

Redis:
  product:p-42:name     -> "Tai nghe"
  product:p-42:price    -> 120000
  product:p-42:revision -> 7
```

Keys can sit at **different versions**, even while one key reads `revision=7`. If a request reads name, price, and revision sequentially, workers can modify them between commands—producing a response with an old price and a new revision.

### 14.1. One String Snapshot Can Be Easier to Keep Consistent

If the API routinely returns name, price, and currency together, a single JSON String can be used:

```json
{
  "productId": "p-42",
  "name": "Tai nghe",
  "priceMinorUnits": 125000,
  "currency": "VND",
  "revision": 7
}
```

Writing the full snapshot with **one `SET`** ensures readers of this key see a complete old or new value rather than three sequentially updated keys. If multiple writers build snapshots from different revisions, an older writer can still overwrite a newer revision; use CAS/version gating or update at the authoritative source.

### 14.2. A Hash Can Also Update Multiple Fields Atomically

With a Hash, update multiple fields in one command:

```text
HSET product:p-42:summary name "Tai nghe" price 125000 currency VND revision 7
```

An `HSET` command on one key is not interleaved by other Redis commands between fields updated in that same command. Still, if a writer reads `HGETALL`, edits price, and sends an update from a stale version, it can still **overwrite a newer version**. A script checking `revision` before updating the whole group is an option when Redis must enforce versions.

### 14.3. Simple Invalidation Often Pays Off

When Redis is only a cache:

1. MongoDB commits the new price and increments the Product revision.
2. An outbox/event or cache invalidation deletes `product:p-42:summary`.
3. The next cache-missing request reads the canonical source and builds the new snapshot.

Compared to updating 10 sub-keys for a Product, **deleting a single summary key** can be simpler and reduce drift risk. Still, if cache refill and invalidation race, the following can happen:

```text
T1  Reader A cache misses, reads old price from source.
T2  Writer commits new price, invalidates cache.
T3  Reader A writes old price into cache after invalidation.
```

Thus, TTLs, version-aware refills, CAS, or guarded read-through strategies may be necessary when price freshness matters. Never claim "delete cache after write" eliminates every race in a distributed system.

### 14.4. Do Not Confuse Redis Atomicity with Durability

An `HSET`, Lua script, or `MULTI/EXEC` can be atomic with respect to interleaved commands on one Redis server, yet **does not automatically guarantee** data survives every crash/failover. Durability depends on RDB/AOF, fsync policies, replication, cluster topology, and the fault model. If Redis acts as a cache, data loss can be tolerated and rebuilt. If Redis holds quotas or idempotency receipts with business value, design matching persistence/backups and recovery.

## 15. When One Key Becomes Too Large or Too Hot, How Should Data Be Split?

A **big key** is a key with a huge value or very high field/member count. A **hot key** is a key receiving high request/throughput volume, even with a small value. The two issues are related but distinct.

Examples:

- A String storing 30 MB of JSON is a big key even if rarely read.
- A Set holding millions of members is a big key; `SMEMBERS` in a request can be prohibitively costly.
- A String holding an 8-byte global counter receiving hundreds of thousands of `INCR` commands per second can be a hot key.
- A Sorted Set with hundreds of thousands of members constantly updating scores/top-N can be both big and hot.

### 15.1. Deliberate Sharding Approaches

| Problem | Initial Design | Splitting Approach to Consider |
|---|---|---|
| Extremely hot view counter | `views:global` | Multiple shard counters `views:global:0..N`, summed on read |
| Unbounded activity history | Single List/Stream | Time buckets, retention, archiving to another store |
| System-wide top-user ZSET | Single global leaderboard | Group/season buckets then merge, if query cost is acceptable |
| One Hash with millions of fields | `tenant:t-7:all-users` | One Hash per user or per bounded bucket |
| Huge JSON snapshot | `tenant:t-7:dashboard` | Split by widget/component with distinct lifecycles and access patterns |
| One key per user attribute | 50 keys/user | Group attributes sharing a lifecycle into a Hash |

Do not split merely to hit an arbitrary small/large key count. Sharding counters complicates **reading the total**, makes exact conditional updates hard, and can return lagged/non-simultaneous results. For financial amounts or strict non-exceedable quotas, counter sharding alone is not the right solution.

### 15.2. A Counter Sharding Example

Suppose there are 16 counter shards:

```text
INCR views:article:42:shard:0
INCR views:article:42:shard:1
...
INCR views:article:42:shard:15
```

Each write picks an appropriate shard to balance load. Reads fetch all 16 values and sum them. Values may be read at slightly different instants, so this **does not provide an exact instantaneous global snapshot**. If a write retries, the counter can double-count unless deduplicated by event ID.

In Redis Cluster, shard keys should not be forced under **the same hash tag** if the goal is spreading load across multiple nodes. Binding all keys to `{article-42}` keeps them in one slot and limits cluster scaling benefits.

### 15.3. Measure Costs Instead of Guessing

Diagnostic commands/observations to run in authorized environments:

```text
TYPE cart:c-77:items
HLEN cart:c-77:items
MEMORY USAGE cart:c-77:items
TTL cart:c-77:items
SCARD user:u-42:roles
ZCARD leaderboard:season-2026
INFO memory
INFO stats
SLOWLOG GET 20
```

Never run expensive diagnostic commands casually in production. Use metrics, sampling, and version-appropriate docs; `SLOWLOG` does not capture every client/network latency component. When running Redis Cluster, aggregate metrics across relevant nodes rather than reading one node as representative of the whole cluster.

A useful benchmark measures: **bytes sent/received**, memory per logical entity, throughput, p50/p95/p99, timeout/error rates, evictions, round-trips, hot-key distribution, and cache rebuild cost after failover. Test small keys, large keys, and skewed workloads (one super-hot tenant).

## 16. Safely Changing Storage Models: From One Hash to Many Keys or Vice Versa

An initial rollout may choose a single profile Hash. Later, you realize `lastSeenAt` needs a 30-second TTL and sees heavy write volume, so it must move to its own key.

**Never just deploy new code and delete the old field immediately** while older Java instances still read the old layout, or while data updates concurrently during migration.

### 16.1. Illustrative Migration Plan

Suppose:

```text
V1:
  user:u-42:profile -> Hash(displayName, locale, lastSeenAt)

V2:
  user:u-42:profile:v2 -> Hash(displayName, locale)
  user:u-42:presence:v1 -> String(lastSeenAt), short TTL
```

A rollout sequence:

1. **Inventory:** measure v1 key counts, HLEN, TTLs, and every read/write path touching `lastSeenAt`.
2. **Read compatibility:** new version prefers v2, falls back to v1 when absent, and checks freshness policies.
3. **Write transition:** switch writers to v2; while v1 readers exist, consider time-bounded dual writes with write-ordering rules.
4. **Backfill:** migrate v1 keys with checkpoints, rate limits, and TTL/lastUpdatedAt checks; never overwrite newer data with older data.
5. **Validation:** compare sampled API responses, key counts/TTLs, and cache miss rates.
6. **Cutover:** once no v1 readers remain, stop writing v1.
7. **Cleanup:** run bounded safe scan/delete procedures; never run `KEYS *` or uncontrolled mass deletions.

For **reconstructible caches**, you can avoid complex migrations by switching prefixes/versions, accepting temporary misses, and letting old keys expire. Yet if Redis is authoritative or old keys lacked TTLs, plan migration/cleanup carefully.

### 16.2. Dual-Write Risks

Example with two writers:

```text
New writer sets presence:v1 = 10:01.
Old writer sets profile.lastSeenAt = 10:00.
Late backfill sees old field 10:00 and overwrites presence:v1.
```

The system suffers **stale-data regression**. You need version/timestamps with clear semantics and conditional destination writes during backfill. In Redis, a script/CAS can accept only newer versions, provided timestamp precision and clock skew are addressed. If data originates from MongoDB, using the **source revision** can be more reliable than wall clocks generated across Java instances.

### 16.3. Splitting One Hash Into Multiple Keys in Cluster

If v1 and v2 share a hash tag, they can co-locate and use scripts/transactions during migration steps. Once you split keys specifically to spread load across shards, v2 keys may land in **different slots**, invalidating cross-slot scripts. Decide atomicity boundaries right in the migration plan, not just by renaming keys.

Furthermore, Redis has no automatic "move some Hash fields to another node" feature. To distribute fields/members, the application must create **new keys** and implement corresponding read/write paths.

### 16.4. Do Not Scan as an Online Query

`SCAN` iterates keys incrementally, yet:

- A pass does not provide a consistent snapshot while keys change.
- Duplicates can occur, so jobs must be idempotent.
- `COUNT` is a hint to Redis, not an exact per-batch guarantee.
- In Redis Cluster, a client may need to scan each primary node to cover the whole keyspace.
- Prefix patterns do not replace secondary indexes when APIs need real-time lookups.

If users ask to "view all current carts," scanning `cart:*` inside an HTTP request usually signals a missing read model/index.

## 17. Correctness and Performance Testing Matrix

### 17.1. Functional Tests

| Situation | Expectation |
|---|---|
| Profile Hash has all fields | `HMGET` returns values in expected order |
| Profile missing a field | Service distinguishes missing from empty string without dangerous defaults |
| Presence TTL expires while profile remains | Profile is not deleted alongside presence |
| Two requests increment SKU simultaneously | `HINCRBY`/script loses neither increment |
| Request increments past SKU limit | Script rejects and quantity stays within limit |
| Process crashes between `HSET` and `EXPIRE` | Test catches TTL-less key; design handles it |
| Updating multiple separate String keys | Test demonstrates price/status from mixed versions can be read |
| Single `HSET` updating multiple fields on one key | Readers do not observe half-applied state |
| Redis Cluster with cross-slot keys | Multi-key operations are not assumed atomic; classify `CROSSSLOT` |
| Keys sharing hash tag like `{c-77}` | Keys route to same slot per hash-tag rules |
| Very large key | Avoid unbounded `HGETALL` on requests; measure latency |
| Redis failover/restart | TTLs, receipts, and caches behave per documented durability policy |
| Coexisting v1/v2 schemas | Fallback readers and backfills never regress newer data |
| Duplicate outbox events | Redis projection does not apply deltas twice when idempotency is contracted |

### 17.2. Performance Comparison Between Two Layouts

Consider two layouts storing 100,000 users with 6 small attributes each:

```text
Layout A:
  100,000 Hash keys, 6 fields per Hash

Layout B:
  600,000 String keys, one attribute per key
```

Run the same workload:

1. 80% of requests read only `displayName` and `locale`.
2. 10% of requests read all 6 fields.
3. 10% of requests update `lastSeenAt`.
4. Some keys carry short TTLs while others carry long TTLs.
5. Repeat on standalone and on Redis Cluster with skewed user distributions (including hot users).

Measure:

- **Latency** at p50/p95/p99 per request type and for failed requests.
- **Ops/s** at equal concurrency and client pool sizes.
- **Memory** holding data plus key/serializer overhead.
- **Bytes transmitted** and Redis round-trip counts.
- **CPU, evictions, expired keys, hot slots**, and cache misses.
- **Correctness** under concurrent updates, failovers, and TTL boundaries.

Never conclude from a local benchmark of 10 keys. Layout B may distribute load better in Cluster, yet increases key metadata and command counts. Layout A may be efficient for reading grouped fields yet lacks independent TTLs under portable key-level expiration.

### 17.3. Production Observability

Useful metrics include: sampled key counts by domain/prefix, memory per logical entity, keyspace hits/misses, expired/evicted keys, command latencies, network bytes, keys with abnormal HLEN/ZCARD, `WRONGTYPE`/`CROSSSLOT` error rates, and script execution stats. Also monitor **revision lag between the source datastore and cache** when Redis is a read model.

Never put raw keys containing user info into metric labels, as that risks leaking data and creating unbounded cardinality. Avoid debug logging of Redis payloads holding sessions/OTPs/tokens.

## 18. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| One Redis key per Java field ignoring access patterns | Extra round-trips, more metadata, complex cleanup | Group co-lifecycle fields into a Hash/JSON snapshot |
| All tenant data in a single Hash/ZSET key | Big/hot key, single slot cannot scale across nodes | Split by bounded aggregate/bucket |
| Using a single JSON String despite frequent field updates | Full-value rewrites, lost-update risk | Use Hash, supported JSON module, or CAS/version gate |
| Assuming matching key prefixes share a Cluster slot | Multi-key commands hit `CROSSSLOT` | Deliberate hash tags or redesigned operations |
| Putting all tenant keys in `{tenantId}` | Concentrates load on one slot/shard | Co-locate at the smallest aggregate actually needed |
| Calling `HGETALL` on unbounded Hashes | High CPU/network/memory, elevated p99 | `HMGET`, bounded scan, or bucketed design |
| Sharing OTP/session TTL with profile | Deletes profile prematurely or keeps secrets alive too long | Separate keys by lifecycle/TTL |
| Assuming `HSET` refreshes TTL | Cart expires despite recent activity | Specify sliding TTL and use matching commands/scripts |
| Updating a String with `SET` forgetting TTL | Old TTL erased; key lives indefinitely | Attach TTL in `SET` or use controlled `KEEPTTL` policy |
| Assuming Redis scripts "need no idempotency" because they are atomic | Timeout/retry can double increment/decrement | Operation IDs and dedup inside a protectable atomic scope |
| Updating Redis secondary indexes independently of profile | Orphaned lookups / stale overwrites | Authoritative source, versions, outbox/reconciliation |
| Running `KEYS pattern` on production requests | Can block server and fails to scale | Indexes/read models or bounded background `SCAN` jobs |
| Using Redis cache as true inventory authority | Stale cache leads to invalid order confirmations | Enforce invariants at the authoritative datastore |
| Ignoring serializer mismatches across `RedisTemplate`s | `WRONGTYPE` or corrupted/missing reads | Standardize serializers per key schema |
| Measuring only memory without p99 and TTL | "Compact" layout can cause severe tail latency | Benchmark full functionality, concurrency, and failures |

## 19. Practice Exercises

### Exercise 1 — Designing Profile and Session Storage

A user has `displayName`, `locale`, `avatarUrl`, `lastSeenAt`, multiple `sessionId`s, and a `roles` list. Requirements:

- Profile API reads displayName/locale/avatar together.
- Presence expires after 30 seconds without a heartbeat.
- Each session has its own TTL/revocation.
- Roles can be revoked earlier than the profile expires.

Propose keys, Redis types, TTLs, key names, and invalidation approaches. Explain why everything should not be lumped into one JSON String or one Hash solely because it belongs to the same user.

### Exercise 2 — Cart and Race Conditions

Cart `c-77` holds 2 units of SKU `p-101`, with a maximum of 5 units per SKU.

1. Write `HSET`/`HGET`/`HINCRBY` commands to manipulate it.
2. Demonstrate how read–modify–write via `HGET` and `HSET` loses updates under two concurrent clients.
3. Propose a Lua script that checks and updates atomically, returning an error if exceeding 5.
4. Add a 30-minute TTL refresh alongside the add operation.
5. Suppose the client times out after the script succeeds. What is needed so retrying does not add twice?

### Exercise 3 — Redis Cluster and Hot Keys

A service uses:

```text
cart:cart-77:items
cart:cart-77:meta
cart:cart-77:coupons
```

1. Why do matching prefixes not guarantee sharing a slot?
2. Propose a hash tag so a script can operate across keys of one cart.
3. If one merchant has millions of carts, why does using `{merchant-42}` for **every cart** risk creating a hotspot?
4. If a global leaderboard becomes a hot key, describe a bucketing strategy and the cost of merging top-N.
5. Contrast a big key with a hot key using examples.

### Exercise 4 — Product Cache and MongoDB Source

MongoDB is the source of Product; Redis caches `name`, `price`, `currency`, and `revision`. Design:

1. A JSON snapshot key and a Hash alternative.
2. How to update/invalidate after a MongoDB commit.
3. A race between a stale cache refill and a fresh invalidation; propose a version gate.
4. How an outbox helps the Redis consumer handle duplicate/out-of-order events.
5. How to test that cached data matches source versions after failover and rebuild.

### Exercise 5 — Benchmarking One Key vs. Multiple Keys

With 100,000 users and 6 fields/user, build two layouts: Hash per user and String per field. Create a workload of 80% reads of 2 fields, 10% full reads, and 10% single-field updates. Compare memory usage, ops/s, RTT, p99, error rates, and TTL behavior. Explain why the fewest keys is **not necessarily** the best choice as workloads evolve.

### Self-Check Questions

1. Does a 10-field Redis Hash count as one key or ten keys?
2. Why does sharing a prefix not create a transaction boundary?
3. If only two fields of a Hash are needed, which command fits better than `HGETALL`?
4. What is the difference between a JSON String and a Hash when updating one field?
5. If profile TTL is 12 hours while presence TTL is 30 seconds, how should they be grouped?
6. Does `HSET` automatically refresh the TTL of a Hash key?
7. Why can an atomic `HINCRBY` still produce duplicate effects on retry?
8. What do Redis Cluster hash tags achieve, and what do they not guarantee?
9. Why can a large key not have its fields/members automatically split across shards?
10. Why does a Redis email lookup index need reconciliation or a uniqueness authority?
11. Pipelining reduces round-trips, but does it provide a consistent snapshot?
12. Why can a cache still hold a stale snapshot right after a writer invalidates it?
13. When are time or hash buckets preferable to a single ZSET/List?
14. During a v1 → v2 key migration, why must backfill avoid overwriting newer data?
15. If Redis is strictly a cache, must you migrate every old key?
16. Why can MongoDB, Cassandra, or Neo4j be a better fit than Redis for certain queries or cross-entity invariants?

**Remember:** Design Redis around **read/write units, TTLs, atomicity, and load distribution**, not the field count of a Java class. **One Hash key** lets you store multiple fields and read/update parts of them; **multiple keys** allow independent TTLs and load distribution at the cost of extra metadata, round-trips, and consistency challenges. Redis Cluster only partitions **by key/slot**, never splitting an oversized key across shards. With Java/Spring Data Redis, standardize serializers, establish clear key naming, guard critical updates with proper commands/scripts/transactions, and implement idempotency for retries. When Redis caches MongoDB or another store, prioritize the authoritative source, version-aware invalidation, and rebuildability rather than letting cache keys silently become the business decision engine.
