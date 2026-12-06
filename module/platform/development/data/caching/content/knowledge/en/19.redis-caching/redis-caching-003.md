# Writing a Value with TTL in a Single Operation

> **Module:** DATA_CACHING · **Chapter:** Redis for Caching

When storing a data copy in Redis, an application typically wants to perform two things simultaneously: **write the value** and **set its time-to-live (TTL)**. Writing the value first and calling an expiration command afterward creates a window where the key already holds data but **has not yet received the intended TTL**. If the application crashes, loses connection, or another writer interleaves between the two commands, the key can persist too long, receive the wrong TTL, or serve stale data.

Redis lets you write a **String value and expiration in the same command**:

~~~redis
SET course-public:v3:t17:vi:id735 "{\"id\":735,\"version\":42}" EX 120
~~~

Here, `EX 120` instructs the key to expire 120 seconds from when Redis processes the command, and updating both value and expiration is **one atomic operation in Redis**. Other clients cannot observe an intermediate state of "new value SET but TTL not yet set" for **that command**.

This solves a very specific class of bugs, and **does not** mean Redis and the database participate in the same transaction, that the value is guaranteed to be the latest, that replicas are synchronized, or that the key cannot be evicted before its TTL. In the **DATA_CACHING** module, we use this capability to reduce latency and source load while controlling **correctness, freshness, and capacity**. This lesson progresses from `SET EX/PX` syntax and `NX/XX/KEEPTTL` options, Java/Spring Data Redis, to TTL jitter, invalidation, concurrency, Redis Cluster, observability, and exercises.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `SET key value` followed by `EXPIRE key seconds` is a **non-atomic two-command workflow**.
2. Use `SET key value EX seconds` and `SET key value PX milliseconds` to write a value and TTL in one command.
3. Distinguish relative TTL (`EX`/`PX`) from absolute expiration timestamp (`EXAT`/`PXAT`).
4. Grasp existing-key update behavior, `NX`, `XX`, `KEEPTTL`, and the difference between "writing with expiration" and "keeping old TTL".
5. Use `StringRedisTemplate`/`ValueOperations` and Spring Cache to configure writing values with appropriate TTLs.
6. Inspect TTL via `TTL`/`PTTL`, recognizing keys without TTL and missing keys.
7. Distinguish atomicity in Redis from atomicity between Redis and the database, version fencing, after-commit invalidation, and cache stampede prevention.
8. Design crash/concurrency, timeout, negative cache, replica lag, and eviction test cases, and measure Redis memory, stale age, p95/p99, and source QPS.

## 2. Why does a cache need writes paired with TTL?

An API reads course metadata from PostgreSQL and stores the result in Redis:

~~~text
Client -> API -> Redis GET course:735
                  |
                  +-- HIT: return valid value
                  |
                  +-- MISS: read DB -> cache value -> return result
~~~

If a value is a copy of mutable source data, Redis should not hold that copy indefinitely. **TTL** establishes a physical retention bound for the entry, curbing long-term memory consumption and providing a reload path once the entry expires.

Suppose course metadata is allowed a maximum physical TTL of two minutes after a successful load:

~~~text
cacheKey = course-public:v3:tenant=17:locale=vi:id=735
value = CourseView(id=735, title="Cache Design", sourceVersion=42)
ttl = 120 seconds
~~~

The write requirement is not only "store version 42", but also:

> If Redis accepts the version 42 copy under policy, that copy **must have an expiration**, and must not appear via a temporary write step without a TTL.

### 2.1. Physical TTL differs from business freshness

TTL answers: "How long will Redis retain or serve the key according to its expiration clock?" A freshness contract answers: "Is the data still **allowed to be served** after the source changed, permissions were revoked, or a hard cutoff arrived?"

| Concept | Question Answered | Guaranteed by `SET EX`? |
| --- | --- | --- |
| **Atomic value and TTL write** | Does the new value carry an expiration upon write? | **Yes**, for a single Redis String key |
| **Physical TTL** | What expiration deadline is set on the key? | **Yes**, per command arguments |
| **No early eviction** | Will the key always survive its full TTL? | **No**; maxmemory/eviction can remove it early |
| **Sufficiently fresh source** | Is the value the committed version needed? | **No** |
| **Read-your-writes** | Does the writer immediately see the new version? | **No**, requires another contract |
| **Atomic with DB transaction** | Do Redis put and DB commit succeed/fail together? | **No** |
| **Stale-fill prevention** | Are old loaders blocked from writing after invalidation? | **No**, requires version/generation control |

Thus `SET EX` is the **proper foundation for storing an expiring copy**, not a complete cache consistency solution.

## 3. The problem with two commands: SET then EXPIRE

An intuitive implementation:

~~~redis
SET course:735 "version=42"
EXPIRE course:735 120
~~~

It looks simple, but these are **two separate commands**. Redis executes each individual command atomically, rather than **automatically** grouping the sequence into one transactional unit.

### 3.1. Process stops between the two commands

~~~mermaid
sequenceDiagram
    participant API as API instance A
    participant Redis
    participant Crash as Process / network failure
    API->>Redis: SET K value_v42
    Redis-->>API: OK
    API->>Crash: Crash before EXPIRE
    Note over Redis: K exists without a new TTL
    Note over Redis: A cache entry can live too long
~~~

If the key previously had no TTL, after `SET` succeeds it can become a key **without expiration**. This case is more dangerous than a cache miss: all subsequent requests may repeatedly hit an old copy that the system assumes lives only 120 seconds.

### 3.2. A reader interleaves between the two commands

~~~text
T0 Writer A: SET K v42
T1 Reader B: GET K -> v42
T2 Writer A: EXPIRE K 120
~~~

At T1, the reader already sees the new value **before the expiration is set**. If the Redis key originally had an old TTL, a plain `SET` also **removes the old TTL** before the new `EXPIRE` step arrives. A single `SET ... EX` command eliminates this gap.

### 3.3. Two writers cause TTL to diverge from value

~~~text
Writer A: SET K v42
Writer B: SET K v43
Writer B: EXPIRE K 30
Writer A: EXPIRE K 300

