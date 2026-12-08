# Distinguishing Expiration, Memory Eviction, and Explicit Deletion in Redis

When reading a Redis key and receiving a non-existent result, an application usually only knows that **the data is no longer accessible**. However, there are at least three important causes: the key **expired** due to TTL, the key was **evicted** to free memory, or the key was **explicitly deleted** by a command from an application or operator.

These three mechanisms differ in **trigger condition, control authority, execution timing, TTL interaction, metrics, and recovery**. Distinguishing them accurately is especially important when using Redis as a cache, or to store sessions, OTP codes, counters, String/Hash/Set/Sorted Set data, queues, or Streams processing state. A `GET` returning `nil` **does not by itself tell you why the key disappeared**.

This lesson belongs to the **Data Expiration** chapter of the Redis module, aiming to help design and operate key lifecycle policies aligned with Java applications, Redis persistence, replication, and memory limits.

## 1. The Big Picture

| Mechanism | Trigger condition | Who decides? | Requires TTL? | Notable observables |
| --- | --- | --- | --- | --- |
| **Expiration** | Key has passed its configured expiration timestamp | TTL rules and Redis's clock | **Yes** (on that key) | **expired_keys** counter may increase; **expired** event if keyspace notifications are enabled |
| **Eviction** | Redis needs to free memory due to **maxmemory** limit, per **maxmemory-policy** | Redis memory management policy | **Depends on policy** | **evicted_keys** increases; **evicted** event if enabled |
| **Explicit deletion** | Client or administrative action sends a delete/replace command | Application, job, administrator, or ops workflow | **No** | Return value of **DEL**, **UNLINK**, business logs; corresponding events if enabled |

~~~mermaid
flowchart TD
    A["Redis key no longer exists"] --> B{"Why?"}
    B --> C["Expiration: TTL elapsed"]
    B --> D["Eviction: maxmemory pressure"]
    B --> E["Explicit deletion: application or admin"]
    C --> F["TTL/clock; passive + active expiration"]
    D --> G["maxmemory-policy; evicted_keys"]
    E --> H["DEL, UNLINK, GETDEL, rename or replace key"]
    F --> I["GET/EXISTS may see the key is gone"]
    G --> I
    H --> I
~~~

**Design principle:** TTL is only a maximum lifetime when the key is not acted upon by other mechanisms. A key with a 30-minute TTL can still **disappear earlier** due to eviction, a `DEL` command, data replacement, or operational incidents.

## 2. Expiration: Time-Based Lifecycle

### 2.1. Attaching a TTL or Expiration Timestamp

Common approaches:

~~~redis
SET cache:product:42 '{"name":"Keyboard"}' EX 300
EXPIRE session:42 1800
PEXPIRE temp:job:17 1500
EXPIREAT legacy:42 1900000000
~~~

- **SET ... EX 300**: sets a String with a 300-second lifetime.
- **EXPIRE key 1800**: sets a 1,800-second lifetime on an existing key.
- **PEXPIRE key 1500**: sets a 1,500-millisecond lifetime.
- **EXPIREAT key timestamp**: sets an absolute expiration timestamp as a Unix timestamp in **seconds**; **PEXPIREAT** uses milliseconds.

If you set a past expiration timestamp or give `EXPIRE`/`PEXPIRE` a non-positive duration, Redis can delete the key immediately. The corresponding `EXPIRE` command typically returns **1** if an expiration was set on an existing key, or **0** if no key exists to update.

Reading remaining lifetime:

~~~bash
redis-cli TTL cache:product:42
redis-cli PTTL cache:product:42
redis-cli EXPIRETIME cache:product:42
~~~

**EXPIRETIME** returns the Unix expiration timestamp in seconds (supported from Redis 7.0); on older versions, use **TTL/PTTL**. TTL measurements change in real time, so do not expect two reads to return the exact same number.

| TTL/PTTL result | Meaning |
| --- | --- |
| Non-negative integer | Remaining time: TTL in seconds, PTTL in milliseconds |
| **-1** | Key exists but has no expiration |
| **-2** | Key does not exist at check time |

### 2.2. When Does a Key Expire?

Redis stores the expiration timestamp without needing a separate timer per key. There are two main mechanisms:

