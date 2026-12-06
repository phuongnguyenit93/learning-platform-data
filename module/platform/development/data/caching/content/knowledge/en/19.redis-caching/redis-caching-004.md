# Reading, Deleting, and Checking Key Expiration

## 1. Why do three small operations determine cache correctness?

In the **DATA_CACHING** module, Redis typically serves as a shared cache to reduce latency and load on a database or source service. However, knowing how to `SET` a new value is only part of the design. The application must know how to **read an existing value**, **delete copies when the source changes**, and **check remaining expiration** so stale data is not retained indefinitely or a cache miss mistaken for a business error.

Three common operational questions:

1. What does `GET product:v2:t7:42` return if the key does not exist, has expired, or is stored with the wrong type?
2. When product 42 is updated in the database, should `DEL` or `UNLINK` be used, and when must it be deleted?
3. What does a negative return value from `TTL` or `PTTL` mean, and does it prove the previously read value is still valid?

These commands are simple, yet in a system with **multiple Spring Boot instances**, **Caffeine L1**, and **Redis L2**, each operation can encounter concurrency, replication lag, failover, eviction, or invalidation racing with loaders.

> **Principle:** Redis can execute each command atomically; however, application-assembled sequences like `GET → check → load source → SET`, `GET → TTL`, or `GET → DEL` **do not automatically form a transaction**.

This lesson in the **Redis for Caching** chapter focuses on read/delete/expiration-check commands and how to apply them safely when designing cache keys, TTLs, eviction, invalidation, stampede prevention, and operational measurement.

## 2. Map of commands to know

| Command | Purpose | Result types to understand | Things to watch |
| --- | --- | --- | --- |
| `GET key` | Read a string value | Value or nil when key absent | Wrong type can return `WRONGTYPE` |
| `EXISTS key` | Check whether key exists | 1 or 0 for a single key | State can change immediately after command |
| `DEL key [key...]` | Delete key synchronously in logical effect | Number of keys actually deleted | Multiple keys/slots require checking Redis Cluster |
| `UNLINK key [key...]` | Unlink key from keyspace, free memory later | Number of keys unlinked | Useful for large values; async memory reclaim |
| `TTL key` | Read remaining lifetime in **seconds** | Seconds, `-1`, `-2` | Does not modify TTL |
| `PTTL key` | Read remaining lifetime in **milliseconds** | Milliseconds, `-1`, `-2` | Useful for very short expirations |
| `EXPIRE key seconds` | Reset remaining expiration | 1 if applied, 0 if not | This is **writing metadata**, not checking |
| `PEXPIRE key ms` | Set expiration in milliseconds | 1 or 0 | Choose TTL per freshness contract |
| `PERSIST key` | Remove expiration from key | 1 if removed, 0 if not | Can create unexpectedly long-lived entries |
| `GETEX key ...` | Read **and modify expiration** | Value or nil | Unlike plain `GET`; Redis 6.2+ |
| `GETDEL key` | Read then delete in one command | Value or nil | Fits consume-once, not normal cache reads |

The examples use product key `product:v2:tenant:t7:id:42`; this key is illustrative, not a mandatory format. In real applications, keys may also need `locale`, permission partitions, schema versions, or filter criteria if they affect results.

## 3. GET: reading a value and distinguishing HIT from MISS

Basic command:

~~~redis
SET product:v2:t7:42 '{"id":42,"name":"Study Desk","version":7}' EX 120
GET product:v2:t7:42
~~~

In this example, `SET ... EX 120` stores the value and a 120-second expiration in **one Redis command**. `GET` while the key remains valid can return the stored JSON string. Redis does not parse JSON automatically and does not verify business versions during GET.

If the key **does not exist** or has expired and is treated as no longer valid:

~~~redis
GET product:v2:t7:999
~~~

Redis returns a **nil/null protocol reply**, not the string `"null"` or JSON `{"kind":"NOT_FOUND"}`. The application must distinguish:

- **Cache MISS:** Redis lacks the key; decide whether to read the source.
- **Cached NOT_FOUND:** key exists, value is an intentionally stored negative sentinel/result.
- **Cache error:** timeout, disconnect, `WRONGTYPE`, decode error; **must not** automatically turn into `NOT_FOUND`.
- **Unauthorized:** due to application authorization rules or ACL; not equivalent to "product does not exist".

An empty string value `""` is still an **existing value**, not nil. Likewise, `"0"` is ordinary data. Do not use language truthy/falsy checks to infer Redis cache misses.

### Reading the right data type

`GET` is for Redis **string keys**. If the same key holds a hash/list/set, the command can return `WRONGTYPE Operation against a key holding the wrong kind of value`. When schemas change or services collide on key prefixes, this error usually signals **inconsistent namespaces or serialization**.

~~~redis
TYPE product:v2:t7:42
~~~

`TYPE` is a diagnostic tool: it returns the key type or `none` when absent. If data is stored as a Redis Hash, appropriate Hash commands like `HGET`/`HGETALL` must be used instead of `GET`. Checking TYPE before GET still does not eliminate races because the key can change between the two commands.

## 4. EXISTS: detecting a key without proving the value will stay there

~~~redis
EXISTS product:v2:t7:42
~~~

For a single key, the result is **1 if the key exists**, **0 if the key does not exist in Redis's state when the command executes**. When given multiple keys, `EXISTS` returns the count of existing keys in the list; if the same key is repeated, it may be counted multiple times per command semantics. This is not a system-wide unique key counter.

Common **anti-pattern**:

~~~text
if EXISTS(key) == 1:
    value = GET(key)
    assume(value exists)
~~~

Concurrent interleaving:

~~~text
T0: JVM A calls EXISTS K -> 1.
T1: JVM B calls DEL K, or key's TTL expires.
T2: JVM A calls GET K -> nil.
~~~