Result: value v43 but 300-second TTL from writer A's policy.
~~~

This is an important race: `EXPIRE` is not tied to "the value just written by writer A". An older writer can apply its TTL onto a newer writer's value. Merging **each write** into `SET K value EX ttl` removes the split between value and expiration **within each individual write**.

However, if A loaded **old v42** and executes `SET K v42 EX 300` **after** B's `SET K v43 EX 30`, Redis can still retain v42. Distinguish:

- **TTL/value atomicity:** a single write sets both value and expiration with no intermediate state.
- **Version ordering:** a writer must not regress a newer version that already appeared.

`SET EX` solves the first requirement; it **does not automatically solve the second**.

## 4. The primary solution: SET key value EX seconds

Common syntax:

~~~redis
SET key value EX seconds
~~~

Example:

~~~redis
SET course-public:v3:t17:vi:id735 "{\"id\":735,\"version\":42}" EX 120
GET course-public:v3:t17:vi:id735
TTL course-public:v3:t17:vi:id735
~~~

If SET succeeds, Redis returns `OK`, writes the value, and attaches a 120-second expiration. There is no need to send a separate `EXPIRE` command.

### 4.1. Visualizing the atomic operation

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant Redis
    participant B as Reader B
    A->>Redis: SET K v42 EX 120
    Note over Redis: Replace value + set TTL in one command
    Redis-->>A: OK
    B->>Redis: GET K
    Redis-->>B: v42 (if not expired)
    B->>Redis: PTTL K
    Redis-->>B: Remaining time > 0 ms
~~~

The diagram shows the state after the command succeeds; it does not imply `GET` and `PTTL` form an atomic snapshot when called separately. Another writer can update the key **between the two read commands**.

### 4.2. What does "one operation" mean?

"One operation" here means **one Redis command processed on the server**, not merely a Java method hiding two network commands inside. To verify, inspect the actual Redis commands sent by the client rather than relying on the name of a custom project method like `putWithTtl()`.

### 4.3. Boundary conditions of EX

- `EX` takes a **positive integer number of seconds**.
- Redis applies expiry at command execution time; TTL is an approximate bound on Redis's clock, not an HTTP client timer.
- `EX 0` or negative values are not valid TTLs for `SET EX`; if an entry is no longer allowed to be stored, choose `DEL`/invalidate or skip cache put per policy.
- If `SET` updates an existing key, the new value and TTL **replace** the previous value/TTL.
- If Redis must evict under memory pressure, the key can disappear **before** the set deadline.

## 5. PX: when millisecond precision is truly needed

`PX` sets the expiration in **milliseconds**:

~~~redis
SET one-time-view:v1:t17:id735 "temporary" PX 1500
PTTL one-time-view:v1:t17:id735
~~~

This command gives the key a lifetime of roughly **1,500 ms**, before accounting for network delay, scheduling, clock, and inspection timing.

| Option | Unit | Example | When appropriate |
| --- | --- | --- | --- |
| `EX` | Seconds | `EX 120` | Business TTL in seconds/minutes |
| `PX` | Milliseconds | `PX 1500` | Short leases, temporary values, small deadlines |

Do not use PX just assuming "milliseconds is always faster". A smaller unit does not make the operation faster or client-side timing exact. Choose according to the resolution the policy actually requires.

### 5.1. Converting Duration to Redis TTL

In Java, use `Duration` to avoid unit confusion:

~~~java
Duration ttl = Duration.ofSeconds(120);
// An appropriate client API can convert ttl to EX or PX
// depending on method, version, and precision.
~~~

You must handle `Duration.ZERO`, negative durations, and intervals smaller than supported resolution. Do not blindly call `duration.toSeconds()` and send `EX 0` when the valid business TTL is 500 ms.

### 5.2. Measure remaining lifetime, do not compare against HTTP wall clocks

`PTTL` returns remaining time in ms. Once SET completes and the client immediately calls PTTL, the value is usually **less than** the initial TTL because time has elapsed. In tests, do not assert "PTTL must equal exactly 1500"; use a reasonable range and test TTL semantics.

## 6. EXAT and PXAT: absolute expiration timestamps

Sometimes all copies of a data batch must expire at the exact same instant, rather than "120 seconds after each instance wrote it". Redis supports absolute expiration options:

~~~redis
SET campaign:v2:t17:banner "value" EXAT 1893456000
SET campaign:v2:t17:banner "value" PXAT 1893456000000
~~~

`EXAT` accepts a Unix timestamp in seconds; `PXAT` in milliseconds. The two commands in the example **are alternatives to each other**, not meant to be run sequentially for the same value without reason. The timestamps merely illustrate syntax; the application must compute deadlines per actual requirements.

### 6.1. When to use absolute expiry?

- Business rules have a shared cutoff, such as a promotion ending at 23:59.
- An entry was computed from the source at a specific time and **may only be kept until a known hard cutoff**.
- Instances rewrite the same value at different times without extending the expiration deadline.

### 6.2. Clock and timezone traps

A Unix timestamp represents a UTC instant, **not a local time string**. If a client builds a timestamp from local time in the wrong timezone or with a skewed clock, keys can expire too early/late.

An `EXAT` in the past/already expired will not create a "positive TTL"; the application must check the deadline before writing. For strict freshness bounds, carry source metadata like `hardExpiresAt` and read-path checks rather than treating absolute expiry as proof of permissions or data version.

## 7. Updating existing keys: plain SET erases the old TTL

Suppose Redis currently stores:

~~~redis
SET course:735 "v42" EX 120
TTL course:735
~~~

Then the application writes:

~~~redis
SET course:735 "v43"
TTL course:735
~~~

A `SET` command **without expiration options** typically **drops the prior TTL**. When checked, `TTL` returns `-1` if the key exists without expiration. This is a common cache bug: a single update branch forgetting TTL suffices to keep an entry alive indefinitely.

### 7.1. Replace value and set a new TTL

~~~redis
SET course:735 "v43" EX 120
~~~

Each successful update creates a new expiration window. This fits when the value was just **loaded/verified from the source** and policy intends a fresh TTL from write time.

