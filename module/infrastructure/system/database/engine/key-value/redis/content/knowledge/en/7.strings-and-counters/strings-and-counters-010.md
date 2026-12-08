# Expiring Counters and Sequence Generators in Redis

A Redis counter can solve two very different problems: **counting activity within a time window** (e.g., 100 requests/minute) and **issuing non-duplicate sequence numbers across concurrent requests** (e.g., order-processing sequence numbers). Both commonly rely on **`INCR`**, yet their requirements for expiration, atomicity, retries, and durability differ dramatically.

This lesson belongs to the **Strings and Counters** chapter of the Redis module. It connects key design, Strings, TTLs, caching, transactions, Redis Cluster, and Java clients to concrete operational needs: preventing leaked eternal counters from forgotten TTLs, avoiding accidental window extensions, preventing double-counting on retries, and avoiding duplicate IDs after key deletion or unpersisted data loss.

## 1. Two Purposes, Two Lifecycle Policies

| Criterion | Expiring Counter | Sequence Generator |
| --- | --- | --- |
| Examples | Requests per minute, OTP attempts in 15 minutes, hourly cache hits | Task IDs, ticket numbers, ID ranges allocated to workers |
| Typical key | Scoped by entity and time window | Scoped by sequence namespace |
| Expiration | **Has TTL**, aligned with business rules | Typically **no TTL**; must be protected from deletion/eviction |
| On expiration | Can restart from 0 in a fresh window | **Must never reset accidentally**, or duplicate numbers may be issued |
| Minimum atomicity | Increment and set TTL without a race gap | Each issued number must be an atomic increment |
| Retry after timeout | May double-count an attempt | May burn extra numbers or issue a fresh number for the same request |
| Durability need | Depends on whether counts can be reconstructed | High if issued numbers act as mandatory unique identifiers |

A String key in Redis can store an integer string and be updated directly via increment/decrement commands. When implementing a counter, **never use `GET` → add in Java → `SET`**, because two clients can read the same number and overwrite each other's updates.

~~~mermaid
flowchart TD
    A["Need Redis for counting?"] --> B{"What is the goal?"}
    B -->|Time-windowed counting| C["Design windowed keys, TTL, cache-miss handling"]
    B -->|Issuing sequence numbers| D["Use INCR/INCRBY; protect keys and issued state"]
    C --> E["Increment and assign TTL atomically"]
    D --> F["Evaluate retries, persistence, failover, and duplicate risk"]
~~~

## 2. String Commands for Counters

### 2.1. `INCR`, `DECR`, `INCRBY`, and `DECRBY`

~~~bash
redis-cli DEL lab:counter:views

redis-cli INCR lab:counter:views
# (integer) 1

redis-cli INCR lab:counter:views
# (integer) 2

redis-cli INCRBY lab:counter:views 5
# (integer) 7

redis-cli DECR lab:counter:views
# (integer) 6

redis-cli DECRBY lab:counter:views 2
# (integer) 4

redis-cli GET lab:counter:views
# "4"
~~~

These commands operate on **String values representing 64-bit signed integers**:

- **`INCR`** adds 1; **`DECR`** subtracts 1.
- **`INCRBY key n`** adds integer `n`; **`DECRBY key n`** subtracts `n`.
- A nonexistent key is treated as starting at **0**.
- Redis returns an error if the String value is not a valid integer or if the result overflows 64-bit signed bounds.
- The return value is the new post-operation integer. Each command executes atomically on the Redis server.

Negative values are allowed; the application must decide whether negative counts are valid. For example, an inventory counter cannot rely on `DECR` alone to stay non-negative: it must check the precondition and decrement in a single atomic operation (typically via Lua).

### 2.2. `SET`, `SETNX`, `EXISTS`, and `TTL`

~~~bash
redis-cli SET lab:counter:attempts 0 EX 900
redis-cli INCR lab:counter:attempts
redis-cli TTL lab:counter:attempts
~~~

**`SET ... EX 900`** initializes the key with a 15-minute TTL, and subsequent **`INCR`** calls **preserve the existing TTL**. Watch out for:

~~~bash
redis-cli SET lab:counter:attempts 0
redis-cli TTL lab:counter:attempts
# (integer) -1: key exists but has no TTL
~~~

A plain **`SET key value`** replaces the value and **clears the old TTL** unless an option such as **`KEEPTTL`** is used. Never carelessly re-initialize an active counter with `SET`.