`EXISTS` and `GET` are **two independent commands**. If the goal is simply fetching data, usually call `GET` directly and check for nil, avoiding a redundant round trip and a time-of-check/time-of-use (TOCTOU) window.

Use `EXISTS` when only presence/absence is needed for observation or explicitly designed coordination contracts, but **never turn a cache key's existence into proof that the user has permission or that source data is still valid**.

## 5. TTL and PTTL: reading `-2`, `-1`, and non-negative numbers accurately

This is the most important table in the lesson:

| Result from `TTL key` | Meaning | How to interpret at cache layer |
| --- | --- | --- |
| `-2` | **Key does not exist** | May have expired, been DEL/UNLINKed, evicted, or never created; TTL does not specify the cause |
| `-1` | **Key exists without expiration** | Risk of living forever if invalidation/eviction is forgotten; not automatically a bug |
| `0` | Has expiration but remaining time is **under one second** at second resolution | Nearly expired; next GET may miss |
| Positive number | Approximate remaining lifetime in **seconds** | Does not indicate whether business data is fresh or accurate |

`PTTL` shares the `-2` and `-1` special states with `TTL`, but when an expiration exists it returns remaining **milliseconds**. When TTL is very short, `PTTL` is more useful to observe.

~~~redis
SET temp:cart:t7:42 "snapshot-v3" PX 1500
PTTL temp:cart:t7:42
TTL temp:cart:t7:42
~~~

Do not check `TTL == 120` as an exact assertion in real-time tests: every read takes time, TTL ticks down, and second conversion introduces rounding.

### Do not confuse `TTL = -1` with a cache miss

An entry with TTL = -1 **still exists** and can be retrieved via GET. Redis will not automatically delete it for expiration, though it can be removed by `DEL`, eviction under memory policy, or administrative actions. If a cache requires a five-minute maximum freshness, a `-1` can be a serious risk. Conversely, some systems intentionally keep config keys with active invalidation; `-1` alone does not prove a bug if policy defines it that way.

## 6. Timeline: reading value and expiration are two separate snapshots

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Spring Boot A
    participant R as Redis
    participant B as Writer B
    A->>R: GET K
    R-->>A: v7
    B->>R: DEL K
    R-->>B: 1
    A->>R: PTTL K
    R-->>A: -2
    Note over A,R: A read v7, yet key is now absent
~~~

Another valid schedule:

~~~text
A: TTL(K) -> 25 seconds
B: UPDATE DB to version 8 then DEL(K)
A: GET(K) -> nil
~~~

Or conversely, B can write a new value to the key between the two commands, causing `GET` and `TTL` to refer to **two different versions of the entry**.

**Conclusion:** `GET + TTL` or `TTL + GET` does not create an atomic snapshot. Pipelining the two commands reduces round trips but **does not create a transaction**. In most cache-aside paths, use GET alone to serve requests, while TTL serves **diagnostics/policy verification**, rather than checking TTL on every GET to prove business correctness.

If a use case needs value and TTL at the **same logical instant in Redis**, a Lua script reading the same key in one execution can be used; see below. Even then, that does not make Redis values and database updates a single transaction.

## 7. DEL: deleting entries and interpreting return values

~~~redis
DEL product:v2:t7:42
~~~

`DEL` removes an existing key. For one key, the result is **1 if the key was deleted** or **0 if the key did not exist** when the command executed. With a list of keys, the result is the total count of keys actually deleted.

~~~redis
DEL product:v2:t7:42 product:v2:t7:43
~~~

**DEL is idempotent with respect to a key's absent state:** calling it again on an already deleted key does not "delete it twice"; the returned count changes from 1 to 0. Under concurrency, however, another worker can **recreate the key** between two calls; a retried DEL after a timeout can accidentally delete a fresh value just written by another worker. Thus, do not assume **retrying DEL is always safe under all concurrent schedules**.

### Deleting in Redis is not deleting the source

When running `DEL product:v2:t7:42`, Redis only removes the **cache copy**. It does not delete the database row and does not stop subsequent requests from reading the source and repopulating Redis. This is normal cache-aside behavior.

~~~mermaid
flowchart LR
    W["DB commits product v8"] --> D["DEL Redis key K"]
    D --> M["Next read: Redis MISS"]
    M --> S["Read source v8"]
    S --> P["SET Redis K with TTL"]
    P --> H["GET K HIT v8"]
~~~

This diagram is the **desired path**, not a guarantee when concurrent loads are running and the read source has replica lag. Post-`DEL` races are analyzed separately.

## 8. UNLINK: immediate logical removal, asynchronous memory reclamation

For keys holding large data structures, `DEL` can take time due to memory deallocation work. Redis provides `UNLINK` to **remove the key from the keyspace immediately** and offload potentially separable memory reclamation to an asynchronous mechanism.

~~~redis
UNLINK cache:search:t7:large-result
~~~

Interpreting the result:

- The key is removed from the keyspace and subsequent GET requests no longer see it in valid command order.
- The command returns the count of unlinked keys.
- Memory reclamation may occur **later**; do not use "UNLINK returned success" to claim all RAM bytes were freed instantaneously.

| Criterion | `DEL` | `UNLINK` |
| --- | --- | --- |
| Logical outcome | Key is gone | Key is gone |
| Memory of large values | May incur freeing cost on execution path | Can be reclaimed asynchronously |
| Returns deleted count? | Yes | Yes |
| Suited for | Routine deletes, small values | Cleaning up large keys/collections when reducing blocking helps |
| Guarantees deleting all snapshot/tenant keys by pattern? | No | No |
| Blocks old loaders from rewriting the key? | No | No |

**Choosing DEL or UNLINK does not alter invalidation invariants.** Both act only on specified keys; neither automatically deletes Caffeine L1 copies in other JVMs.