### 7.2. Replace value while keeping the old expiration

~~~redis
SET course:735 "v43" KEEPTTL
~~~

`KEEPTTL` requests keeping the key's existing TTL instead of clearing it. This is **different behavior** from setting a new TTL. Important notes:

- If the key previously **had no TTL**, `KEEPTTL` does not turn it into a key with TTL.
- If the key **never existed**, using `SET ... KEEPTTL` does not create an expiration automatically.
- If the new value is proven sufficiently fresh and policy wants a new window, `EX`/`PX` may fit better.
- `KEEPTTL` cannot be combined with `EX`/`PX`/`EXAT`/`PXAT` in the same command.

Do not use `KEEPTTL` as a catch-all cure for expiry bugs: it only preserves the current TTL state, even if that state **is already wrong**.

### 7.3. Difference between sliding TTL and fixed TTL

If every GET or unnecessary update sets a new TTL, a hot key can live forever. For source data with a **120-second hard freshness budget**, extending Redis expiry by access frequency can violate that limit.

~~~text
Source loaded at 09:00 -> hard cutoff 09:02
09:01:50 a routine accidentally runs SET again with same value EX 120
=> Redis can retain the 09:00 copy until 09:03:50 if policy isn't checked.
~~~

Retain `loadedAt`/`hardExpiresAt` and cap physical TTL by remaining time, instead of "hit and renew indefinitely". Absolute expiry can be used when a shared deadline applies.

## 8. NX and XX: existence conditions paired with TTL

`SET` supports several conditional options:

~~~redis
SET course:735 "v42" NX EX 120
SET course:735 "v43" XX EX 120
~~~

- **`NX`:** writes only if the key **does not exist**.
- **`XX`:** writes only if the key **already exists**.
- When the condition holds, value + TTL are updated in **the same command**.
- When the condition **does not hold**, the existing value and TTL are left untouched by that call.

Options may be ordered as accepted by Redis; what matters is issuing valid `SET` syntax from the client/driver.

### 8.1. What NX does not guarantee

`NX` helps prevent two writers from both writing if you only want the first winner to create the key, but it does not automatically know `sourceVersion`:

~~~text
T0 Loader A reads replica v41.
T1 Writer commits primary v42 and invalidates cache.
T2 A runs SET K v41 NX EX 120 -> succeeds because key is absent.
T3 Loader B reads v42, SET K v42 NX EX 120 -> fails.
~~~

Result: **old v41 can claim the key**. `NX` is a **key presence** condition, not an "incoming value is newer" condition.

### 8.2. What XX does not guarantee

`XX` avoids creating a new key when absent, yet can still overwrite a **newer existing value**. If A writes v41 via `XX EX` after B wrote v42, Redis does not automatically compare versions. When ordering is needed, add version-aware conditional writes.

### 8.3. TTL when a condition fails

Suppose:

~~~redis
SET K "v42" EX 120
SET K "v41" NX EX 600
TTL K
~~~

The second `NX` does not write because K exists. K's TTL **does not become 600 seconds**. Do not record a "refreshed TTL succeeded" metric simply because the client sent a command containing `EX`; check the **conditional result**.

## 9. Related commands: SETEX, PSETEX, GETEX, EXPIRE

Redis also has other commands to distinguish.

| Command | Function | Notes |
| --- | --- | --- |
| `SET K V EX 120` | Writes String value and relative TTL | **Primary choice** for simple cache writes |
| `SET K V PX 1500` | Writes String value and millisecond TTL | Good for short TTLs |
| `SETEX K 120 V` | Writes value with expiry in seconds | Historical command; works, though `SET EX` is more flexible |
| `PSETEX K 1500 V` | Writes value with expiry in milliseconds | Same, in ms units |
| `EXPIRE K 120` | Sets TTL on an **existing key** | Separate command; writes no value |
| `PEXPIRE K 1500` | Sets ms TTL on an existing key | Separate command; writes no value |
| `GETEX K EX 120` | Reads value and adjusts expiration | Can create **sliding TTL**; distinct from writing value |
| `SET K V KEEPTTL` | Replaces value, keeps existing expiry | Can also preserve a no-TTL state |

`SETEX` and `PSETEX` themselves write value and expiry in one command; they are not examples of the `SET`-then-`EXPIRE` race. In new code, `SET ... EX/PX` generally combines better with `NX`/`XX` and other options.

### 9.1. GETEX does not replace SET EX

`GETEX` can extend lifetime on **reads**, suitable for certain sliding-expiration caches. However, for data needing a maximum age cap from source load, extending on every GET can keep stale data alive too long. Remaining time must be bounded by a business hard cutoff.

## 10. Inspecting TTL: TTL, PTTL, missing, and no expiration

Commands:

~~~redis
SET ttl-demo "ok" EX 60
TTL ttl-demo
PTTL ttl-demo
GET ttl-demo
~~~

Meaning of return values:

| Value | `TTL` | `PTTL` |
| --- | --- | --- |
| Non-negative integer | Remaining **seconds** | Remaining **milliseconds** |
| `-1` | Key exists but **has no expiry** | Same |
| `-2` | Key **does not exist** (may have expired/evicted/deleted) | Same |

`TTL` has second-level resolution and rounds according to Redis's implementation; do not expect exactly 60 after a network round trip. `PTTL` is better for finer tests, though time keeps advancing and concurrent requests can alter the key.

### 10.1. Inspecting an entry without expiry

~~~redis
SET ttl-demo "unbounded"
TTL ttl-demo
~~~

If the key exists, `TTL` returns `-1`. This is a notable monitoring signal for cache namespaces where **every entry is required to have a TTL**.

### 10.2. Do not treat separate GET + PTTL as a transaction

~~~text
Reader: GET K -> v42
Writer: SET K v43 EX 120
Reader: PTTL K -> nearly full 120s
~~~

A reader can pair **value v42** with **v43's TTL** when the two read commands do not share a snapshot. To read metadata and value consistently, store the logical deadline **inside the value envelope**, or use a Redis script/transaction when an atomic read is truly required. Pipelining only reduces round trips; it **does not** create an atomic snapshot across commands.