Return values from **`TTL key`** and **`PTTL key`**:

| Result | Meaning |
| --- | --- |
| Non-negative number | Remaining lifetime: seconds or milliseconds |
| **-1** | Key exists but **has no TTL** |
| **-2** | Key **does not exist** |

These reflect state **at observation time** and do not tell you whether a missing key was deleted, evicted, or expired via TTL.

### 2.3. `INCR` Does Not Set a TTL Automatically

~~~bash
redis-cli DEL lab:counter:orphan
redis-cli INCR lab:counter:orphan
redis-cli TTL lab:counter:orphan
# (integer) -1
~~~

The key was created without an expiration. If an app creates millions of keys per request ID while forgetting to attach a TTL, they accumulate indefinitely. Once Redis hits **`maxmemory`**, accumulated keys trigger eviction or OOM errors depending on **`maxmemory-policy`**.

## 3. Why `INCR` Followed by `EXPIRE` Can Leave Eternal Counters

A common pattern:

~~~text
INCR attempts:user:42
If result == 1 then EXPIRE attempts:user:42 900
~~~

The intent is starting a 15-minute window on the first attempt. However, **`INCR`** and **`EXPIRE`** are two separate commands: if the client crashes or loses connectivity after `INCR` and before `EXPIRE`, the key can persist forever.

~~~mermaid
sequenceDiagram
    participant App as Java client
    participant Redis as Redis
    App->>Redis: INCR attempts:{42}
    Redis-->>App: 1
    Note over App: Process crash / connection lost
    Note over Redis: Key created with TTL = -1
    Note over Redis: Counter may persist indefinitely
~~~

The following scenario also breaks under concurrency when only the increment returning 1 sets the TTL:

~~~text
Client A: INCR -> 1
Client B: INCR -> 2
Client A: dies before EXPIRE
Client B: skips setting TTL because result != 1
~~~

Both requests were counted, yet neither attached a TTL. Checking **`EXISTS`** before `INCR`/`EXPIRE` does not fix the race condition either, because another client can modify the key between commands.

**Rule:** whenever a counter must expire, **increment and assign TTL as one atomic operation**, or adopt key-creation/deployment policies leaving no race gap.

## 4. Assigning TTL Atomically with Lua

Redis executes Lua scripts server-side. A script can increment the counter and assign a TTL in one execution without allowing other clients to interleave.

Example: attach a TTL if the key lacks one; keep the existing TTL if one is already set.

~~~lua
-- KEYS[1] = counter key name
-- ARGV[1] = TTL in milliseconds, must be > 0

local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end

local value = redis.call("INCR", KEYS[1])

-- PTTL = -1 means the key exists without an expiration.
-- INCR already created the key if it was missing.
if redis.call("PTTL", KEYS[1]) == -1 then
    redis.call("PEXPIRE", KEYS[1], ttl)
end

return value
~~~

This script handles both brand-new keys and existing keys missing a TTL. It **does not refresh the TTL** on subsequent calls once a TTL exists. That matches a **"start window from the first call"** policy as long as nothing resets the key unexpectedly.

Example running the script on local Redis (Lua text passed through your tool/client):

~~~bash
redis-cli EVAL "local t=tonumber(ARGV[1]); if not t or t<=0 then return redis.error_reply('bad TTL') end; local v=redis.call('INCR',KEYS[1]); if redis.call('PTTL',KEYS[1])==-1 then redis.call('PEXPIRE',KEYS[1],t) end; return v" 1 lab:counter:lua 900000
# (integer) 1

redis-cli PTTL lab:counter:lua
# close to 900000 ms, counting down over time
~~~

Running `EVAL` again on the same key returns 2, 3, ... while the TTL continues ticking down.

**Conditions to understand:**

1. Script atomicity prevents interleaving from other clients **while the script runs**.
2. Redis **does not automatically roll back earlier writes if a Lua script hits a runtime error mid-execution**. Validate arguments before writing and structure scripts to avoid errors after side effects.
3. Scripts do not prevent durability loss across failovers or weak persistence settings, and a Java timeout does not prove the script did not run.
4. In Redis Cluster, declare all accessed keys in **`KEYS`** and satisfy hash slot rules if accessing multiple keys.
5. Counter TTLs and retention margins must reflect business rules rather than copying an arbitrary constant across all window types.

### 4.1. `EXPIRE NX` Option on Newer Redis Versions

In **Redis 7.0 and later**, **`EXPIRE key seconds NX`** sets a TTL only if the key **does not already have an expiration**. This is useful for avoiding accidental TTL resets.