1. **Passive/lazy expiration**: when a command accesses a key, Redis checks whether it has expired. If so, the key is treated as non-existent and can be deleted right then.
2. **Active expiration**: Redis periodically samples keys with expirations to remove overdue keys even when no client accesses them.

For example, a key with a 5-second TTL untouched for 20 seconds: from an access standpoint after 20 seconds, the key **has expired**. However, Redis might not have freed all of the key's memory right at the 5th second if active expiration has not reached it yet. A `GET` can also trigger passive expiration.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Redis as Redis
    App->>Redis: SET demo:otp 123456 EX 5
    Redis-->>App: OK
    Note over Redis: Expiration timestamp is stored
    Note over Redis: After more than 5 seconds
    App->>Redis: GET demo:otp
    Redis->>Redis: Check whether deadline passed
    Redis-->>App: nil (key expired)
~~~

**Do not confuse logical expiration time with physical memory reclamation time.** TTL reaching 0 does not guarantee the process RSS drops immediately.

### 2.3. How TTL Changes When Updating a Key

Some value-update operations **preserve TTL**, while others **replace or clear TTL**. This is a frequent source of bugs when building caches.

~~~bash
redis-cli SET lab:expire:counter "1" EX 120
redis-cli INCR lab:expire:counter
redis-cli TTL lab:expire:counter
# TTL still counts down from ~120 seconds
~~~

**INCR** updates the value of an existing key without removing its expiration. In-place edits such as **HSET** on an existing Hash also normally keep the key-level TTL.

Conversely:

~~~bash
redis-cli SET lab:expire:counter "new-value"
redis-cli TTL lab:expire:counter
# (integer) -1
~~~

**SET** overwriting a value drops the existing TTL by default. To keep the TTL during `SET` on supported Redis versions, use:

~~~redis
SET lab:expire:counter "new-value" KEEPTTL
~~~

With **PERSIST**, Redis intentionally **removes the expiration** without **deleting the key**:

~~~bash
redis-cli PERSIST lab:expire:counter
redis-cli TTL lab:expire:counter
# -1 if the key still exists
~~~

**PERSIST does not delete data.** It makes the key have no TTL.

### 2.4. Limits of Expiration

- Expiration is time-based, independent of whether Redis is short on RAM.
- **`maxmemory-policy noeviction`** does not prevent keys past their TTL from expiring.
- TTL can be changed by `SET`, `RENAME`, `COPY`, `EXPIRE`/`PEXPIRE`, or business logic.
- Expiration points are stored as timestamps, so the system clock can affect expiration behavior, especially when adjusting server time.
- Using TTL for sessions, OTPs, or access grants must be paired with business-layer authorization checks rather than assuming the key is guaranteed to survive for the full TTL.

## 3. Eviction: Reclaiming Keys Under Memory Limits

### 3.1. maxmemory and maxmemory-policy

Eviction relates to the memory limit Redis is configured to use for its dataset:

~~~conf
maxmemory 1gb
maxmemory-policy allkeys-lru
~~~

- **maxmemory**: threshold Redis uses to decide when to enforce memory policy.
- **maxmemory-policy**: how Redis reacts when memory usage hits the threshold; it can evict keys via an algorithm or reject operations needing additional memory.

For example, Redis has **maxmemory 1gb** and policy **allkeys-lru**. When needing to free memory to keep processing writes, Redis can pick keys least recently used via approximate LRU and remove them. An evicted key might still have a very long TTL or **no TTL at all**.

An important point: **`maxmemory` is not a hard cap on total process or OS RAM**. Memory regions for replication buffers, AOF, client buffers, overhead, and allocator behavior have their own characteristics. Monitor Redis **`INFO memory`** and actual host/container memory; never set `maxmemory` equal to 100% of available RAM.

### 3.2. Common Policies