## 9. EXPIRE, PEXPIRE, PERSIST: lifecycle writes, not checks

These commands **mutate** expiration state:

~~~redis
SET demo:token "opaque-value" EX 120
TTL demo:token
EXPIRE demo:token 30
PTTL demo:token
PERSIST demo:token
TTL demo:token
~~~

Meaning:

- `EXPIRE demo:token 30` sets remaining lifetime to **30 seconds from when the command is applied** if the key exists and conditions match.
- `PEXPIRE` works similarly in milliseconds.
- `PERSIST` strips expiration so the key lives **without a TTL** (until deleted, evicted, or otherwise removed); once successful, `TTL` normally returns `-1`.
- `EXPIRE`/`PERSIST` return action status, not the remaining lifetime itself.

Some modern Redis versions support conditions on `EXPIRE`/`PEXPIRE` such as `NX`, `XX`, `GT`, `LT` to constrain expiration updates. Verify Redis/driver versions when using them. These conditions **do not automatically verify source versions** or resolve races with DB updates.

### Easy-to-miss pitfall: plain SET erases the old TTL

~~~redis
SET demo:product "v1" EX 60
TTL demo:product
SET demo:product "v2"
TTL demo:product
~~~

`SET demo:product "v2"` **without expiration-preserving options** typically drops the old expiration, turning subsequent `TTL` into `-1`. If that is a cache entry meant to expire, this can be a bug creating infinite-lived entries.

Prefer a single `SET key value EX seconds`/`PX milliseconds` command when writing a new expiring value to cache. Redis provides `KEEPTTL` for cases intentionally retaining an expiration, though it requires consistent policy; **do not accidentally keep a TTL with only milliseconds left for a newly loaded copy**.

## 10. GETEX and GETDEL: reads with side effects, not ordinary GETs

Since Redis 6.2, `GETEX` can read a string value while **setting, modifying, or removing** expiration in the same command:

~~~redis
GETEX demo:session EX 60
GETEX demo:session PX 5000
GETEX demo:session PERSIST
~~~

This is **read-and-update-expiry**, suited when business logic wants to extend sliding TTL upon user interaction, but must not blindly replace GET. If every read runs `GETEX ... EX 60`, a continuously accessed key can renew forever without forcing a database refresh, violating freshness limits when TTL exists to guard staleness.

`GETDEL` reads a string value **and deletes it** in **one Redis command**:

~~~redis
GETDEL demo:one-time-item
~~~

Suitable for certain consume-once patterns within Redis scope, not normal catalog reads. **Never use GETDEL merely to "verify the cache has the key"** because it deletes the cache entry, causing the next read to miss.

| Command | Reads value? | Modifies expiration? | Deletes key? |
| --- | --- | --- | --- |
| `GET` | Yes | No | No |
| `TTL` / `PTTL` | No | No | No |
| `GETEX ... EX/PX` | Yes | Yes | No |
| `GETEX ... PERSIST` | Yes | Removes expiration | No |
| `GETDEL` | Yes | Key deleted | Yes |

**Redis atomicity** of a command like GETDEL does not make the workflow "read database → update cache → send event" atomic too. Scope boundaries must stay clear.

## 11. Why can a key disappear before its expected TTL?

An entry showing `TTL K = 70` at T0 can return `GET K = nil` very shortly after at T1 if:

1. Another service called `DEL` or `UNLINK`.
2. Redis is configured for eviction under `maxmemory` and selected that key per policy; eviction can happen before TTL expires.
3. A `RENAME`, `SET`/overwrite, or migration procedure altered the key.
4. Redis failover/recovery causes clients to observe different state per infrastructure persistence/replication semantics.
5. The key expired on Redis's clock between reads.
6. The cache key used the wrong namespace, or the caller actually queried a **different key** than what was SET.

Conversely, `TTL = -1` **does not mean the key will stay forever**: it can still be DELeted or evicted depending on policy.

Redis handles expiration by checking on key access and running active background cleanup. Therefore, when a key "expires by time" and when every byte of its memory is freed are two distinct moments. **A `GET` command must not serve a key Redis already considers expired** just because physical memory reclamation has not finished.

### When can expiry be mistaken for eviction?

- **Expiration:** lifetime ended per TTL/expire metadata.
- **Eviction:** Redis removed the key under memory pressure per maxmemory policy, potentially **before** TTL ends.
- **Explicit deletion:** application/admin called DEL/UNLINK, even while TTL remained.

Observe `expired_keys`, `evicted_keys`, used memory, and invalidation counters to separate causes. A single nil GET or TTL -2 cannot identify which mechanism removed the key.

## 12. Cache-aside: reading and reloading on Redis MISS

A common read path in Spring Boot:

~~~mermaid
flowchart TD
    U["Product GET request"] --> K["Build cache key by tenant/schema"]
    K --> G["Redis GET key"]
    G -->|"HIT"| R["Deserialize and return copy"]
    G -->|"MISS"| D["Read authoritative source"]
    D -->|"FOUND"| W["SET key value EX ttl"]
    D -->|"Verified NOT_FOUND"| N["Per policy: short-TTL negative cache"]
    D -->|"Error / timeout"| E["Return error or bounded fallback"]
    W --> R
    N --> M["Return non-existent result"]
~~~

Here:

- Redis GET saves DB load on HIT.
- On MISS, the DB/source service can still change before SET executes; do not assume the loaded result is still the latest version at cache write time.
- TTL is set **in the write operation itself**, avoiding `SET` succeeding while `EXPIRE` has not run.
- `NOT_FOUND` should be cached only when the source confirms absence, not on timeouts or insufficient permissions.
- If multiple JVMs miss a hot key concurrently, a cache stampede can occur; use Caffeine atomic loading per JVM and distributed coordination if metrics show it is needed.