~~~redis
INCR attempts:{42}
EXPIRE attempts:{42} 900 NX
~~~

Still, **two separate commands** leave a crash window if the client fails right after `INCR`. To execute them contiguously without client interleaving, wrap appropriate commands in **`MULTI/EXEC`** or use a Lua script as above. Never assume pipelining two commands provides atomicity.

### 4.2. Verifying Consistency After Implementation

Verify these test cases in staging:

| Scenario | Expected Outcome |
| --- | --- |
| Key does not exist | `INCR` initializes to 1 and sets a positive TTL |
| Key already has 100s TTL | `INCR` increments without resetting TTL to 900s |
| Key exists with `TTL = -1` | Script heals it by attaching the TTL |
| Input TTL is 0 or negative | Script rejects before writing |
| Stored value is not an integer | `INCR` returns error; script does not add |
| Two clients call script concurrently | Sequential increments; zero lost updates |

## 5. Fixed-Window Counters

Suppose an API caps each user at **100 requests per calendar minute**. Keys can embed the minute:

~~~text
rate:{user42}:20261129T0814
rate:{user42}:20261129T0815
rate:{user42}:20261129T0816
~~~

Each key represents an independent window. Java clients compute the current minute using a consistent clock and increment that minute's key. TTL serves to **garbage-collect keys after the window closes**, while **window boundaries are defined by the key name**.

Example for 60-second minutes:

~~~text
08:14:00 to 08:14:59 -> rate:{user42}:20261129T0814
08:15:00 to 08:15:59 -> rate:{user42}:20261129T0815
~~~

Choosing a 120-second TTL provides a retention buffer after the minute ends, so the script in Section 4 can be invoked with `120000` ms. Because each minute uses a distinct key, counters start cleanly at 0 without waiting for the previous key to expire.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: Increment 08:14 key
    R-->>A: 99
    B->>R: Increment 08:14 key
    R-->>B: 100
    A->>R: Increment 08:14 key
    R-->>A: 101
    Note over A: Reject when count > 100
    Note over R: Minute 08:15 uses a new key
~~~

### 5.1. Interpreting the Request Limit

With **`INCR` first, check `count` afterward**, every request—even rejected ones above the threshold—increments the counter. That fits when counting **attempted requests**.

If business rules count only **accepted requests**, check the limit before incrementing **in one atomic operation**. Lua works well here:

~~~lua
-- KEYS[1]: window key
-- ARGV[1]: allowed request threshold
-- ARGV[2]: cleanup TTL in milliseconds

local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or not ttl or ttl <= 0 then
    return redis.error_reply("bad limit or TTL")
end

local current = tonumber(redis.call("GET", KEYS[1]) or "0")
if not current then
    return redis.error_reply("counter is not numeric")
end

if current >= limit then
    -- If key exists without TTL, heal it before rejecting.
    -- Otherwise a stale capped counter could block forever.
    if redis.call("PTTL", KEYS[1]) == -1 then
        redis.call("PEXPIRE", KEYS[1], ttl)
    end
    return {0, current}  -- rejected, not incremented
end

local count = redis.call("INCR", KEYS[1])
if redis.call("PTTL", KEYS[1]) == -1 then
    redis.call("PEXPIRE", KEYS[1], ttl)
end

return {1, count}       -- allowed, returns new count
~~~

Because Redis runs the script atomically, two requests arriving near the limit cannot both squeeze past the cap. Still, decide explicitly whether **a request failing downstream after passing the check** counts against the quota; that is a business policy, not an automatic Redis property.

### 5.2. Downside of Fixed Windows

A user can send 100 requests at the end of 08:14 and another 100 at the start of 08:15. Within a few seconds straddling the minute boundary, 200 requests succeed even though neither calendar minute exceeded 100.

Therefore, fixed windows **do not guarantee at most 100 requests in every rolling 60-second span**. For true rolling enforcement, consider a sliding-window log, sliding-window counter, or token bucket—each carrying different memory, CPU, and complexity trade-offs.

### 5.3. Clocks and Load Distribution

If Java pods compute keys from local machine clocks, clock skew across pods can route simultaneous requests into different windows. Synchronize clocks and standardize timezone/granularity (typically UTC minutes), or read Redis's server clock via **`TIME`** in an appropriate workflow.