| Policy | Eligible key set | Selection rule |
| --- | --- | --- |
| **noeviction** | Does not proactively evict keys to make room | When out of memory capacity, certain write commands can be rejected with an OOM error. |
| **allkeys-lru** | All keys | Prefers approximate least recently used keys. |
| **allkeys-lfu** | All keys | Prefers approximate least frequently used keys. |
| **allkeys-random** | All keys | Selects randomly. |
| **volatile-lru** | Only keys with a TTL set | Approximate LRU among keys with TTL. |
| **volatile-lfu** | Only keys with a TTL set | Approximate LFU among keys with TTL. |
| **volatile-random** | Only keys with a TTL set | Random selection among keys with TTL. |
| **volatile-ttl** | Only keys with a TTL set | Prefers keys closest to expiration, using an approximate algorithm. |

The **allkeys** policies can evict even keys **without a TTL**. The **volatile** policies can only pick keys with an expiration; if not enough eligible keys exist, commands requiring additional memory can fail with **OOM**.

**`volatile-ttl` is not expiration.** Even if a key still has 5 minutes until expiration, Redis can **evict it early** to free RAM.

### 3.3. Consequences for Application Data

Consider three keys:

~~~text
cache:product:42  -> 10-minute TTL
session:abc       -> 30-minute TTL
settings:current  -> no TTL
~~~

With **allkeys-lru**, all three keys can be selected when Redis needs to evict. There is no guarantee that **settings:current** is retained merely because it lacks a TTL.

With **volatile-lru**, only the two keys with TTLs are eviction candidates. That **does not guarantee safety for sessions**, because sessions also carry a TTL and can be evicted before 30 minutes.

With **noeviction**, Redis will not evict keys to free RAM, yet still enforces expiration when TTLs lapse and still allows explicit deletion commands. Conversely, writes needing more memory can fail with errors when exceeding the limit.

### 3.4. Why Increasing maxmemory Does Not Solve Everything

If Redis stores authoritative data (e.g., balances, order completion state, non-recreatable counters) while still configured with **allkeys-lru**, the system risks unexpected business data loss. Increasing `maxmemory` only reduces probability within a certain load range; it does not change eviction semantics.

Classify data clearly:

- **Rebuildable caches**: can use `allkeys-lru`/`lfu`, combined with TTL and cache-miss handling.
- **Business data needing stable retention**: consider `noeviction` alongside capacity management and durability; a durable primary data store may be needed as the source of truth.
- **Mixed workloads**: consider separating Redis deployments or structuring architecture so eviction policies do not interfere across data classes.

Never use TTL as protection against eviction; both mechanisms can act on the same key.

## 4. Explicit Deletion: DEL, UNLINK, and Related Operations

### 4.1. DEL: Immediate Logical Deletion

~~~redis
DEL key [key ...]
~~~

**DEL** deletes one or more existing keys. The return value is the **number of keys actually deleted**, not the number of keys passed in.

~~~bash
redis-cli SET lab:delete:a alpha EX 300
redis-cli SET lab:delete:b beta

redis-cli DEL lab:delete:a lab:delete:b lab:delete:missing
# (integer) 2

redis-cli EXISTS lab:delete:a
# (integer) 0
~~~

`DEL` requires neither a TTL nor memory pressure in Redis. Users, applications, or admin tools directly decide when deletion happens.

A `DEL` command performs logical key deletion atomically in Redis. Freeing very large data objects can take time; details depend on lazy-freeing configuration and data types.

### 4.2. UNLINK: Remove from Keyspace, Free Memory in Background

~~~redis
UNLINK key [key ...]
~~~

**UNLINK** immediately unlinks the key reference from the keyspace while allowing Redis to free the value's memory on a background thread when appropriate. The command returns the number of unlinked keys.

~~~bash
redis-cli HSET lab:delete:hash field1 value1 field2 value2
redis-cli UNLINK lab:delete:hash
# (integer) 1

redis-cli EXISTS lab:delete:hash
# (integer) 0
~~~

From the application's perspective, the key is gone immediately after a successful `UNLINK`, though physical memory may not be reclaimed right away. This helps when removing huge Lists/Hashes/Sets/Sorted Sets while limiting cleanup time on the main execution thread.

**`UNLINK` is not eviction**: it is explicit deletion requested by a client, not driven by `maxmemory` algorithms.

### 4.3. GETDEL and Deletion as a Side Effect

Since Redis 6.2, **GETDEL** reads a String value and deletes the key in a single atomic operation:

~~~bash
redis-cli SET lab:delete:one-time "secret-once" EX 60
redis-cli GETDEL lab:delete:one-time
# "secret-once"

redis-cli GET lab:delete:one-time
# (nil)
~~~

`GETDEL` applies directly only to **Strings**; calling it on incompatible types returns `WRONGTYPE`. It is useful for consuming a one-time code or token, though timeout results must be handled carefully: the application might not receive the response even though the code was already deleted.

Other operations can also make a key name vanish or replace an old value:

- **RENAME source destination**: source disappears and destination is replaced if it already existed; this is a **rename** (and possible overwrite), and should not all be interpreted as an application `DEL`.
- **SET key new-value**: overwrites the value; without an option to preserve TTL, it usually clears the old TTL, though **the key itself does not disappear**.
- **FLUSHDB/FLUSHALL**: bulk-deletes keys in a database or across all databases; especially dangerous in shared environments.
- **XDEL**, **HDEL**, **SREM**, **ZREM**: delete items inside a data structure; they do not necessarily delete the entire key. Some commands can make the key disappear once the structure becomes empty, depending on data type and command.

When investigating, distinguish **deleting the whole key** from **deleting a single field/member/message**, as they carry different business consequences.

## 5. Comparing Across Time and Memory

Suppose initially there are three keys:

~~~text
A = cache:user:42, 60-second TTL, small size
B = cache:feed, 600-second TTL, large size
C = config:theme, no TTL
~~~

Three independent scenarios:

**Scenario 1 — expiration:** Redis has no RAM pressure and no client deletes keys. After more than 60 seconds, `GET A` returns `nil` because `A` expired. `B` and `C` may still exist. `A`'s memory may be reclaimed by active expiration or on access.

**Scenario 2 — eviction:** Redis is configured with `maxmemory` and `allkeys-lru`, and RAM pressure increases after 10 seconds. `B` or `C` **can be evicted before `B`'s TTL expires**; `A` can also be chosen. The algorithm and access patterns determine which key is removed, not TTL alone.

**Scenario 3 — explicit deletion:** The application sends `DEL C` at second 5. `C` disappears despite having no TTL and no RAM shortage. There is no basis to attribute this to expiration or eviction.

| Attribute | Expiration | Eviction | Explicit deletion |
| --- | --- | --- | --- |
| When it can occur | After the key's deadline | When Redis enforces `maxmemory` policy | When delete/replace command executes |
| Can it happen before TTL expires? | No, under active TTL rules | **Yes** | **Yes** |
| Can it remove a key with no TTL? | No, unless a TTL is later attached | **Yes**, with `allkeys` policies | **Yes** |
| Does `GET nil` reveal the cause? | No | No | No |
| Useful direct server counter | **expired_keys** | **evicted_keys** | No single equivalent `INFO` counter covering all app deletions |
| Automatically restored by TTL? | No | No | No |

A key miss can also happen for many other reasons: the key never existed, wrong database, wrong namespace, initialization failure, failover with unreplicated writes, or the application itself reading the wrong key. Do not assign a cause from a single `GET`.

## 6. Reading Metrics to Distinguish Expiration and Eviction

Commonly used commands:

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli TTL cache:product:42
redis-cli EXISTS cache:product:42
~~~

Notable fields in **INFO stats**:

| Field | Meaning | Usage |
| --- | --- | --- |
| **expired_keys** | Number of keys Redis removed due to expiration over counter lifetime | Watch **growth over time** when TTL keys expire. |
| **evicted_keys** | Number of keys evicted under memory policy | If increasing, investigate RAM pressure and `maxmemory-policy`. |
| **keyspace_hits** | Successful key lookups per Redis's metric definition | Track cache hit trends. |
| **keyspace_misses** | Key lookups not finding the key per Redis's metric definition | Do not immediately assume misses came from TTL, eviction, or `DEL`. |
| **total_commands_processed** | Total commands processed | Provides traffic context. |

In **INFO memory**, examine **`used_memory`**, **`used_memory_peak`**, **`maxmemory`**, **`maxmemory_policy`**, along with overhead and RSS metrics to assess memory pressure. In **INFO keyspace**, stats like key counts, keys with expires, and `avg_ttl` are per-database aggregates, not per-key logs.

Example:

~~~text
expired_keys:120000
evicted_keys:350
keyspace_misses:45000
~~~

These numbers are **cumulative counters**, not proof that 350 keys were evicted in the last minute or that every miss came from those keys. Compute deltas between measurement points, noting that counters reset when Redis restarts.

### 6.1. Interpreting Metric Deltas

Suppose over 5 minutes:

~~~text
expired_keys: 120000 -> 120900  (increased by 900)
evicted_keys:    350 ->    350  (unchanged)
~~~

This shows clear expiration activity during that window, with **no evidence of new eviction via the counter**. If one specific key vanished, server-wide metrics alone still cannot prove the exact cause for that specific key.

Conversely:

~~~text
expired_keys: 120900 -> 120920  (increased by 20)
evicted_keys:    350 ->   1680  (increased by 1330)
~~~

Significant eviction is happening; inspect `maxmemory`, write throughput, key types, and memory policy. Some misses could still be from expiration or explicit deletion.

## 7. Tracking Events with Keyspace Notifications

Redis supports **keyspace notifications** to emit messages when certain events occur. These events can help distinguish expiration, eviction, and certain explicit deletions.

Example on **local/staging Redis**, enabling keyevent notifications:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egxe
~~~

In the string **Egxe**:

- **E**: enables the keyevent channel group.
- **g**: generic commands such as certain deletions.
- **x**: expiration events.
- **e**: eviction events.

Open a subscriber connection:

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

In another connection, try:

~~~bash
redis-cli SET lab:event:ttl expire-me EX 2
redis-cli SET lab:event:delete delete-me
redis-cli DEL lab:event:delete
~~~

Once **`lab:event:ttl`** expires, Redis can publish an **`expired`** event when expiration actually detects and processes the key. `DEL` publishes the corresponding delete event if that notification group is supported and enabled.

**Critical limitations:**

1. Notifications use real-time Pub/Sub; they are **not a durable log**. Disconnected subscribers miss events.
2. **`expired`** events can fire **later than when TTL hits 0** because they depend on when Redis actually deletes the key.
3. On managed Redis, **`CONFIG SET`** or keyspace notifications may be restricted.
4. Enabling notifications adds processing overhead; subscribe only to needed groups and load-test first.
5. Key names in events can carry sensitive data; restrict subscriber permissions and avoid uncontrolled logging.

Therefore, **do not build mandatory business workflows solely on `expired`/`evicted`/`del` events**. If guaranteed processing is needed, consider writing business events to Redis Streams or a durable queue by design, with acknowledgments and recovery mechanisms.

## 8. TTL and Eviction in Cache Design

### 8.1. TTL Is a Refresh Policy; Eviction Is a Capacity Policy

A product cache might set:

~~~redis
SET cache:product:42 '{"price":199000}' EX 300
~~~

A 300-second TTL limits data staleness. When the key expires, the app reads from the source of truth (e.g., database) and rebuilds the cache. If Redis uses `allkeys-lru`, the key can still be evicted **after just 20 seconds** due to RAM shortage.

Cache read flow:

~~~mermaid
flowchart TD
    A["Application GET cache:product:42"] --> B{"Value present?"}
    B -->|Yes| C["Return cached data"]
    B -->|No| D["Read from source database"]
    D --> E{"Data found?"}
    E -->|Yes| F["Write back to cache with suitable TTL"]
    E -->|No| G["Return not found / controlled negative cache"]
    F --> H["Return data to client"]
~~~

Applications should handle valid cache misses regardless of whether they stem from expiration, eviction, or explicit deletion. If many concurrent requests miss a hot key simultaneously, consider **cache stampede** protections, single-flight, TTL jitter, or coordination locks to avoid overwhelming the database.

### 8.2. Choosing maxmemory-policy Based on Redis's Role

- **Redis dedicated solely to rebuildable caches**: `allkeys-lru`/`allkeys-lfu` are often solid options depending on access patterns.
- **Redis holding state that cannot be easily recreated**: consider `noeviction` or a durable storage architecture, monitoring capacity and write errors.
- **Redis holding both caches and critical state**: with one eviction policy per instance, consider separating workloads; one policy rarely satisfies both needs.