Do not run `EXISTS` before every GET just to "optimize": that adds an extra Redis call without removing races. Do not use `KEYS product:*` to serve a search request; that is an administrative operation very different from cache-aside reads.

## 13. Spring Data Redis: reading, deleting, and checking expiration in Java

In Spring Boot, `StringRedisTemplate` fits string-encoded keys/values. This example intentionally keeps data as JSON strings without assuming a specific DTO serializer.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String key(String tenantId, long productId) {
        return "product:v2:tenant:" + tenantId + ":id:" + productId;
    }

    public String getJson(String tenantId, long productId) {
        return redis.opsForValue().get(key(tenantId, productId));
    }

    public void putJson(
            String tenantId, long productId, String json) {
        redis.opsForValue().set(
                key(tenantId, productId), json, Duration.ofSeconds(90));
    }

    public boolean invalidate(String tenantId, long productId) {
        return Boolean.TRUE.equals(
                redis.delete(key(tenantId, productId)));
    }

    public Long remainingMillis(String tenantId, long productId) {
        return redis.getExpire(
                key(tenantId, productId), TimeUnit.MILLISECONDS);
    }

    public boolean unlink(String tenantId, long productId) {
        return Boolean.TRUE.equals(
                redis.unlink(key(tenantId, productId)));
    }
}
~~~

These operations map conceptually to Redis:

- `opsForValue().get(...)` → GET. `null` normally means key absent or value unobtainable per contract, but connection/serialization exceptions must be caught **separately**, not converted into a business `null` result.
- `opsForValue().set(key, json, Duration.ofSeconds(90))` → write with expiration in the appropriate Redis operation.
- `delete(key)` → DEL, returning `Boolean` in normal calls; some pipeline/transaction modes may return `null` instead of an immediate result.
- `unlink(key)` → UNLINK per Spring Data Redis API/version support.
- `getExpire(key, TimeUnit.MILLISECONDS)` → reads TTL equivalent to PTTL; handle `-2`, `-1`, non-negative values, and cases where backend/transaction mode returns `null` per API contract.

**Do not use `delete == false` to conclude the source was not updated.** It only indicates no key was deleted by that Redis operation; the source may have committed and Redis may already have expired earlier.

### Adding cache-aside logic in a service

~~~java
public ProductView find(String tenantId, long productId) {
    String json = productCache.getJson(tenantId, productId);
    if (json != null) {
        return codec.decode(json, ProductView.class);
    }

    ProductView loaded = repository.findByTenantAndId(tenantId, productId)
            .orElse(null);
    if (loaded != null) {
        productCache.putJson(
                tenantId, productId, codec.encode(loaded));
    }
    return loaded;
}
~~~

`codec` and `repository` are illustrative components not built into the JDK or RedisTemplate. The read path still needs authentication, authorization checks, source error handling, negative caching if needed, replica-lag awareness, and protection against duplicate loads on concurrent MISSes. To protect freshness-sensitive data, publishing may need version checks instead of unconditional `SET`.

## 14. Deleting after commit: Spring Cache and transaction boundaries

Suppose an API updates a product:

~~~text
1. UPDATE database product 42 to v8.
2. Database COMMIT.
3. DEL Redis product 42.
4. Notify related Caffeine L1 caches for invalidation.
~~~

**Ordering is part of correctness.** If deleted before commit:

~~~text
A: Starts transaction UPDATE v8, not yet committed.
A: DEL Redis K.
B: Redis MISS -> reads database still at v7.
B: SET Redis K=v7.
A: Commits v8.
~~~

As a result, Redis was repopulated with v7 right before commit. Switching to **post-commit** invalidation eliminates this specific window, though **it does not eliminate all races** with loaders that read v7 before commit.

In Spring, you can publish a domain event upon successful update and listen in the AFTER_COMMIT phase:

~~~java
public record ProductChanged(String tenantId, long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void rename(String tenantId, long id, String newName) {
        repository.updateName(tenantId, id, newName);
        publisher.publishEvent(new ProductChanged(tenantId, id));
    }
}

@Component
public class ProductCacheInvalidator {
    private final ProductCache cache;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.productId());
    }
}
~~~

This is a code skeleton illustrating **invalidation timing**, omitting constructors/imports and infrastructure pieces. `@TransactionalEventListener(AFTER_COMMIT)` binds execution to the transaction per Spring semantics, but **in-memory events are not durable across crashes**. If the application dies after DB commit before invalidation finishes, Redis can retain the old entry.

When reliable delivery is required, consider a **transactional outbox**, idempotent consumers, retries, and reconciliation/version mechanisms. `@CacheEvict` on a separate method can be convenient, but do not assume it always executes after commit without verifying advice/transaction ordering and proxy invocation paths.

## 15. Critical race: DEL succeeds yet the old key returns

~~~mermaid
sequenceDiagram
    participant A as Reader / loader A
    participant D as Authoritative source
    participant B as Writer B
    participant R as Redis
    A->>R: GET K
    R-->>A: nil
    A->>D: Load K
    D-->>A: version 7
    Note over A: A pauses before SET
    B->>D: Commit version 8
    B->>R: DEL K
    R-->>B: 0 (K currently absent)
    A->>R: SET K=version 7 EX 90
    Note over R: Old key resurrects after invalidation
~~~

Here DEL **worked correctly** but only deleted entries present when it ran; A had not executed SET yet so DEL returned 0. Afterward A writes v7 and causes stale resurrection.

Consequences:

- `DEL` does not erect a barrier forbidding future SETs for a key.
- `EXISTS` before DEL does not help, because the key can still change immediately afterward.
- `GET + PTTL` in the same pipeline does not automatically inform a loader of new source versions.
- Distributed locks alone also do not prove freshness if a loader holds an old copy, a lease expires, or invalidation events are disconnected from versions.