In Redis Cluster, keys shaped **`rate:{user42}:20261129T0814`** hash-tag by user. This helps when multiple keys for the same user must run in one script; **never pool all users under one shared hash tag**, which overloads one shard.

## 6. A 15-Minute Counter Anchored to the First Event

Unlike fixed calendar windows, a key **`attempts:{user42}`** may need to count failed logins for **15 minutes starting from the first failure**, then expire.

### 6.1. First-Event-Anchored Window

- First failure at 08:10:05: value 1, expires around 08:25:05.
- Second failure at 08:12:00: value 2, still expires around 08:25:05.
- Third failure at 08:24:00: value 3, still expires around 08:25:05.
- After 08:25:05: key expires logically; the next failure starts a new window at 1.

The **`INCR` + `PEXPIRE` when missing TTL** script in Section 4 implements this exact policy. Crucially, **do not call `EXPIRE 900` on every request**, or the deadline shifts forward continuously and turns into an inactivity expiration.

### 6.2. Sliding Idle Expiration

Sometimes the rule truly is "keep this counter alive until the user is **inactive for 15 full minutes**." In that case, reset the TTL on every increment:

~~~redis
INCR activity:{user42}
EXPIRE activity:{user42} 900
~~~

This is **sliding idle expiration**, not "at most N requests in any 15-minute window." The counter accumulates total activity since the key was last created, and continuous activity keeps it growing indefinitely. If the pair must execute atomically, wrap it in a script or transaction.

| Policy | When Is TTL Assigned/Reset? | Example |
| --- | --- | --- |
| **First-event-anchored window** | Only when creating key / missing TTL | N login attempts within 15 min of the first attempt |
| **Sliding idle expiration** | After every activity | Expire tracking key after 15 min of user inactivity |
| **Fixed calendar window** | Each window has its own key | 100 requests/min per UTC minute |
| **True sliding window** | Based on events within rolling interval | Max 100 requests in any contiguous 60 seconds |

Do not call every TTL-resetting pattern a "sliding window." When designing rate limits, always ask first: **what anchors the window?**

## 7. Timeouts, Retries, and Double-Counting

**`INCR` is atomic**, yet it does not guarantee **each business request is counted exactly once**.

~~~text
Client sends INCR -> Redis increments 41 to 42
                   -> reply lost or delayed
Client hits timeout -> retries INCR
                   -> Redis increments 42 to 43
~~~

A client **command timeout** only means the client did not receive a reply in time—not that the command failed to run. If an HTTP request is retried by a gateway, Java client, or user clicking again, the counter can increment multiple times for a single action.

### 7.1. When Are Extra Increments Acceptable?

- **Page views / telemetry:** some systems accept approximate metrics and tolerate rare retry duplicates.
- **Rate limiting:** decide whether retrying a request consumes another quota slot; for anti-abuse, counting every attempt may be desirable.
- **Paid order counts:** double-counting violates business accuracy; rely on transactional records / source of truth or idempotency.
- **Sequence generation:** two `INCR`s issue two different numbers for the same request; store a `requestId → assignedNumber` mapping if idempotency is required.

### 7.2. Deduplicating by Request ID

You can pair a **counter key** and a **request marker** inside a Lua script so resending the same request ID returns the previously assigned result:

~~~lua
-- KEYS[1]: counter, e.g., metrics:{merchant42}:orders
-- KEYS[2]: marker, e.g., dedup:{merchant42}:req-abc
-- ARGV[1]: marker retention time in milliseconds

local dedupTTL = tonumber(ARGV[1])
if not dedupTTL or dedupTTL <= 0 then
    return redis.error_reply("bad dedup TTL")
end

local previous = redis.call("GET", KEYS[2])
if previous then
    return tonumber(previous)
end

local count = redis.call("INCR", KEYS[1])
redis.call("SET", KEYS[2], tostring(count), "PX", dedupTTL)
return count
~~~

Both keys share the hash tag **`{merchant42}`**, placing them in the same hash slot on Redis Cluster. The marker preserves the result for the chosen window; resending the same request ID while the marker exists returns the cached count without incrementing again.

**Limitations to consider:**

1. Request IDs must be **unique per business action**; never reuse an ID across distinct actions.
2. Markers expire by TTL; once expired, late retries can increment again. Keep the marker longer than your retry window.
3. If the marker is evicted, unpersisted, or lost during failover, deduplication guarantees vanish.
4. Lua lacks automatic rollback for runtime errors after writes. Validate inputs and key types before mutating; monitor OOM errors and Redis settings.
5. This **does not make Redis a global exactly-once system** when external databases, queues, or services participate.