Choosing **`volatile-lru`** does not automatically solve the problem if the application attaches TTLs to both caches and important sessions: both remain eligible for eviction.

### 8.3. TTL Jitter and Clustered Expirations

If millions of keys are created simultaneously with identical TTLs, they can expire together, triggering a huge burst of cache misses and downstream database load. Add reasonable business-permitted TTL variance, e.g., target TTL 300 seconds ± 30 seconds for product caches.

Never add jitter to TTLs of **OTPs**, security tokens, or data with strict deadlines if doing so violates business timing requirements. Here, TTL must remain exact.

## 9. Session Data, Coordination Locks, and Early Data Loss Risks

### 9.1. A Session with TTL Is Not Guaranteed to Survive Until TTL Ends

Example:

~~~redis
SET session:abc '{"userId":42}' EX 1800
~~~

The application might expect a session to stay alive up to 30 minutes. Yet if Redis uses `allkeys-lru` or `volatile-lru`, the session can be evicted before 30 minutes under RAM pressure. For sessions requiring reliable retention, do not rely solely on TTL to guarantee surviving the full 30 minutes; evaluate eviction policy, availability, and authentication sources.

Conversely, on logout, sending:

~~~redis
DEL session:abc
~~~

is **intentional session revocation**, rather than waiting for TTL. Explicit deletion is necessary when access must be invalidated immediately; distributed systems must also consider how revocation propagates across all authentication components.

### 9.2. Distributed Locks and Risk of Deleting Another Client's Lock

Coordination locks often use:

~~~redis
SET lock:order:42 request-A NX PX 30000
~~~

A 30-second TTL lets the lock self-release if its holder stops running. However, if task A runs longer than 30 seconds, the lock can expire; B acquires a new lock with token B. If A then calls **`DEL lock:order:42`** unconditionally, A can mistakenly delete B's active lock.

To reduce this risk, deletion must **compare the ownership token** on Redis in a single atomic operation, e.g., via Lua:

~~~lua
-- KEYS[1]: key name
-- ARGV[1]: random token generated by client for this lock acquisition
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The script deletes only if the current token matches the caller's token. This is only part of distributed lock design: you also need to handle TTL expiring mid-task, fencing tokens if downstream resources must reject stale writers, and failover semantics.

A distributed lock should also never live in an environment whose eviction policy can arbitrarily drop keys. **Eviction can make two workers both believe they hold the lock** when coordination relies purely on key presence.

### 9.3. Streams and Critical Data

When using Redis Streams for event queues, distinguish **deleting the Stream key**, **deleting an entry with `XDEL`**, and **trimming entries with `XTRIM`**. Losing entries due to explicit trimming differs from the whole key expiring. If the instance runs `allkeys-lru`, the Stream key itself can be evicted under memory policy, causing data loss that consumer groups cannot recover automatically.

Hence, workloads with critical data need appropriate memory policies, persistence, replication, and backups rather than relying solely on `XREADGROUP`/`XACK` read loops.

## 10. How Do Redis Replication, Persistence, and Failover Relate?

Expiration, eviction, and deletion are mutations to the Redis keyspace. When a primary performs deletion, those effects propagate to replicas and persistence mechanisms according to version/configuration semantics.

### 10.1. Expiration and Replicas

A Redis primary typically drives expiration: once a key is determined expired and deleted, that change propagates to replicas. Replicas may be aware of key expirations for reads and state handling, but do not assume each replica independently fires the exact same expiration events at the exact same instant as the primary.

This matters when observing notifications or metrics across different nodes: counters and event emission times need not align to the millisecond between primary and replica.

### 10.2. Persistence Is No Reason to Confuse Mechanisms

- **RDB/AOF** recover data according to configured durability levels, which does not mean a key removed by `DEL`/eviction/expiration will reappear after a normal restart.
- **Replication** provides copies for availability, and replication reflects confirmed delete operations as well.
- **Failover and incomplete synchronization** can cause applications to observe unexpected state; not every missing key can be blamed on TTL or eviction.

For data requiring auditing or recovery, maintain a source-of-truth database, backups, and reconciliation processes. Redis cache misses and delete commands are not a complete business audit log.

## 11. Avoiding Wrong Conclusions When Diagnosing Missing Data