Options by consistency budget:

1. **Source version inside the value** and **conditional publish** at the target, where the store knows the minimum committed/published version.
2. **Generation/epoch namespace**: old loaders write into old generations; writers switch the active generation via an appropriate atomic version comparison.
3. **Authoritative read path** for critical decisions, not relying on caches when strong freshness is mandatory.
4. **Short TTL and repeated invalidation** as a measure to shrink stale windows when eventual consistency is acceptable; do not treat them as absolute guarantees.

Not every catalog needs a complex fencing protocol. Yet for sensitive data, "deleted Redis after commit" **is not enough to prove stale data can no longer be served**.

## 16. If value and TTL must be read at the same Redis instant

For observation/diagnostics, `GET` then `PTTL` is usually sufficient despite races; the snapshot is approximate. However, some flows need **consistent value and TTL within a single Redis operation**.

A Lua script reading strictly **one key**:

~~~lua
-- KEYS[1] = Redis string key.
local value = redis.call("GET", KEYS[1])
local ttlMillis = redis.call("PTTL", KEYS[1])
return {value, ttlMillis}
~~~

The script runs as one unit on the Redis server per Lua command semantics; other Redis commands do not interleave **between GET and PTTL within that script execution**. The application must properly handle Redis nil/false inside the result array as well as `-2` and `-1`.

However:

- **This is a Redis state snapshot**, not proof the Redis value matches the database version.
- If the key expired/evicted before the script ran, the result is still nil and TTL -2.
- Scripts have overhead; do not replace `GET` on every request just to feel "safer" when the contract does not need TTL.
- With Redis Cluster, a single-key script routes to the key's slot; if accessing multiple keys, design around the same-hash-slot constraint.
- Do not write long scripts, unbounded loops, or blocking logic on Redis to gather data better collected via sampling.

**Important:** a single Redis GET returns a valid snapshot at the moment Redis processes it; no technique here automatically creates a concurrent transaction with external DB updates.

## 17. Conditional read-and-delete: when unconditional DEL can hit the wrong version

Sometimes a caller wants to delete **only if the key still holds the exact value/token it manages**. Doing:

~~~text
A: GET K -> "old-value".
B: SET K "new-value" EX 90.
A: DEL K.
~~~

causes A to accidentally delete B's new copy. For ordinary cache-aside, a duplicate invalidation merely causes an extra miss; however, if the key acts as a **lease token, coordination state, or versioned snapshot**, conditional deletion can be crucial.

An atomic Lua compare-and-delete for **one string key**:

~~~lua
-- KEYS[1] = key; ARGV[1] = owned value/token.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

This pattern is especially important when releasing Redis leases: an old owner must not delete a new owner's lock after lease expiration. For large cached payloads, comparing the entire payload may be expensive/unsuitable; a **separate version/token and data design** enabling atomic checks in the same slot can be used.

**Do not confuse compare-and-delete with business access permissions.** A token in cache does not replace authorization. Using `GETDEL` instead of compare-and-delete deletes the key **regardless of what value/version is currently stored**, making it unsuitable for releasing an old owner's lock.

## 18. Caffeine L1 + Redis L2: one Redis DEL does not clear all copies

~~~mermaid
flowchart LR
    A["JVM A"] --> CA["Caffeine L1 A: v7"]
    B["JVM B"] --> CB["Caffeine L1 B: v7"]
    C["JVM C"] --> CC["Caffeine L1 C: MISS"]
    CA -.-> R[("Redis L2: v7")]
    CB -.-> R
    CC --> R
    W["Writer commits v8"] --> D["DEL Redis L2 key"]
    D --> R
    N["Event / version invalidate"] -.-> CA
    N -.-> CB
~~~

Suppose the Redis key has been DELeted, yet JVM A's Caffeine still holds v7 and returns HIT. A's request **never goes to Redis**, so Redis DEL cannot trigger A to check the fresh source.

Policies that can be combined:

| Approach | Benefit | Limitation |
| --- | --- | --- |
| Short L1 TTL | Converges when entry expires | Can reload stale values from L2; does not guarantee read-your-writes |
| Emit invalidation event after commit | Reduces staleness on JVMs receiving events | Plain Redis Pub/Sub lacks replay when subscriber is offline |
| Use source version/epoch | Blocks certain stale loads/publishes | Requires reliable versions and comparison at point of use |
| Skip L1 for strongly consistent data | Fewer local copies to clear | Increases Redis/source GETs |
| Read-your-writes via minimum version | Recent writer does not accept lower versions | Needs a way to propagate and verify version |
| Authoritative read at decision points | Preserves business invariants | Incurs source cost |

From an operational perspective, **a key can be deleted in Redis and still remain validly served from Caffeine L1** until L1 policy handles it. This must either fit within the accepted freshness contract or be paired with an appropriately guaranteed stale-copy removal mechanism.

## 19. Negative caching: deleting on time from NOT_FOUND to FOUND

A cache may store a `NOT_FOUND` sentinel to prevent **cache penetration** for repeatedly queried non-existent IDs:

~~~redis
SET product:v2:t7:999 '{"kind":"NOT_FOUND"}' EX 15
TTL product:v2:t7:999
~~~

A few seconds later, an admin **creates product 999** in the database. Without invalidation, the Redis key still holds `NOT_FOUND` for the rest of its TTL, causing the API to wrongly return 404.

Contract-compliant flow:

1. Create the product in the authoritative source and **commit**.
2. Delete/invalidate the negative key in Redis and relevant L1 caches.
3. Subsequent read paths see MISS, query the source or new-generation data, and cache `FOUND`.
4. If newly created records must be visible immediately, avoid windows where invalidation misses or old loaders re-SET negative; consider minimum source versions or authoritative reads.