## 11. Spring Data Redis: writing values with Duration

In Spring Boot applications, `StringRedisTemplate` is a clear choice when values are serialized as Strings:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class CourseCacheWriter {
    private final StringRedisTemplate redis;

    public CourseCacheWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String key, String serializedValue) {
        Duration ttl = Duration.ofSeconds(120);
        redis.opsForValue().set(key, serializedValue, ttl);
    }
}
~~~

`ValueOperations.set(key, value, Duration)` instructs the Redis driver to write the value with a timeout in the same operation, rather than application code separately sending `set(key,value)` and `expire(key,ttl)`. Depending on the Spring Data Redis/driver version and resolution, the wire command may use `SET ... EX` or `PX`; verify at the client layer if exact syntax is needed for tracing/auditing.

### 11.1. Creating with TTL via setIfAbsent

~~~java
Boolean created = redis.opsForValue().setIfAbsent(
    key,
    serializedValue,
    Duration.ofSeconds(120)
);

if (Boolean.TRUE.equals(created)) {
    // Key was created with expiry.
} else {
    // Key may already exist; depending on context/client, result can be null.
}
~~~

In transaction/pipelining mode on some Spring Data Redis APIs, boxed return types can be `null` because results are not fetched immediately. Therefore, avoid `if (created)` causing an unboxing `NullPointerException` without considering context. For logic needing immediate winner detection, use an appropriate synchronous path and explicit transaction configuration.

**Do not confuse:** `setIfAbsent(..., ttl)` corresponds to an **existence condition**, not a `sourceVersion` comparison. Right after an invalidation, an older loader can still win first.

### 11.2. Error-prone pattern

~~~java
redis.opsForValue().set(key, serializedValue);
redis.expire(key, Duration.ofSeconds(120));
~~~

These are still **two commands** at the application layer without special transactions/scripts/server-side batching. Sitting in the same Java method or `try` block **does not make them atomic**.

### 11.3. Validate TTL before calling Redis

~~~java
static Duration validateCacheTtl(Duration ttl) {
    if (ttl == null || ttl.isZero() || ttl.isNegative()) {
        throw new IllegalArgumentException("Cache TTL must be positive");
    }
    return ttl;
}
~~~

Maximum TTL/overflow limits and the semantics of TTLs shorter than one millisecond depend on business logic and client behavior. You can choose **not to cache** when insufficient valid time remains, rather than throwing an exception for a request that already read the source successfully.

## 12. Spring Cache: configuring TTL for @Cacheable

When using `@Cacheable` with a Redis cache manager, configure expiry on the provider:

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

@Bean
RedisCacheConfiguration defaultCourseCacheConfig() {
    return RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(120))
        .disableCachingNullValues();
}
~~~

This snippet only **creates a configuration**. The application must attach it to the right `RedisCacheManager` for the actual namespace/cache name and verify the serializer. Do not assume declaring an arbitrarily named bean applies the TTL to all caches automatically.

### 12.1. @Cacheable is annotation-level read-through

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CourseView getPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublicView(tenantId, courseId, locale);
}
~~~

On a cache hit, the method body may not execute; on a miss, the result is cached by the provider with the configured TTL. However, `@Cacheable` does not automatically provide cluster-wide single-flight, version fencing, after-commit guarantees, or tenant-scoped keys if omitted from code.

### 12.2. Cache-name TTL differs from per-value-type TTL

A cache name can store multiple value types sharing one TTL policy — which is not always appropriate. Redis Cache configuration may support per-entry TTL depending on version/provider and setup; when **individual hard deadlines** per value are required, use the Redis API directly or a verified cache policy.

Do not force `NOT_FOUND` and positive values into the same 120-second cache TTL when negative sentinels should only live 10 seconds. And do not treat `disableCachingNullValues()` as proof that negative caching is designed — null and confirmed NOT_FOUND are two different things.

### 12.3. Transactions are not automatically atomic with caches

`@Transactional` governs the source transaction via the transaction manager; Redis `SET EX` is atomic **within Redis**, not automatically part of the PostgreSQL transaction. `@CachePut` before commit can put uncommitted values into cache; `@CacheEvict` before commit can cause readers to miss and reload old snapshots. Choose after-commit invalidation, transaction-aware caches, or outbox as needed while protecting against stale fills.

## 13. TTL jitter to avoid many keys expiring together

Suppose 50,000 keys are loaded together and all receive a 120-second TTL. Upon expiry, requests across many keys can hit the source at once. If the freshness budget allows, spread out TTLs:

~~~text
baseTtlSeconds = 120
jitterSeconds  = randomInteger(0..20)
ttlSeconds     = baseTtlSeconds - jitterSeconds

=> Effective TTL falls in 100..120 seconds.
~~~

Per key:

~~~redis
SET course:735 "v42" EX 113
SET course:736 "v19" EX 105
SET course:737 "v7" EX 120
~~~

Use these lines only as three independent examples, not as a ready-made policy for all keys. Jitter stops **different keys** from expiring at the exact same instant; it **does not coalesce concurrent requests for a single hot key** when that key expires.

### 13.1. Do not exceed the hard freshness budget

If business rules require a maximum age of 120 seconds, `110..130 second` jitter can violate the cap on the 130-second branch. Use jitter that **only subtracts** time, or enforce an independent logical hard deadline. Physical TTL can be shorter than the budget for safety, but causes more frequent DB loads, so measure it.

### 13.2. Do not set a new TTL on every cache hit

If a routine calls `SET K sameValue EX 120` after every GET, the cache becomes **sliding expiration**, potentially keeping stale data forever. To bound age from source load, reset TTL only upon a **valid refresh**, and retain `loadedAt` inside the envelope.

## 14. Negative caching: also requires atomic value + TTL

For non-existent IDs **reliably confirmed** by the source, a sentinel can be stored:

~~~redis
SET course-not-found:v1:t17:id9999 "CONFIRMED_NOT_FOUND" EX 10
~~~