A useful investigation workflow:

1. **Confirm the exact key and target Redis node/database**. Check namespace, hash tags, deployment, connection routing, and running code version.
2. **Inspect state at observation time** with `EXISTS`/`TYPE`/`PTTL`. If the key is already gone, `TTL` returns **-2**; do not infer past cause from that alone.
3. **Check `INFO stats` trends**: `expired_keys` and `evicted_keys` during the incident window. These are instance-wide metrics, not per-key traces.
4. **Cross-check `INFO memory` and `CONFIG GET maxmemory/maxmemory-policy`**. If `evicted_keys` rises alongside RAM pressure, eviction is a top suspect.
5. **Audit explicit deletion paths**: logout, cache invalidation, cleanup jobs, `DEL`/`UNLINK`, renames, flushes, or conditional operations.
6. **Review app logs and deploy/failover timelines**: check retries, timeouts, cron jobs, migrations, and TTL policy changes.
7. **If per-key attribution is required**, add business tracing (request ID, deletion source, expected expiration) or a durable event log by design.

Three example scenarios:

| Symptom | What can be inferred | What cannot yet be concluded |
| --- | --- | --- |
| `GET` returns `nil`, `TTL` returns `-2`, `expired_keys` rose sharply | Expiration activity occurred on the instance | That this specific key definitely expired |
| `GET` returns `nil`, `evicted_keys` rose rapidly, `used_memory` near limit | Eviction pressure exists | That this specific key was evicted without direct logs |
| After logout, session disappears and logs show `DEL` succeeded | Explicit deletion is a reasonable explanation | No need to assume Redis memory pressure |
| Key without TTL disappears under `allkeys-lru` | Eviction is possible | Expiration, when the key never had a TTL attached |
| TTL was 120s remaining, key missing minutes later | May have been deleted, evicted, or had TTL changed | That initial TTL was an absolute existence guarantee |

**Note on timing:** if the app reads `PTTL` at T1 and the key disappears by T2, another client could have changed TTL, overwritten, renamed, or deleted the key between T1 and T2. Never treat a snapshot at T1 as an immutable truth.

## 12. Java Application Example: Handling Cache Misses Properly

A Spring Boot application using Spring Data Redis may set TTLs when writing caches. Still, it must handle missing keys without needing to know the exact cause right away.

Illustrative example with **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;
import java.util.function.Supplier;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String getOrLoad(long productId, Supplier<String> databaseLoader) {
        String key = "cache:product:" + productId;
        String cached = redis.opsForValue().get(key);

        if (cached != null) {
            return cached;
        }

        // Miss may be due to never cached, expiration, eviction, or DEL.
        String loaded = databaseLoader.get();

        if (loaded != null) {
            redis.opsForValue().set(key, loaded, Duration.ofMinutes(5));
        }

        return loaded;
    }

    public void invalidate(long productId) {
        redis.delete("cache:product:" + productId);
    }
}
~~~

In this example:

- **`getOrLoad`** treats a key miss as normal and reloads from the data source.
- Upon successful load, **`set(..., Duration.ofMinutes(5))`** attaches a TTL to the cache entry.
- **`invalidate`** explicitly deletes when business logic knows product data changed.

**Limitations of this example:** concurrent misses can query the database simultaneously and overwrite the cache in an undesirable order; production implementations may need cache-stampede protection, versioning, or business-level atomicity. Do not use this reload pattern for Redis data that serves as the **sole source of truth**, because once lost it cannot be rebuilt from a database.

### 12.1. Logging Deletion Actions Without Leaking Data

During invalidation, logs can record request ID, resource type, business reason, timestamp, and delete command outcome. Avoid logging full session tokens, OTPs, connection strings, or sensitive payloads.

When `DEL` returns `0`, do not immediately conclude deletion failed: the key may have already expired, been evicted, or been deleted earlier by another worker. Invalidation APIs should usually be idempotent: deleting an already absent key fulfills the goal of "ensuring the key is gone".

## 13. Controlled Practice on Local Redis

The steps below are for a **dedicated local or staging Redis instance**. Never alter `maxmemory`, eviction policies, or keyspace notifications on production just to experiment.

### Step 1 — Observe Expiration