Cache negative results only when the source truly confirms non-existence. **Timeouts, HTTP 503, insufficient permissions, or un-replicated read replicas are not proof of absence.**

`TTL = -2` only says the key was absent in Redis at check time; it **does not prove** whether the product exists in the DB. Conversely, a positive TTL on `NOT_FOUND` only says the sentinel is still alive, not that 404 remains valid when the record may have just been created.

## 20. Pattern deletion: why KEYS must be avoided on the production path

Redis has a `KEYS pattern` command, but scanning the entire keyspace on a node can take significant time and cause blocking/latency spikes. **Never use `KEYS product:*` on the request path** or in large cluster cleanup jobs.

`SCAN` iterates the keyspace cursor-by-cursor in batches:

~~~redis
SCAN 0 MATCH product:v2:t7:* COUNT 100
~~~

Redis returns the **next cursor** and a batch of matching keys for that step. Loop until cursor returns 0. However:

- `COUNT 100` is a work-size hint, **not a guarantee of returning exactly 100 keys** or 100 matching keys.
- A SCAN pass does not create an atomic snapshot. Keys can be added/deleted during iteration; some keys may be returned twice, and results have consistency bounds per command docs.
- In Redis Cluster, `SCAN` iterates the keyspace of the **connected node** per driver/cluster behavior; do not assume scanning one node sees all keys across the entire cluster.
- When deleting, batch DEL/UNLINK in **small rate-limited batches**, check errors, and avoid colliding with recreated keys; `UNLINK` can help reduce freeing cost for large structures.
- When the deletion rule is "an entire old catalog version", a **versioned namespace/generation + pointer switch** is usually safer and easier to operate than scanning and deleting en masse on the request path.

**SCAN paired with DEL is not atomic.** Between SCAN returning a key and DEL running, a writer may place a new version under the same key. If accidental deletion cannot be tolerated, use versioned namespaces or conditional deletes rather than unbounded DEL retries.

### Key naming must support targeted deletion

Example:

~~~text
product:v3:tenant:t7:id:42
product:v3:tenant:t7:id:43
catalog-list:v2:tenant:t7:category:books:page:1
~~~

Deleting only the product prefix does not automatically delete cached list results containing the updated product. The **invalidation dependency graph** must be designed around business logic, not just string patterns.

## 21. Redis Cluster, replicas, and multi-key boundaries

In Redis Cluster, keys map into **16,384 hash slots**. Some multi-key commands require keys to share a slot; passing keys from different slots in one DEL/transaction/script can trigger `CROSSSLOT` or require client-side splitting depending on driver capabilities.

~~~redis
CLUSTER KEYSLOT product:{t7:42}:view
CLUSTER KEYSLOT product:{t7:42}:price
CLUSTER KEYSLOT product:{t7:43}:view
~~~

The two keys with hash tag `{t7:42}` are intentionally placed in the same slot. However, do not put **every product of tenant t7** under one hash tag `{t7}` just to delete multiple keys in one call, as that can create a **hot slot** overloading a single node.

Safe practices:

- Use single-key `GET`, `TTL`, `PTTL`, `DEL`, `UNLINK` when business logic only needs one key.
- If multiple keys truly need atomic operations on one slot, group **small sets sharing an invariant**, never co-locating the entire hot dataset.
- For distributed multi-key sets, group by slot or use an appropriate client driver, while **never treating results aggregated across slots as a shared transaction**.
- If reading from a Redis read replica, account for replication lag: a `GET` or `TTL` on a replica may reflect state behind the master, depending on the replication/driver model.
- Command timeouts or failovers can leave the client unsure if a delete was applied; retries/reconciliation must account for concurrency with new writers.

Redis can use TLS/ACLs to restrict commands and namespaces per caller; do not log access tokens, sensitive data, or raw PII in keys or diagnostic logs.

## 22. Checking TTL in operations without adding load

A useful dashboard measures more than hit rate:

| Metric | What to verify | How to interpret |
| --- | --- | --- |
| GET hits/misses per cache name | Is the cache avoiding source lookups? | High hit rate does not mean data is fresh |
| `TTL = -1` in sampled cache keys | Are keys losing expirations? | Compare against the key type's policy |
| Sampled key PTTL/TTL distribution | Are many keys expiring simultaneously? | TTL jitter and refresh may be needed |
| `expired_keys` | Number of keys Redis expired | Does not mean all cache misses came from expiration |
| `evicted_keys` | Keys removed due to memory pressure | Can cause cache misses before TTL |
| `used_memory`, `maxmemory` | Is cache nearing limits? | Check memory fragmentation/overhead per environment |
| DEL/UNLINK rate | Are invalidations/cleanups spiking abnormally? | Excessive deletes can cause miss bursts |
| Source/DB QPS | Are misses spilling load to source? | Distinguish cold start from traffic surge |
| Invalidation lag, stale-read count | How long are stale copies served? | Crucial metric for correctness |
| Redis latency, client timeouts | Is the cache tier becoming a bottleneck? | Fast benchmark GETs are not enough |

You can use `INFO stats`, `INFO memory`, `INFO keyspace`, sampled `PTTL`, and targeted `MEMORY USAGE key` per operational permissions/runbooks to investigate. **Never run TTL or MEMORY USAGE across millions of keys on every request**: monitoring itself can impose heavy overhead.

### Suspecting entries that never expire

Investigation steps:

1. Confirm the **exact key and node/namespace** matches the application write path.
2. Run `GET`/TYPE as needed to see if the key exists and has the right type.
3. Run `PTTL` to distinguish `-2` absent, `-1` no expiration, and non-negative values.
4. Audit `SET` paths for missing `EX/PX` or intentional `KEEPTTL`/`PERSIST`.
5. Audit refresh code to see if `GETEX` extends TTL on every read.
6. Measure real impact: which keys need removal, do TTL/invalidation contracts exist, is staleness or memory growth occurring?