Subsequent requests can then receive the negative result without querying the database for 10 seconds. Because the sentinel is also a cache value, setting TTL **in the same operation** prevents negative caches from living forever.

### 14.1. Do not confuse source errors with missing data

~~~text
DB query succeeds with zero rows        -> Can be CONFIRMED_NOT_FOUND
DB timeout / 503 / connection lost      -> SOURCE_ERROR, not NOT_FOUND
Replica has not replayed CREATE yet     -> 0-row result may be transient
403 deliberately masked as 404 by API   -> Must not be shared as generic not-found
~~~

An erroneous negative cache can keep returning 404 after the database recovers or after a record is created. When CREATE/RESTORE succeeds, invalidate the sentinel or use a read-your-writes policy bypassing old negative caches.

### 14.2. Negative TTL should be short, though not always 10 seconds

A 10-second TTL is merely illustrative. Choose based on namespace churn, source load, visibility latency requirements for newly created records, and false-miss costs. Single-flight is still needed because **100 concurrent requests before the sentinel is SET** can still trigger 100 DB reads.

## 15. When writing Hash/List/Set with TTL

`SET ... EX` operates on a **Redis String key**; it does not directly replace an `HSET`, `LPUSH`, or `SADD` while setting a **whole-key** TTL in the same syntax.

Non-atomic example:

~~~redis
HSET course-meta:735 title "Cache Design" version "42"
EXPIRE course-meta:735 120
~~~

When an atomic unit of work is needed, there are two common directions:

1. **`MULTI`/`EXEC`:** Redis executes queued commands without interleaving commands from other clients during EXEC; they remain separate subcommands with specific error semantics.
2. **Lua script / Redis Functions:** performs the structure update and expiry in a single server-side invocation; errors, keys, and actual logic must be controlled.

### 15.1. MULTI/EXEC example

~~~redis
MULTI
HSET course-meta:735 title "Cache Design" version "42"
EXPIRE course-meta:735 120
EXEC
~~~

`MULTI/EXEC` ensures commands execute consecutively as a Redis transaction relative to other clients, but **has no automatic rollback** if a command inside EXEC errors at runtime. For a String value, `SET ... EX` is simpler with fewer error/state edge cases to handle.

### 15.2. Lua example for Hash and expiry

~~~lua
-- KEYS[1]: course hash key
-- ARGV[1]: title; ARGV[2]: version; ARGV[3]: TTL seconds
local ttl = tonumber(ARGV[3])
if ttl == nil or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end
redis.call("HSET", KEYS[1], "title", ARGV[1], "version", ARGV[2])
return redis.call("EXPIRE", KEYS[1], ttl)
~~~

This script **sets value and expiry in one execution atomic with respect to other clients**, not the `SET EX` command itself. It checks TTL before writing; in multi-command scripts, runtime errors occurring **after earlier writes** do not roll back those earlier writes. If sourceVersion control and multi-key deletes/updates are required, the design needs additional conditions and tests.

### 15.3. Redis Cluster and multi-key scripts

When Lua/transactions operate on multiple keys in Redis Cluster, they must satisfy Redis Cluster's **same hash slot** constraint. Intentional hash tags like `course:{t17:735}:data` and `course:{t17:735}:version` can be used. Do not put the entire namespace into one shared hash tag, as that creates a **hot slot**.

If the system only stores JSON/Protobuf DTOs as single Redis String values, using `SET ... EX/PX` is usually easier to operate than multiple `HSET`/`EXPIRE` calls with complex update logic.

## 16. Does SET EX prevent stale fills?

**No.** Consider this scenario:

~~~mermaid
sequenceDiagram
    participant R as Loader R
    participant DB as Primary / replica
    participant W as Writer W
    participant Redis
    R->>DB: Read course snapshot v41
    DB-->>R: v41
    Note over R: Has not SET yet, request delayed
    W->>DB: UPDATE and COMMIT v42
    W->>Redis: DEL key or bump generation
    R->>Redis: SET key v41 EX 120
    Note over Redis: Atomic value + TTL, yet still stale v41
~~~

There is no gap between value and TTL, yet the **content** regressed. Redis cannot tell v41 predated v42 if the client only sends bytes.

### 16.1. Three requirements to separate

| Requirement | Mechanism | Insufficient to solve |
| --- | --- | --- |
| Value and TTL written together | `SET K V EX/PX` | Comparing DB versions |
| Avoid overwriting newer version with older | Atomic conditional put by sourceVersion | Ensuring snapshot freshness when key is empty |
| Empty key after invalidation not refilled from old replica | MinVersion/commit watermark/primary or authoritative generation | Using only `NX` or CAS against existing value |

### 16.2. SourceVersion and generation

An envelope:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "generation": 19,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {
    "title": "Cache Design"
  }
}
~~~

`sourceVersion` supports comparing old vs. new content; `generation` isolates cache entries from lifecycles before a mutation; `loadedAt` and `hardExpiresAt` prevent resetting data age when copying from Redis L2 → Caffeine L1.

### 16.3. Atomic conditional store beyond SET EX

When logic requires "write only if incomingVersion is no lower than current version and generation has not been invalidated", Lua/Redis Functions or `WATCH + MULTI/EXEC` may be used depending on the mechanism. Check and write must be sufficiently **atomic** at the authoritative backend.

Do not do:

~~~text
old = redis.GET(versionKey)
if incomingVersion >= old:
    redis.SET(valueKey, payload, EX 120)
~~~

Between `GET` and `SET`, another writer can publish a newer version. Furthermore, **when the key is empty**, there is no cached version to compare against. The read path must verify the source meets `minSourceVersion` or an authoritative generation; relying solely on CAS against an empty cache key can still load stale replica data.

## 17. Writing after DB commit and invalidation events

Example course update command:

~~~text
BEGIN DB TRANSACTION
  UPDATE course SET version = 43 WHERE id = 735
  INSERT outbox(CourseChanged, courseId=735, version=43)
COMMIT

Outbox publisher -> emits event
Consumer -> invalidates Redis and Caffeine L1 / bumps generation
New reader -> loads sufficiently fresh source -> SET value EX 120 if valid
~~~