~~~bash
redis-cli SET lab:expire:short value EX 3
redis-cli TTL lab:expire:short
redis-cli GET lab:expire:short
~~~

Wait more than 3 seconds, then run:

~~~bash
redis-cli GET lab:expire:short
redis-cli PTTL lab:expire:short
redis-cli INFO stats
~~~

Expect `GET` to return `nil`, `PTTL` to return `-2`, and the `expired_keys` counter to increment once Redis detects and removes the expired key. Do not expect physical memory to drop right when TTL hits 0.

### Step 2 — Observe DEL and UNLINK

~~~bash
redis-cli SET lab:delete:one 1
redis-cli SET lab:delete:two 2

redis-cli DEL lab:delete:one lab:delete:missing
# Usually returns 1 if only key one existed.

redis-cli UNLINK lab:delete:two
# Usually returns 1.

redis-cli EXISTS lab:delete:one lab:delete:two
# 0 when both are gone.
~~~

Explain why keys without a TTL can still be deleted and why `UNLINK` can reclaim memory after the key vanishes from the keyspace.

### Step 3 — Compare noeviction and allkeys-lru Using a Model

Suppose an instance has **`maxmemory` 100 MB** and **`maxmemory-policy noeviction`**. When writes exceed capacity, writes needing more memory can return OOM; keys can still expire when their TTL ends.

If switched to **`allkeys-lru`** on an isolated instance, Redis can evict keys via approximate LRU to free space. Create a table describing what could happen to:

~~~text
lab:cache:a      TTL = 60 seconds
lab:cache:b      TTL = 600 seconds
lab:config       TTL = -1
~~~

Discuss: under both policies, which keys are eligible for eviction? Which keys can still expire? Why is `TTL=-1` not a guarantee against eviction?

To **test empirically**, spin up a dedicated test Redis instance and load data safely; record **`INFO memory`**, **`INFO stats`**, memory-pressure timing, and key counts before/after. Never intentionally push production Redis out of memory.

### Step 4 — Monitor Events

On a test Redis instance, enable **`Egxe`** notifications, open a subscriber with `PSUBSCRIBE`, and trigger both a `DEL` and an expiration. Record the observed events and explain why a late-connecting subscriber cannot replay previously emitted events.

### Step 5 — Operational Scenario

An API receives "session not found" errors even though sessions are created with a 30-minute TTL. Redis uses **`volatile-lru`**, and during the incident **`evicted_keys`** climbed sharply.

Answer:

1. Why could a session with a 30-minute TTL vanish after just 5 minutes?
2. What does **`TTL=-2`** on the current session tell you, and what does it not tell you?
3. What additional metrics and logs should be checked to distinguish eviction from logout/`DEL`?
4. How should the architecture or policy change if sessions must be protected from eviction?
5. When switching the policy to `noeviction`, what kind of errors must the application handle when memory fills up?

### Self-Assessment Questions

1. Does Redis configured with **`noeviction`** still delete keys when TTL expires? Explain.
2. What is the difference between **`expired_keys`** and **`evicted_keys`**?
3. If `GET` returns `nil`, can you conclude the key definitely expired due to TTL?
4. How do **`DEL`** and **`UNLINK`** differ in when the key disappears and when memory is freed?
5. Why can **`allkeys-lru`** remove a key that has no TTL?
6. Why can **`volatile-ttl`** cause a key to vanish earlier than its expected TTL?
7. How can a plain **`SET key value`** command change a key's TTL?
8. Why are keyspace notifications insufficient as an audit system for mandatory events?
9. When releasing a distributed lock, why should you avoid calling `DEL` unconditionally if the lock may have expired?
10. If `expired_keys` increases, can you conclude all recent cache misses were caused by expiration?

**Key takeaways:** **Expiration** is removing data because its time limit elapsed, **eviction** is Redis choosing keys to remove under memory-shortage policy, and **explicit deletion** is action from explicit commands. These mechanisms can coexist and produce the exact same `GET nil` outcome. When designing Redis for caches, sessions, transactional state, and Java applications, align TTL and `maxmemory-policy` with data roles, write code that handles key misses, and track metrics plus business traces sufficient to explain why keys disappear.