A snapshot `PTTL = -1` alone cannot identify "who forgot EXPIRE". Trace write paths and compare against policy config.

## 23. Testing Redis commands and reproducible races

### A. GET, TTL, and negative TTLs

1. Use a dedicated test namespace and ensure the key is initially absent.
2. Run `GET K` and `TTL K`; expect GET nil, TTL `-2`.
3. Run `SET K V` without EX, then TTL; expect `-1`.
4. Run `EXPIRE K 5`, TTL/PTTL; expect non-negative remaining time on the respective scale before expiration.
5. Wait or advance clock/harness for the key to expire, then verify TTL returns `-2`.
6. Never assert `TTL == 5` exact under real network/clock conditions.

### B. DEL and UNLINK

1. Create K, `DEL K` → one key deleted.
2. `DEL K` again → 0 if no other writer recreated it.
3. Create a large test key; `UNLINK` and verify GET returns nil afterward.
4. Measure latency of DEL/UNLINK on large values; do not claim physical memory is freed immediately after UNLINK.
5. Have a writer recreate K between two DELs to observe retry accidental-deletion risk.

### C. Overwriting drops expiration

1. `SET K v1 EX 30`.
2. `TTL K` is positive immediately after write.
3. `SET K v2` without expiration options.
4. `TTL K = -1`; flag an error if cache policy mandates TTL.
5. Test `SET K v3 EX 30` or `KEEPTTL` when intentional, verifying behavior.

### D. Non-atomic GET + TTL

1. A calls GET K and pauses before PTTL K.
2. B runs DEL K or writes a new value with a new expiration.
3. Let A call PTTL.
4. Confirm the read value and PTTL can belong to different versions.
5. Repeat with a Lua script reading GET and PTTL in one execution; distinguish **Redis guarantees** from source data consistency.

### E. DEL followed by stale loader SET

1. A sees Redis MISS, reads v7, and pauses before SET.
2. B commits v8 in DB then runs DEL on Redis.
3. Let A run SET v7 EX 60.
4. Verify stale resurrection can occur without versioning/fencing.
5. Apply conditional publish/version policy and retest.

### F. Multiple JVMs and negative cache

1. Both A and B hold v7 in Caffeine L1, Redis has v7.
2. Writer commits v8 and DELs Redis.
3. Invalidate only A, not B; observe B still HITs v7.
4. Cache `NOT_FOUND`, then create the record; test invalidation of Redis and L1.
5. On DB timeout, verify neither fake `NOT_FOUND` is cached nor 404 returned for source errors.

### G. Redis Cluster and multi-key operations

1. Create keys in different hash slots.
2. Attempt multi-key DEL when commands/clients require same slot; observe `CROSSSLOT` or driver splitting behavior.
3. Run single-key GET/DEL, verifying node/slot routing.
4. Test keys sharing a hash tag in small groups and evaluate hot-slot risk if the tag is too broad.

Race tests should use **barriers/latches, fake repositories, and hooks after GET/DB read and before SET**, not just random sleeps. For real Redis, verify server version and driver command behavior actually used.

## 24. Comprehensive Case Study: Frequently Updated Product API

Context: `GET /products/{id}` has 8 Spring Boot instances, Caffeine L1 TTL 20 seconds, Redis L2 TTL 120 seconds, DB as authoritative source. Products update names, display prices, and stock states; some requests ask for non-existent IDs.

**Observed incidents:**

- After product updates, some users still read v7 while the DB is already at v8.
- Some Redis keys have `TTL = -1` despite policy requiring a two-minute max expiration.
- When many keys expire together, DB QPS spikes and p99 degrades.
- Operations ran `DEL` on Redis, yet a few JVMs still returned old data due to Caffeine L1.
- A slow loader can SET v7 after a writer already committed v8 and ran DEL.

**Verified remediation plan:**

1. **Standardize keys:** include schemaVersion, tenantId, productId, and any dimension affecting output; prevent tenant mixing.
2. **Standardize TTL writes:** use `SET key value EX seconds` for Redis copies; audit write paths missing EX and `GETEX` calls extending lifetimes.
3. **Read with proper semantics:** `GET` distinguishes nil, cached NOT_FOUND, deserialization failure, and Redis timeout. Never mechanically prepend EXISTS before GET.
4. **Delete after DB commit:** DEL/UNLINK affected keys, while invalidating Caffeine L1 across JVMs. Define event delivery/replay and stale windows.
5. **Handle stale loaders:** for freshness-sensitive data, use source version/generation and conditional publish; do not trust DEL alone.
6. **Prevent stampedes:** Caffeine local single-flight and, if metrics demand it, cross-instance source coordination; TTL jitter for independent keys expiring together.
7. **Negative caching:** short-TTL NOT_FOUND, cleared on create; never cache source errors or permission outcomes.
8. **Monitoring:** sampled PTTL, keys without expiration, expired/evicted keys, source QPS, Redis timeouts, invalidation lag, and version mismatches.
9. **Fault testing:** instance kill/restart, Redis timeouts, event loss, paused loaders, and GET/PTTL races.
10. **Keep authoritative sources:** final checkout prices, stock reservations, and revoked permissions are checked at the source, never relying on Redis TTL as an absolute correctness promise.

Example operational key inspection:

~~~redis
GET product:v2:t7:42
PTTL product:v2:t7:42
TYPE product:v2:t7:42
~~~

If `PTTL` returns `-1`, audit `SET` or `PERSIST` paths, but **never delete production keys immediately without knowing ownership and business impact**. If `PTTL = -2`, that is merely cache status, not proof the database record was deleted.