Without an outbox, updating the DB then evicting Redis can still suffer a crash between steps; evicting before commit lets readers load pre-commit snapshots. With an outbox, the intent event is written **inside the DB transaction**, improving crash recovery, though **event lag** and duplicate possibilities remain. Redis `SET EX` does not replace those guarantees.

### 17.1. Race between two instances

With API A and B sharing Redis:

~~~text
A loads course v42 from replica.
B receives v43 event, invalidates key.
A runs SET key v42 EX 120.
B later runs GET key -> v42.
~~~

Content needs **version/generation fencing** and sufficiently fresh read sources. Each instance's Caffeine L1 can also retain v42 even after Redis DEL, so local invalidation fan-out or appropriate version checking policies are needed.

### 17.2. Cases requiring a strong source

For public metadata tolerating eventual consistency, TTL/invalidation + monitoring may suffice. For authorization decisions, checkout inventory, or read-your-writes, do not treat a key with remaining TTL as proof of consistency. Read primary or wait for a replica reaching the commit watermark, and fail/fall back boundedly if unable to guarantee.

## 18. TTL linked to cache stampede and Redis outages

When a very hot key's TTL expires, many requests miss simultaneously and can read the source together:

~~~text
Traffic K = 1,000 requests/s
DB load latency = 100 ms
Requests in miss window approx 1,000 × 0.1 = 100
~~~

`SET EX` ensures the value is published with the right TTL, yet **does not stop 100 concurrent loaders before the first SET happens**.

### 18.1. Protecting same-key loads

- **Local Caffeine `Cache.get(key, mappingFunction)`:** coalesces loaders per key within a single JVM.
- **Spring Cache `@Cacheable(sync=true)`:** provider-dependent; not a distributed lock by default.
- **Redis lease `SET lockKey token NX PX 3000`:** supports a shared loader when genuinely needed, with deadline and safe unlock.
- **Stale-while-revalidate:** can return old data within a business-permitted window to avoid blocking requests; do not use for sensitive permissions.
- **Bulkhead/source concurrency limit:** protects the DB when many distinct keys miss.

### 18.2. Does SET EX as a lock mean the same as a cache value?

The command:

~~~redis
SET load-lock:course:735 "<unique-owner-token>" NX PX 3000
~~~

is a **different application of atomic set+expiry**: creating an owned lease. It **does not store a CourseView**. When releasing, never run unconditional `DEL lockKey`; if A's lease expired and B acquired it, A must not delete B's lock. Atomic compare-owner-and-delete (Lua/script or suitable API) is required. And lease expiry **does not halt A's running code**, so data puts still require fencing/sourceVersion.

### 18.3. A Redis timeout does not mean SET definitely failed

Suppose a client sends `SET K v42 EX 120` but loses the connection before receiving the response:

~~~text
Client sends SET K v42 EX 120
Redis may have processed the command
OK response is lost
Client sees timeout, unaware if command committed in Redis
~~~

**Atomicity does not resolve an indeterminate client-side outcome.** Unconditional retries can reset TTL or write back older values while another writer updates. For cache-aside with no business side effects, retries can be reasonable with version/generation checks and deadlines; do not assume "timeout means the key was not written".

### 18.4. Redis maxmemory eviction can arrive before TTL

TTL does not guarantee a key lives a full 120 seconds. Redis can evict under memory pressure per `maxmemory-policy`, or an operator can delete keys; early cache key loss is a normal cache scenario. A post-miss loader needs single-flight and source fallbacks, along with memory/eviction monitoring.

## 19. Redis Cluster: single command vs. multi-key transactions

In Redis Cluster, each key belongs to a hash slot. `SET K V EX 120` operates on **one key**, so a cluster-aware client can route the command to that slot's owner. Whether the slot has replicas does not alter the atomicity of the **command on the primary handling it**, though replication/failover carry their own durability/consistency guarantees.

### 19.1. Do not confuse an atomic Redis command with replication durability

A `SET EX` returning `OK` means the primary accepted the operation per protocol, **not guaranteeing** every replica received it or that a commit is durable on disk. Depending on persistence, replication, and failover settings, acknowledged writes can be lost. For a **reconstructible cache**, this mainly triggers misses/refills, but misusing a Redis cache as the business source of truth is hazardous.

### 19.2. Key tags and multi-key conditional operations

If a script must touch a value key alongside a version/generation key, pick keys sharing a hash tag in Redis Cluster:

~~~text
course:{t17:id735}:value
course:{t17:id735}:generation
~~~

Do not use a hash tag like `{all}` for every key: they all pile onto one slot and create a hot spot. With a single String key and TTL, **do not split** operations into multiple keys just to use a script; use `SET EX` when it suffices.

## 20. Observing and operating TTL

Useful metrics:

| Logical metric | Group/Unit | Question |
| --- | --- | --- |
| `cache_set_total` | success, conditional_skip, error | How many value+TTL writes succeeded? |
| `cache_set_duration_seconds` | p50/p95/p99 | Is the Redis SET path slow? |
| `cache_ttl_missing_total` | Count/sampling | Are keys that should have TTL showing `TTL=-1`? |
| `cache_ttl_remaining_seconds` | Distribution by cache name | Do TTLs match policy buckets? |
| `cache_lookup_total` | hit, miss, error | Are misses due to expiry, eviction, or outage? |
| `redis_expired_keys_total` | Count from Redis | How many keys is Redis expiring? |
| `redis_evicted_keys_total` | Count | Are keys lost due to RAM pressure? |
| `redis_used_memory_bytes` | Bytes/instance | Is the cache near capacity? |
| `source_load_started_total` | Count per loader | Does TTL expiry cause duplicate loads? |
| `load_coalesced_total` | Count | How much load does single-flight shed? |
| `stale_fill_rejected_total` | Count | Is CAS/generation blocking old loaders? |
| `source_version_lag` | Version difference / age | Is the value fresh enough relative to source? |
| `api_request_duration_seconds` | p50/p95/p99 | Does the TTL policy help real latency? |
| `invalidation_lag_seconds` | Commit to eviction | Are stale values served beyond SLO? |