For money or orders, enforce idempotency in the authoritative database using unique constraints. Redis can accelerate hot paths or cover short deduplication windows, not replace primary consistency controls.

## 8. Sequence Generators with `INCR`

### 8.1. Simple Sequence Generator

A dedicated fixed key:

~~~bash
redis-cli DEL lab:sequence:ticket

redis-cli INCR lab:sequence:ticket
# (integer) 1

redis-cli INCR lab:sequence:ticket
# (integer) 2

redis-cli INCR lab:sequence:ticket
# (integer) 3
~~~

Because `INCR` is atomic, clients hitting **the same Redis primary** receive distinct numbers for every successful `INCR` as long as the key is never reset.

This generates **increasing sequence numbers** within a namespace. It does not mean assigned numbers mirror **transaction completion order**: a request receiving a smaller number might finish business processing after one receiving a larger number.

### 8.2. Initializing from a Non-Zero Baseline

To start from 1001, **initialize once** at baseline 1000, then call `INCR`:

~~~bash
redis-cli SET lab:sequence:legacy 1000 NX
# "OK" if key did not exist; nil if key already existed

redis-cli INCR lab:sequence:legacy
# 1001 if initialization succeeded and no other client incremented yet
~~~

**`SET ... NX`** prevents accidentally overwriting an active sequence. Never use an unconditional `SET` to "patch" a live sequence key, which risks re-issuing old numbers. Under multiple writers, each `INCR` result depends on server processing order.

### 8.3. Sequence Keys Must Not Have TTLs

~~~bash
redis-cli INCR orders:sequence
redis-cli TTL orders:sequence
# -1 when key exists without TTL
~~~

Setting **`EXPIRE orders:sequence 3600`** causes Redis to delete the key after an hour. The next `INCR` restarts at 1, causing **duplicate IDs** colliding with historical records.

Other causes of lost sequence state:

- **Eviction** under `allkeys-lru`/`allkeys-lfu` or policies capable of evicting sequence keys.
- **`DEL`, `UNLINK`, `FLUSHDB`**, migrations, or buggy overwrite scripts.
- **Restarts/failovers with unpersisted state**, reverting the counter to an older number.
- Reading/writing the wrong database index, namespace, or Redis Cluster node.

Important sequence keys therefore need **no TTL**, safe memory policies, and tested recovery plans. If global uniqueness must survive any failover, evaluate stronger durable ID sources such as database sequences or dedicated ID generators.

### 8.4. Monotonic, Not Necessarily Gapless

Example:

~~~text
Worker A: INCR -> 1001, then business transaction fails
Worker B: INCR -> 1002, business transaction succeeds
Worker C: INCR -> 1003, client loses reply
~~~

Business records may end up with gaps at 1001 or 1003. Redis never rolls back an issued number when application work fails afterward.

If strict **gapless numbering** is required (such as regulated accounting/invoice sequences), a plain Redis `INCR` **cannot satisfy the requirement alone**. Use transactional sequence allocation, voided-number tracking, and audit mechanisms instead.

### 8.5. Integer Range Limits

`INCR` operates on 64-bit signed integers. Exceeding **9,223,372,036,854,775,807** triggers an overflow error. Never reset the counter back to 0 automatically if prior numbers can still exist in the system.

Redis returns a 64-bit integer; in Java use **`Long`** rather than truncating to **`int`** for long-lived sequences. When exposing IDs to JavaScript frontends, remember JavaScript `Number`'s safe integer precision limit.

## 9. Block Allocation with `INCRBY` (Hi/Lo)

When numerous workers need new IDs frequently, reduce Redis calls by **pre-allocating blocks of numbers**. `INCRBY` reserves `N` consecutive numbers in one atomic command.

Example with block size = 100:

~~~bash
redis-cli DEL lab:sequence:blocks

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 100: worker A owns range 1..100

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 200: worker B owns range 101..200

redis-cli INCRBY lab:sequence:blocks 100
# (integer) 300: worker C owns range 201..300
~~~

When `INCRBY N` returns **`hi`**, the worker owns the inclusive range:

\[
[hi - N + 1,\;hi]
\]

Each worker tracks a local counter, handing out numbers from its block and requesting the next block only when exhausted.

~~~mermaid
flowchart LR
    R["Redis: INCRBY sequence 100"] --> A["Worker A: 1–100"]
    R --> B["Worker B: 101–200"]
    R --> C["Worker C: 201–300"]