## 25. Anti-patterns and decision checklist

| Anti-pattern | Why is it dangerous? | Replace with |
| --- | --- | --- |
| `EXISTS` then `GET` assuming key stays | TOCTOU race and extra round trip | Direct GET, check for nil |
| `GET` nil → return 404 immediately | MISS differs from NOT_FOUND | Query source, negative cache per policy |
| `TTL = -1` treated as non-existent | Key actually exists without expiration | Handle all three TTL states properly |
| `SET key value` after `SET EX` forgetting expiry | Overwrites and strips TTL | SET with EX/PX or intentional KEEPTTL |
| Using GETEX on every read to "keep cache warm" | Sliding TTL can mask stale data long-term | Plain GET or separate freshness bound |
| DEL Redis assuming all Caffeine L1s cleared | Local L1 can still HIT | Multi-replica invalidation/versioning |
| DEL before DB commit | Readers can reload pre-commit stale data | Post-commit invalidation and stale-loader handling |
| DEL after commit claiming staleness impossible | Old loader can re-SET | Conditional publish/versioning when needed |
| Unconditional DEL retry on timeout | Can delete newly written key | Idempotency/namespace/version, check concurrency |
| UNLINK expecting instant RAM drop | Memory reclaim can lag | Measure used memory, cleanup queue, and latency |
| Broad `KEYS prefix*` in production | Scans keyspace, causes load and blocking | Rate-limited SCAN or versioned namespaces |
| Treating TTL as proof of latest business data | TTL is only Redis lifetime metadata | Source version/authoritative reads |
| Multi-key DEL across all Redis slots | Risks CROSSSLOT or non-atomic splits | Per-slot/single-key ops, clear contract |
| Running TTL/PTTL on every request | Inflates cache QPS without fixing freshness | Sampling, monitoring, authoritative source |
| Caching timeout/403 as NOT_FOUND | Wrong business responses and permission leaks | Separate source error, permission, absence |

**Implementation checklist:**

1. Which **value type** does Redis cache store: string, hash, or another structure? Do read commands match the type?
2. Does `GET` nil lead to source reads properly, rather than being mistaken for NOT_FOUND?
3. Do keys include complete tenant, locale, schema/version, and permission scopes?
4. Does every cache write path have an **appropriate TTL** or proven invalidation mechanism?
5. Are `TTL = -2`, `-1`, and non-negative values handled unambiguously?
6. Is any `SET` path dropping TTLs, or `GETEX` unintentionally extending them?
7. Does deletion occur after source commit? Are event loss, reordering, or late loader SETs handled?
8. Once a Redis key is DELeted, do any Caffeine L1/CDN layers still hold old values?
9. Was `DEL` or `UNLINK` chosen by key size and purpose; are latency/memory observed?
10. Is `KEYS` avoided on production paths, and is SCAN not treated as an atomic snapshot?
11. Are Redis Cluster slots, replication lag, Redis outages, and ambiguous timeout outcomes accounted for?
12. Are hit/miss, TTL distribution, expired/evicted keys, source QPS, stale reads, and p95/p99 measured?

## 26. Self-Check Questions

1. What does Redis `GET` return when a key does not exist, and how does that differ from cached NOT_FOUND?
2. Why should you not call `EXISTS` then `GET` to "ensure" the key exists?
3. Distinguish accurately between `TTL = -2`, `TTL = -1`, `TTL = 0`, and `PTTL = 500`.
4. Does `GET` refresh a key's TTL? What about `GETEX ... EX 60`?
5. How does overwriting with `SET key newValue` without EX/PX/KEEPTTL affect the old expiration?
6. When should `UNLINK` be used instead of `DEL`, and what must not be inferred about memory reclamation timing?
7. Why does DEL returning 0 not prove a product was not updated in the database?
8. How does `GETDEL` differ from `GET`? Is it suitable for a product viewing endpoint?
9. Why do GET and TTL placed in a pipeline still not form an atomic snapshot?
10. If you must read value and PTTL together in Redis, what boundary can Lua protect and what can it not protect regarding the DB?
11. What happens if a loader reads v7 before commit v8 yet SETs Redis after DEL?
12. Why does deleting in Redis not clear Caffeine L1 copies on other JVMs?
13. How should cached NOT_FOUND be handled if a record is newly created before TTL expires?
14. Why is SCAN + DEL not an atomic snapshot/delete transaction?
15. What error can Redis Cluster raise when deleting multiple keys in different hash slots?
16. Which metrics distinguish expiration, eviction, and invalidation?
17. When can a retried DEL or INCR after a timeout be unsafe for newer data?
18. Design the post-commit update path for product 42, multi-tier invalidation, and version checks under two concurrent loaders.

## 27. Conclusion: simple commands belong inside a proper cache contract

**Reading, deleting, and checking Redis key expiration are three basic operations with distinct meanings.** `GET` reveals the value at read time, `DEL`/`UNLINK` removes the key per Redis semantics, and `TTL`/`PTTL` exposes current expiration metadata with `-2`, `-1`, and non-negative states. No command alone proves business data is fresh, enforces access control, or creates a cross-system transaction between Redis and the database.

In **DATA_CACHING**, write cache values paired with TTLs at write time, invalidate after source commit, separate cache errors from MISS/NOT_FOUND, and avoid uncontrolled scanning/deletion. When using **Caffeine L1, Redis L2, and Spring Cache**, account for per-JVM copies, late loaders, independent TTLs, eviction, and Redis Cluster. Redis-side atomic operations help, but the final correctness boundary remains the authoritative source and data versions.

**Using GET, DEL/UNLINK, and TTL/PTTL properly does more than speed up a system: it explains precisely why a key exists, vanishes, or outlives expectations, and eliminates hard-to-reproduce cache bugs across concurrent processes.**