These metric names are **illustrative**, not all metrics automatically provided by Redis/Prometheus/Caffeine. Dedicated instrumentation is needed for conditional SET outcomes, minVersion, invalid TTLs, and stale fills. Avoid full cache keys, user IDs, or tokens in metric labels due to high cardinality and data exposure risks.

### 20.1. Tracking TTL=-1 properly

Do not scan all of Redis with `KEYS *` in production to find keys missing TTLs; the operation can be expensive. You can:

1. Sample a set of keys belonging to known cache namespaces.
2. Use cursor-based, rate-limited `SCAN` when an investigation is truly needed.
3. Audit write logic: every cache put branch must pass a TTL.
4. Alert if the proportion of sampled keys with `PTTL=-1` rises abnormally.

Note that `SCAN` does not provide a strictly consistent snapshot while the keyspace mutates; a key can also expire between being returned and having PTTL checked.

### 20.2. Observing TTL is not full freshness observability

A key with `PTTL=110000` can still be stale because a writer committed one second ago and invalidation has not arrived. Metrics for **source age, sourceVersion, invalidation lag**, or read-path permission/consistency checks are needed. TTL tells you physical lifetime, not whether the copy is still accurate.

## 21. Testing SET commands with TTL

A good test suite checks both basic behavior and intentional fault/concurrency staging.

### 21.1. Manual inspection with redis-cli

~~~bash
redis-cli SET test:ttl:course735 v42 EX 30
redis-cli GET test:ttl:course735
redis-cli PTTL test:ttl:course735
redis-cli SET test:ttl:course735 v43 EX 60
redis-cli PTTL test:ttl:course735
redis-cli SET test:ttl:course735 v44
redis-cli TTL test:ttl:course735
redis-cli DEL test:ttl:course735
~~~

Expected:

- After `SET ... EX 30`, GET returns v42, PTTL is positive and does not exceed 30,000 ms.
- After `SET ... EX 60`, value v43 has a new TTL of roughly 60 seconds.
- After `SET ... v44` **without an expiry option**, TTL returns `-1` if the key still exists.
- After `DEL`, GET has no value and TTL returns `-2`.

These commands are strictly for **authorized test keys**. Do not run in production namespaces containing live data or use broad pattern deletes to practice.

### 21.2. Spring Data Redis integration test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
final class RedisTtlIntegrationTest {
    private final StringRedisTemplate redis;