~~~

**Benefits:** cuts Redis round-trips and reduces hot-key contention.

**Trade-offs:**

- If a worker stops before exhausting its block, remaining numbers are **left as gaps**.
- Event numbers across workers do not reflect strict global chronological order.
- Retrying a block allocation after a timeout can **burn an extra block**.
- If the sequence key resets due to data loss, uniqueness still breaks.
- Each worker must synchronize its local block counter across internal threads.

The hi/lo pattern **fits non-duplicate IDs where gaps are acceptable**, not gapless sequential document numbering.

## 10. Redis Cluster, Replication, and Number Uniqueness

### 10.1. How Does Redis Cluster Route Sequence Keys?

Redis Cluster maps a sequence key to one **hash slot**, served by the primary owning that slot. `INCR` is a single-key command so it never hits `CROSSSLOT`, yet all increments to one key converge on that single primary.

To reduce hot-key load, shard sequences by domain/tenant:

~~~text
sequence:{tenant42}:ticket
sequence:{tenant43}:ticket
sequence:{tenant44}:ticket
~~~

Each tenant gets its own sequence. **You cannot treat per-tenant sequences as globally unique** without prefixing the tenant ID or adding global disambiguation.

For multi-key deduplication scripts, all keys must share a hash slot:

~~~text
sequence:{tenant42}:ticket
dedup:{tenant42}:request-abc
~~~

Both carry **`{tenant42}`**. Note that an extremely heavy tenant can still bottleneck its assigned slot; size partitioning realistically.

### 10.2. Replication Does Not Guarantee Uniqueness Across Failover

Redis replication is normally **asynchronous**. A primary can return an `INCR` result to a client before replicas persist that update. If the primary fails and a lagging replica promotes, the sequence can rewind and re-issue earlier numbers.

Illustrative scenario:

~~~text
Primary: sequence = 500
Client A: INCR -> 501; A writes 501 to another system
Replica: still at sequence = 500
Primary crashes before replica receives the write
Replica promotes to primary
Client B: INCR -> 501 again
~~~

Thus, **atomic `INCR` on the current primary does not prove unique IDs across all failovers**.

Redis offers **`WAIT`** to block until a target number of replicas acknowledge the write, and **`WAITAOF`** in supported versions for AOF conditions. These strengthen specific guarantees, yet **do not turn Redis into a strongly consistent transactional store or eliminate every failover loss case**. Validate against exact version, config, and business requirements.

### 10.3. Persistence and Eviction Policies

Under **`noeviction`**, Redis returns OOM errors on memory-allocating writes when full rather than evicting keys, protecting sequence keys from eviction. Conversely, sharing an **`allkeys-lru`** cache instance risks having sequence keys evicted.

RDB and AOF improve crash recovery, with potential data-loss windows dictated by snapshot intervals, fsync policies, replication, and failover behavior. Never host critical ID sequences inside an unpersisted cache instance without designing full recovery architecture.

## 11. Java Examples with Spring Data Redis

This section uses **Spring Boot + Spring Data Redis** with Redis acting as a cache/counter component. Timeout and pool properties vary by framework version; examples focus on `StringRedisTemplate`.

### 11.1. Atomic Counter + TTL via `RedisScript`