    @Autowired
    RedisTtlIntegrationTest(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Test
    void putValueWithExpiryInOneCall() {
        String key = "test:ttl:course735";
        try {
            redis.opsForValue().set(key, "v42", Duration.ofSeconds(60));

            assertEquals("v42", redis.opsForValue().get(key));
            Long remainingMs = redis.getExpire(key, TimeUnit.MILLISECONDS);
            assertNotNull(remainingMs);
            assertTrue(remainingMs > 0 && remainingMs <= 60_000);
        } finally {
            redis.delete(key);
        }
    }
}
~~~

The example uses `@SpringBootTest` and constructor `@Autowired` to inject `StringRedisTemplate` from the Spring context, requiring a real available test Redis (e.g., an integration/Testcontainers environment configured for the project). Do not run against production keys. The test verifies **value arrives with expiry on write**, rather than asserting PTTL down to the exact millisecond.

### 21.3. Test matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| `SET EX` new key | Redis key absent | Value appears alongside positive TTL |
| `SET PX` | TTL 1500ms | PTTL falls in reasonable range |
| Overwrite with EX | Key v42 TTL 30, SET v43 EX 120 | Value v43 and new TTL |
| Overwrite missing EX | Key has TTL, plain SET | TTL becomes `-1`, faulty branch flagged |
| `KEEPTTL` on key with TTL | Old value has 10s left | New value keeps old deadline |
| `KEEPTTL` on new key | Key absent | Does not get TTL automatically; policy must reject if TTL mandatory |
| `NX EX` fails | Key exists | Neither value nor TTL changes |
| `XX EX` fails | Key does not exist | No value created |
| Zero/negative TTL | Invalid input | Do not send `SET EX 0` |
| Client crash after sending SET EX | Cut connection before response | If Redis processed it, key has value+TTL; client may not know outcome |
| Two commands SET + EXPIRE | Halt between commands | Missing-TTL bug is reproducible |
| Concurrent writers | A/B with different versions and TTLs | Each write atomic; version policy blocks regressive writes |
| Invalidate vs stale loader | A reads v41; W commits v42/evicts | A cannot put stale into current key/generation |
| Replica lag | Primary v42, replica v41 | Request with minVersion v42 does not accept v41 |
| Negative entry | Confirmed not-found/timeout | Sentinel has TTL; timeout not cached as 404 |
| TTL jitter | Many keys loaded together | TTLs distributed below hard cutoff |
| Redis outage | L2 unavailable | Source concurrency/backpressure works |
| Eviction pressure | Redis short on RAM | Miss handled; do not assume key lives full TTL |
| Lua Hash+expiry | Single-key script | HSET and expiry not interleaved during execution |
| Spring Cache manager | `@Cacheable` right cache name | Actual TTL follows attached config |

### 21.4. Barrier-based race test

~~~text
T0: Database course 735 = v41; Redis key absent.
T1: Loader A reads v41 then pauses before SET.
T2: Writer W commits v42, invalidates/bumps generation.
T3: Loader B reads sufficiently fresh source, writes v42 with TTL.
T4: Release A to execute cache put.
T5: GET requiring minVersion=42.

ASSERT:
  - Request receives v42 or appropriate consistency error, not v41.
  - v42 copy has valid TTL immediately upon publish.
  - A is rejected from publishing by version/generation.
  - No cache key requiring TTL has TTL=-1.
  - DB loads, Redis RTT, p99, and error rate stay within budget.
~~~

Do not rely solely on `Thread.sleep` to coordinate races; use latches/barriers or fault injection in the test environment. Testing `SET EX` alone is not enough to claim stale fills are solved; version/generation testing is a separate layer.

## 22. Case Study Exercise: Writing to Redis with TTL in One Operation

A learning platform has 8 Spring Boot instances, Caffeine L1 on each JVM, shared Redis L2, and PostgreSQL primary/read replicas. The `GET /courses/735` endpoint receives 1,000 requests/second at peak.

Currently, on a cache miss:

~~~java
String payload = serializer.serialize(repository.loadCourse(courseId));
redis.opsForValue().set(key, payload);
redis.expire(key, Duration.ofSeconds(120));
~~~

The operations team sees three symptoms:

- Some Redis keys have `TTL = -1` even though policy mandates every cache entry has an expiration.
- A loader reading source version 41 stalls; later a writer commits version 42 and invalidates, yet the old loader still runs `SET` with v41 and a fresh TTL.
- After a Redis failover, cache misses surge, many requests hit the database together, and API p99 degrades.

The team wants to switch to `redis.opsForValue().set(key,payload,Duration.ofSeconds(120))` and consider everything solved.

**Questions:**

1. Why can the current two commands create keys with `TTL=-1`?
2. Write the corresponding single Redis command and Spring Data Redis call to write version 42 with a 120-second TTL.
3. What happens if `SET key value` without `EX` is used on a key that previously had 30 seconds of TTL left?
4. Which option should be used to set a 1,500 ms TTL? How do `TTL` and `PTTL` differ?
5. Does `NX EX` guarantee that loader v41 cannot beat loader v42 after invalidation?
6. Why does `SET EX` not fix the stale-fill bug after a DB commit?
7. With 1,000 req/s traffic and a 100 ms DB load, estimate how many requests fall into the miss window of a hot key without single-flight.
8. Propose handling for Caffeine L1 and Redis L2 during a Redis outage to prevent DB overload.
9. Build a rollout checklist covering expiry tests, `TTL=-1` metrics, version fencing, replica lag, and source QPS.

### 22.1. Suggested Solutions

**1.** Plain `SET` erases old TTLs; if the process crashes before `EXPIRE`, the key holds a value without a new expiration. Two writers can also interleave, causing one writer's TTL to attach to the other's value.

**2.** Redis: `SET course-public:v3:t17:vi:id735 "v42" EX 120`. Spring: `redis.opsForValue().set(key,payload,Duration.ofSeconds(120))`.

**3.** The old expiration is not kept automatically; plain `SET` normally clears the key's expiry. `TTL` can return `-1` while the key remains present.

**4.** Use `PX 1500`. `TTL` returns seconds, `PTTL` returns milliseconds; `-1` means present without expiry, `-2` means key does not exist.

**5.** No. `NX` only checks key absence/presence and can let v41 win when the key is empty after invalidation; it has no version awareness.

**6.** Atomic TTL/value does not mean fresh source and writer ordering. You need minVersion/verified replica or primary, generation/fencing, and compare-and-set by sourceVersion at publish time.

**7.** Rough estimate: `1,000 × 0.100 = 100 requests` falling into the miss window together, before bursts, queuing, and source slowdown.

**8.** Use local per-key single-flight in Caffeine, shared Redis hits on L1 misses, bulkheads/source limits, and timeouts. Do not fall back unboundedly to the DB on every Redis timeout. If stale data is permissible, stale fallback must have a hard cutoff; sensitive permissions need sufficiently fresh sources or fail-closed per policy.

**9.** Verify atomic value+TTL; positive PTTL after writes; `NX`/`XX`/`KEEPTTL` semantics; zero unintended `TTL=-1` keys; old loaders cannot regress versions; negative caches exclude timeouts; replica lag does not amplify staleness; measure Redis latency/memory/evictions, DB QPS, p95/p99, and invalidation lag. Roll out gradually with rollback to a **valid atomic implementation**, never reverting to two non-atomic commands.

## 23. Implementation Checklist

~~~text
Is this a Redis String key so SET ... EX/PX can be used directly?
Does every cache put branch pass a valid positive TTL?
Does any plain SET branch accidentally erase a prior expiry?
Is any separated SET-then-EXPIRE code still lingering?
Does writing with TTL use a single Redis command or merely one Java method?
Does EX use seconds, PX milliseconds, with no Duration conversion bugs?
Do EXAT/PXAT use Unix timestamps with correct timezone/clock?
Does KEEPTTL accidentally preserve a no-expiry state?
Is NX/XX failure understood as neither writing value nor resetting TTL?
Do negative sentinels have their own TTL and write only on confirmed not-found?
Do all cache keys have canonical tenant/locale/contract version?
Does TTL jitter stay within allowed source data age limits?
Does the read path check hardExpiresAt or source freshness when needed?
Does copying L2 Redis -> L1 Caffeine preserve source age?
Does DB commit precede invalidation or go through an appropriate outbox?
Can an old loader SET after invalidation or after a source update?
Does CAS/version/generation block stale fills even when the key is empty?
Can read replicas lag, and where is minSourceVersion verified?
Do multi-key Redis Cluster scripts share the same hash slot?
When Hash/List/Set need MULTI/EXEC or Lua, are non-rollback errors understood?
On a Redis timeout where SET outcome is unknown, is retrying safe?
Is a separate Redis lease/token used if loader coordination is needed?
Do hot-key expirations have single-flight and source concurrency limits?
Can Redis maxmemory eviction drop keys before TTL?
Are TTL=-1, misses, evictions, p99, DB QPS, and stale fill rejects monitored?
Do tests cover crash between the old two commands, NX, XX, KEEPTTL, version races?
Does rollout verify real Redis TTL outcomes and include a rollback plan?
~~~

**Takeaway:** For Redis String cache values, **`SET key value EX seconds`** or **`SET key value PX milliseconds`** is the direct way to **write a value and set its TTL in one atomic operation**. This avoids the failure window of `SET` followed by `EXPIRE` and clarifies write paths in Redis, Java, and Spring Cache. Still, **an atomic write is not a freshness guarantee**: you must add version/generation controls, after-commit invalidation, sufficiently fresh read sources, cache stampede protection, TTL/eviction observability, and load bounds so the cache is fast, accurate, and within resource budgets.