~~~java
import java.util.Collections;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class TimedCounterService {

    private static final String LUA = """
        local ttl = tonumber(ARGV[1])
        if not ttl or ttl <= 0 then
            return redis.error_reply('bad TTL')
        end
        local value = redis.call('INCR', KEYS[1])
        if redis.call('PTTL', KEYS[1]) == -1 then
            redis.call('PEXPIRE', KEYS[1], ttl)
        end
        return value
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    public TimedCounterService(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(LUA);
        this.script.setResultType(Long.class);
    }

    public long incrementWithTtl(String key, long ttlMillis) {
        if (ttlMillis <= 0) {
            throw new IllegalArgumentException("ttlMillis must be positive");
        }

        Long result = redis.execute(
            script,
            Collections.singletonList(key),
            Long.toString(ttlMillis)
        );

        if (result == null) {
            throw new IllegalStateException("Redis script returned no result");
        }
        return result;
    }
}
~~~

This requires **Java 17+** for text blocks. Spring Data Redis runs the script via `RedisScript` with serialized arguments. Production code must configure connection pooling, authentication, timeouts, error observability, and safe retry policies. When Redis errors or Java times out, never assume the counter did not increment.

Counting requests per minute:

~~~java
String key = "rate:{" + userId + "}:" + minuteUtc;
long count = timedCounterService.incrementWithTtl(key, 120_000L);
boolean allowed = count <= 100L;
~~~

**`minuteUtc`** should come from a standardized clock (e.g., UTC minute format). This counts **attempted requests**, since request #101 still increments the key. To count only accepted requests, use the pre-check script variant from Section 5.1.

### 11.2. Issuing Sequence Numbers and Ranges

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class SequenceService {
    private final StringRedisTemplate redis;

    public SequenceService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long nextTicketNumber(String tenantId) {
        String key = "sequence:{" + tenantId + "}:ticket";
        Long value = redis.opsForValue().increment(key);
        if (value == null) {
            throw new IllegalStateException("No sequence value returned");
        }
        return value;
    }

    public Range reserveRange(String tenantId, long size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be > 0");
        }

        String key = "sequence:{" + tenantId + "}:ticket";
        Long high = redis.opsForValue().increment(key, size);
        if (high == null) {
            throw new IllegalStateException("No range returned");
        }

        return new Range(high - size + 1, high);
    }

    public record Range(long firstInclusive, long lastInclusive) {}
}
~~~

Each **`increment(key)`** or **`increment(key, size)`** call is an atomic Redis operation; concurrent callers receive non-overlapping values provided the key is never reset and commands succeed.

This demonstrates allocation logic; it **does not guarantee absolute uniqueness across all failovers** and is not retry-idempotent after timeouts. For large blocks, workers must track local usage and accept losing unused numbers on restart.

## 12. Diagnosing Incorrect Counters, Missing TTLs, or Duplicate Sequences

Diagnostic commands for authorized environments:

~~~bash
# Inspect key state and expiration.
redis-cli GET rate:{user42}:20261129T0814
redis-cli TTL rate:{user42}:20261129T0814
redis-cli PTTL rate:{user42}:20261129T0814
redis-cli TYPE sequence:{tenant42}:ticket

# Inspect memory pressure and eviction/expiration stats.
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace

# Analyze performance when needed.
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
~~~

Admin commands require appropriate Redis ACL permissions. In environments using TLS or auth, configure `redis-cli` securely and avoid leaking passwords into shell history.

| Symptom | Possible Cause | Verification and Remediation |
| --- | --- | --- |
| User counter grows forever, `TTL = -1` | `INCR` created key but `EXPIRE` was skipped | Audit `INCR`/`EXPIRE` flow; use an atomic script or transaction |
| TTL jumps back to 900s on every request | `EXPIRE` runs on every call | Clarify first-event-anchored window vs. sliding idle expiration |
| Burst exceeds rate limit across minute edge | Fixed window permits back-to-back boundary bursts | Switch to sliding window or token bucket if required |
| Counter increments twice | Client retried after timeout or gateway replayed | Add request ID deduplication or accept attempt counting |
| Same sequence number issued twice | Key reset, evicted, or failover lost `INCR` | Audit TTL, eviction, persistence, replication, and ID authority |
| Gaps in sequence numbers | Worker crashed after allocation; unused hi/lo block | Decide if gaps are acceptable; add business tracking if not |
| Redis reports **ERR value is not an integer** | String key holds non-integer content | Check namespaces, types, and writers |
| Redis reports **increment or decrement would overflow** | Exceeded 64-bit signed bounds | Redesign identifier space; never blindly reset key |
| Non-TTL key vanishes under load | Eviction or explicit deletion | Check `maxmemory-policy`, `evicted_keys`, logs, and `DEL`/`UNLINK` calls |
| Client sees timeout while counter incremented | Redis ran command, reply delayed/lost | Distinguish unknown outcome from failure; design safe retries |
| Latency spikes on hot sequence key | High contention on one key/shard | Evaluate `INCRBY` block allocation or namespace sharding |
| Duplicate IDs across services sharing a key | Multiple resets or uncoordinated Redis instances | Establish single sequence ownership and uniqueness scope |

### 12.1. Metrics to Monitor

On the application side, monitor `INCR` success/failure rates, command timeouts, retry counts, rate-limit rejection rates, healed `TTL = -1` occurrences, and p95/p99 latencies. For sequences, track last allocated values per namespace, reserved blocks, and primary failover events.

On Redis, watch **`evicted_keys`**, **`expired_keys`**, **`used_memory`**, **`maxmemory`**, CPU load, `SLOWLOG`, and latency stats. `INFO` counters are **cumulative**, so measure deltas over time to pinpoint incident windows.

When reconciling ID allocations against a database, log **`requestId` and business IDs** in an authoritative store. Never log session tokens, sensitive fields, or raw user payloads.

## 13. Hands-On Practice on Local or Staging Redis

Run these exercises only in a test environment with the **`lab:`** prefix. Never adjust `maxmemory`, delete production keys, or stress RAM on shared environments.

### Step 1 — Verify `INCR` Preserves TTL

~~~bash
redis-cli SET lab:counter:ttl 0 EX 60
redis-cli INCR lab:counter:ttl
redis-cli INCRBY lab:counter:ttl 5
redis-cli GET lab:counter:ttl
redis-cli PTTL lab:counter:ttl
~~~

Prediction: final value is **6**, and `PTTL` remains positive and below 60,000 ms. Explain why `INCR` does not reset the TTL.

### Step 2 — Reproduce and Heal a Missing TTL

~~~bash
redis-cli DEL lab:counter:missing-ttl
redis-cli INCR lab:counter:missing-ttl
redis-cli TTL lab:counter:missing-ttl
~~~

The result is **`-1`**. Run the script from Section 4 with a 30,000 ms TTL to attach an expiration to the existing key; check `PTTL` across two script calls and verify the TTL is not reset back to 30,000.

### Step 3 — Observe Minute-Bucketed Windows

Create two distinct keys:

~~~bash
redis-cli INCR lab:rate:{42}:20261129T0814
redis-cli INCR lab:rate:{42}:20261129T0814
redis-cli INCR lab:rate:{42}:20261129T0815
~~~

Explain why the two minute counters do not need manual resetting. Practice setting TTL via the script and verify the prior minute's key stays isolated. Analyze the edge case of 100 requests at the end of one minute plus 100 at the start of the next.

### Step 4 — Sequence Numbers and Block Ranges

~~~bash
redis-cli DEL lab:sequence:exercise
redis-cli INCR lab:sequence:exercise
redis-cli INCRBY lab:sequence:exercise 10
redis-cli INCRBY lab:sequence:exercise 10
redis-cli TTL lab:sequence:exercise
~~~

Outputs in order: **1**, **11**, **21**. The two `INCRBY` ranges are **2..11** and **12..21**. If a worker uses only part of its block, why must the remainder never be reassigned to another worker?

### Step 5 — Designing a Sequence Generator for 20 Java Pods

Suppose 20 pods allocate ticket numbers concurrently, and any pod can crash or restart unexpectedly. Analyze:

1. Should the sequence key have a TTL?
2. Should this sequence live in an `allkeys-lru` cache Redis instance?
3. How does `INCRBY` with block size = 100 reduce Redis traffic?
4. What happens to unused numbers when a pod dies?
5. If a pod times out after `INCRBY`, what remains uncertain?
6. If IDs must stay unique across failovers and be stored in a database, what constraints or authoritative ID sources are needed?

### Self-Assessment Questions

1. Why is **`GET` → increment in Java → `SET`** unsafe under concurrent updates?
2. Why is **`INCR`** atomic while **`INCR` followed by `EXPIRE`** sent separately is not?
3. How does the Lua script in Section 4 handle `TTL = -1`?
4. Distinguish fixed window, first-attempt-anchored window, and sliding idle expiration.
5. Why can a minute key with a 120-second TTL still suit a 60-second calendar-minute rate limit?
6. Why doesn't a fixed window guarantee 100 requests across every rolling 60-second span?
7. Does a command timeout after `INCR` prove the counter did not increment?
8. Why must sequence keys avoid TTLs, eviction, and unconditional `SET` resets?
9. Why can block allocation with `INCRBY` leave gaps in assigned numbers?
10. When is Redis `INCR` insufficient to guarantee unique IDs across failovers?
11. What restriction applies when a script accesses two keys in different hash slots in Redis Cluster?
12. Why can `noeviction` still lead to write errors when Redis runs out of memory?

**Key takeaway:** expiring counters require exact definitions of **time windows**, **atomic TTL assignment**, and **retry semantics**. Sequence generators require **durable state**, **concurrency and uniqueness-scope control**, and recognition that `INCR` atomicity on one Redis primary does not automatically solve durability or post-failover duplication risks. Mastering these distinctions is the foundation for reliable rate limiters, business counters, and ID allocation in Redis and Java applications.
