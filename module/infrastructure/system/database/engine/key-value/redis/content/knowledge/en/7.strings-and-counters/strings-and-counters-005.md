# INCR, DECR, INCRBY, and DECRBY in Redis

## 1. Why Must Redis Counters Be Understood Properly?

Redis stores data as key–value pairs and provides data structures such as String, Hash, Set, Sorted Set, and Streams. A String can store text, binary data, or **the decimal representation of an integer**. The four commands `INCR`, `DECR`, `INCRBY`, and `DECRBY` modify an integer stored at a key directly without performing a manual two-step `GET` followed by `SET`.

They commonly appear in Java applications for requirements such as:

- Counting views, action counts, or requests within a time window.
- Incrementing or decrementing quantities in a system with multiple concurrent writer instances.
- Tracking login attempts for request-throttling mechanisms.
- Generating monotonically increasing sequence numbers scoped to a single Redis primary, when persistence and replay limits are acceptable.
- Serving as building blocks for rate limiters, near-real-time statistics, or TTL-bound counters.

An increment/decrement command is **atomic on the Redis server owning the key**, yet a multi-step workflow such as "increment then set expiration," "subtract only if non-negative," or "check limit and allow request" is not automatically atomic if implemented as separate independent commands. This is the crucial boundary between knowing command syntax and designing correct systems.

After this lesson, learners will be able to use all four commands, predict behavior when keys are missing or invalid, handle results via Lettuce/Jedis, design TTL-bound counters, and identify when transactions or scripts are required.

## 2. What Do the Four Commands Do?

| Command | Syntax | Transformation on Current Value `x` | Example If `x = 10` |
|---|---|---|---|
| `INCR` | `INCR key` | `x + 1` | `11` |
| `DECR` | `DECR key` | `x - 1` | `9` |
| `INCRBY` | `INCRBY key increment` | `x + increment` | `INCRBY key 5` → `15` |
| `DECRBY` | `DECRBY key decrement` | `x - decrement` | `DECRBY key 5` → `5` |

All four commands belong to the **String commands** group and have a time complexity documented by Redis as **O(1)** per command. Each command returns the **resulting integer after modification**, not the prior value, and not merely an `OK` status.

Standalone practice example in `redis-cli`:

```redis
SET lesson:counter:demo 10
INCR lesson:counter:demo
INCRBY lesson:counter:demo 5
DECR lesson:counter:demo
DECRBY lesson:counter:demo 3
GET lesson:counter:demo
```

Exact progression:

| Step | Command | Value After Command | Return Value |
|---|---|---|---|
| 1 | `SET ... 10` | 10 | `OK` |
| 2 | `INCR` | 11 | integer `11` |
| 3 | `INCRBY ... 5` | 16 | integer `16` |
| 4 | `DECR` | 15 | integer `15` |
| 5 | `DECRBY ... 3` | 12 | integer `12` |
| 6 | `GET` | 12 | **String** `"12"` |

Note the reply representation: `INCR` returns a RESP integer, whereas `GET` reads a Redis String and returns the numeric string content. Most Java clients decode `INCR` replies as `Long` and `GET` replies as `String` when using a String codec.

### 2.1. INCR and DECR Are Special Cases of Addition/Subtraction

When changing by a single unit, `INCR key` is clearer to read than `INCRBY key 1`; likewise `DECR key` is arithmetically equivalent to `DECRBY key 1`.

Redis also accepts negative arguments in `INCRBY` and `DECRBY` as long as the argument is a valid integer. For instance, `INCRBY k -3` decreases by three, while `DECRBY k -3` increases by three. In business code, however, prefer signs and command names that read intuitively. In particular, passing a negative argument to `DECRBY` makes code reviews error-prone.

```redis
SET lesson:counter:negative 10
INCRBY lesson:counter:negative -3
DECRBY lesson:counter:negative -2
GET lesson:counter:negative
```

After both transformations, the final value is `9`: from `10` down to `7`, then up to `9`. Negative arguments do **not** automatically raise an error; applications must validate inputs before picking commands if business rules permit only positive deltas.

## 3. What Happens If the Key Does Not Exist?

For all four commands, Redis treats a **missing** String key as having value `0` before performing the arithmetic. The command creates the new key if the operation succeeds.

```redis
DEL lesson:counter:missing-a lesson:counter:missing-b
INCR lesson:counter:missing-a
DECR lesson:counter:missing-b
GET lesson:counter:missing-a
GET lesson:counter:missing-b
```

Result:

- `INCR ...:missing-a` creates a String holding `"1"` and returns the integer `1`.
- `DECR ...:missing-b` creates a String holding `"-1"` and returns the integer `-1`.
- With `INCRBY missing-key 7`, the new value is `7`; with `DECRBY missing-key 7`, the new value is `-7`.
- A newly created key **has no default TTL**. If automatic expiration is required, an explicit expiration mechanism must be configured.

When a key can be deleted or expire via TTL, the counter **restarts from 0 on the next update**. This makes sense for certain caches or windowed statistics, but can break semantics for sequence numbers, cumulative caps, or financial figures if Redis is the sole store.

**Distinction:** an empty string `""` is **not** treated as `0` by increment/decrement commands. Only a nonexistent key is initialized to 0. For example, `SET k ""` followed by `INCR k` is rejected because the existing content is not a valid integer.

## 4. Data Type Constraints, Integer Bounds, and Errors

Redis stores counters as Strings containing **decimal integers representable as 64-bit signed integers**. The valid range is:

\[
-2^{63} = -9\,223\,372\,036\,854\,775\,808
\qquad\text{to}\qquad
2^{63}-1 = 9\,223\,372\,036\,854\,775\,807
\]

The operation result must not exceed this range. Non-integer content, a key holding a non-String Redis type, or arithmetic overflow causes the command to fail; the application must treat this as an error and handle it explicitly.

### 4.1. Valid and Invalid Cases

| Initial Key State | Command | Result | Reason |
|---|---|---|---|
| Key does not exist | `INCR key` | `1` | Redis starts from 0 and increments |
| String `"41"` | `INCR key` | `42` | String is a valid integer representation |
| String `"-2"` | `DECRBY key 3` | `-5` | Redis supports negative integers |
| String `"0"` | `DECR key` | `-1` | No default lower bound of 0 |
| String `"hello"` | `INCR key` | Non-integer value error | Arbitrary text is not coerced |
| String `""` | `INCR key` | Non-integer value error | Empty String differs from missing key |
| String `"1.5"` | `INCR key` | Non-integer value error | Not an integer |
| List or Hash | `INCR key` | `WRONGTYPE` | Counters must be Redis Strings |
| String `"9223372036854775807"` | `INCR key` | Integer overflow error | Exceeds maximum 64-bit signed value |

To practice integer errors, use dedicated lab keys:

```bash
redis-cli SET lesson:counter:invalid abc
redis-cli INCR lesson:counter:invalid
redis-cli GET lesson:counter:invalid

redis-cli SET lesson:counter:overflow 9223372036854775807
redis-cli INCR lesson:counter:overflow
redis-cli GET lesson:counter:overflow
```

When `INCR` fails, the previous value stays intact: `abc` in the first example and `9223372036854775807` in the second. None of the four commands round, saturate at the maximum value, or promote to arbitrary-precision integers.

### 4.2. Do Not Use INCRBY for Decimals

`INCRBY key 1.5` does not mean "add 1.5"; the argument must be a valid integer. Redis provides a separate command, `INCRBYFLOAT`, to add a floating-point value, though floating-point representation has precision limits and should not be used for monetary math requiring exact decimal precision.

A simple design for currency when range permits is storing **the smallest integer unit**, such as cents, and using `INCRBY`/`DECRBY`. Even then, accounting correctness requires business validation, idempotency, an authoritative source of truth, transaction history, and failure recovery. A single atomic command does not turn Redis into a full financial ledger.

### 4.3. Do Not Rely on Client Language Number Conversions

If a JSON API receives an `amount` field as `"5"` or `5`, Java must normalize and validate signs and bounds **before** calling Redis. Serialization libraries can format values differently; for instance, strings with whitespace or scientific/decimal notation are not accepted as integer representations by Redis.

For counters needing full 64-bit magnitude, avoid routing arithmetic through `double` or JavaScript `Number` so large values do not lose precision. In Java, use `long`/`Long` and check for overflow when performing application-side math, or let Redis enforce overflow checks atomically in a single command.

## 5. Why Is INCR Atomic?

Multiple threads or Java application instances can send `INCR` concurrently to one Redis primary. Under Redis's standard command execution model, keyspace commands execute sequentially: Redis reads the current value, adds one, and stores the result **inside the same command** before any other command can intervene.

Suppose a counter starts at 100 with two clients:

```text
Client A                  Redis primary                  Client B
   |                           |                            |
   |----- INCR visits -------->|                            |
   |                           |<-------- INCR visits ------|
   |                           |                            |
   |                 Possible order: A before B             |
   |<--------- 101 -----------|                            |
   |                           |------------ 102 ---------->|
   |                           |                            |
   |                 final visits = 102                     |
```

If B is processed before A, B receives 101 and A receives 102. **The relative ordering between connections is not predetermined**, yet each completed increment is an atomic state change as long as the server encounters no failure.

### 5.1. GET Followed by SET Can Lose Updates

Suppose two Java services execute:

```java
String raw = redis.get("visits");
long next = Long.parseLong(raw) + 1;
redis.set("visits", Long.toString(next));
```

The following interleaving is completely valid:

| Time | Service A | Service B | Redis Value |
|---|---|---|---|
| 1 | `GET` → `100` | | 100 |
| 2 | | `GET` → `100` | 100 |
| 3 | `SET 101` | | 101 |
| 4 | | `SET 101` | 101 |

Two increments produce 101: a **lost update** occurred. When the goal is simply incrementing, call `INCR visits` once per countable event.

### 5.2. One Atomic Command Does Not Make an Entire Workflow Atomic

These scenarios still require extra design:

- **Increment then set TTL:** `INCR` and `EXPIRE` are two separate commands; the client may fail in between.
- **Subtract only if non-negative:** `DECRBY` permits negative values, so `GET` → check → `DECRBY` has a race condition.
- **Preventing double-counting:** client timeout after Redis succeeds followed by a retry can increment twice.
- **Coordinating multiple keys:** two `INCR` calls on two keys are two separate mutations, not an automatic transaction.
- **Durability:** a command returning success has not necessarily been fsynced to disk or replicated yet.

For command groups on the same Redis instance, consider `MULTI/EXEC` or a Lua script / Redis Function depending on conditional needs. On Redis Cluster, multi-key operations are further constrained by **hash slots**; there are no arbitrary atomic transactions across multiple primaries.

## 6. TTL and Counter Lifecycle

**`INCR`, `DECR`, `INCRBY`, and `DECRBY` do not clear a key's existing TTL.** If a String key already has an expiration, updating its value with increment/decrement commands preserves that expiration. Conversely, a new key created by these commands **has no TTL by default**.

```redis
SET lesson:counter:ttl 10
EXPIRE lesson:counter:ttl 120
TTL lesson:counter:ttl
INCR lesson:counter:ttl
TTL lesson:counter:ttl
```

Depending on execution timing, TTL after `INCR` continues counting down over time, **is not reset to 120 seconds**, and does not become `-1`. For instance, checked right after `EXPIRE`, TTL is close to 120 seconds; after `INCR`, it retains a similar remaining lifetime.

Compare with `SET`:

```redis
SET lesson:counter:ttl 50
TTL lesson:counter:ttl
```

By default, `SET` replaces the String content and **removes the existing expiration**; `TTL` then returns `-1`. On supported Redis versions, `SET`'s `KEEPTTL` option preserves expiration, though for integer additions/subtractions you should still use counter commands directly.

| `TTL key` Status | Interpretation |
|---|---|
| `-2` | Key does not exist at inspection time |
| `-1` | Key exists with no expiration |
| Non-negative integer | Key has a TTL in seconds; `0` may mean under one second left |

**TTL expiration is not an `INCR` error:** once a key expires before the next command, Redis treats it as absent and re-initializes the counter. If data must persist long-term, do not assign TTLs carelessly.

### 6.1. Why Does `INCR` Followed by `EXPIRE` Have a Failure Gap?

Consider a naive rate limiter:

```text
n = INCR rate:user:42
if n == 1:
    EXPIRE rate:user:42 60
```

If the client executes `INCR` successfully and disconnects **before `EXPIRE`**, the key can live forever without a TTL, and the rate-limit window will never clean up automatically. Even though Redis executes each command atomically, **a two-command sequence provides no all-or-nothing guarantee**.

The solution is combining the increment and conditional TTL check/set inside a short Lua script or Redis Function on the same instance. Section 9 illustrates a concrete design.

## 7. Negative Counter Values and Business Invariants

Redis does not enforce "counter ≥ 0." `DECR 0` returns `-1`, and `DECRBY 3 5` returns `-2` if the prior value was 3. This can be convenient for balance adjustments, but unsuitable when directly representing inventory that must never go negative.

**Error-prone approach:**

```java
long stock = Long.parseLong(redis.get("stock:sku-42"));
if (stock >= 2) {
    redis.decrby("stock:sku-42", 2);
}
```

Two requests both reading `stock = 2` will both pass the check, driving the result to `-2`. To uphold the invariant "deduct only if sufficient stock exists," combine the **check and update** into a single atomic Redis operation or use an appropriate business-level transactional/locking mechanism.

Lua example for **small inventory quantities within Lua's exact integer range**, purely demonstrating check-then-deduct:

```lua
local amount = tonumber(ARGV[1])
if not amount or amount <= 0 or amount % 1 ~= 0 then
    return redis.error_reply('amount must be a positive integer')
end

local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if not stock or stock < amount then
    return -1
end

return redis.call('DECRBY', KEYS[1], amount)
```

Illustrative invocation:

```bash
redis-cli SET stock:demo:42 3
redis-cli EVAL "local a=tonumber(ARGV[1]); if not a or a<=0 or a%1~=0 then return redis.error_reply('invalid amount') end; local s=tonumber(redis.call('GET',KEYS[1]) or '0'); if not s or s<a then return -1 end; return redis.call('DECRBY',KEYS[1],a)" 1 stock:demo:42 2
redis-cli GET stock:demo:42
```

After a valid deduction, `EVAL` returns `1` and `GET` returns `"1"`. Another attempt to deduct 2 returns `-1` per the example's **insufficient-stock code** and leaves stock unchanged.

**Design limits:** the example uses `tonumber`, whereas Lua numbers may not represent all 64-bit integers exactly. Do not use this script for huge integers outside tested bounds; enforce schema/quantity limits or choose another design. Also, `-1` is merely an **example business status code**, not a native error code of `DECRBY`. In production, add input validation, idempotency, script execution-time control, and authoritative database reconciliation.

## 8. Java: Calling Counter Commands with Lettuce

In Java applications using Lettuce with the default String codec, the synchronous `RedisCommands<String, String>` interface exposes all four operations:

```java
Long a = commands.incr("counter");
Long b = commands.decr("counter");
Long c = commands.incrby("counter", 10);
Long d = commands.decrby("counter", 3);
```

Each operation returns the post-update number. A Redis Integer reply maps to `Long`; avoid narrowing to `Integer` when counters can exceed 32-bit bounds.

### 8.1. Complete Runnable Example on Local Redis

This example assumes a compatible Lettuce dependency in the Java project and Redis running on `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisCounterDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            String key = "lesson:java:counter";

            redis.del(key);                       // Clean up lab key only
            System.out.println(redis.incr(key));  // 1 (missing key -> 0 + 1)
            System.out.println(redis.incrby(key, 5)); // 6
            System.out.println(redis.decr(key));  // 5
            System.out.println(redis.decrby(key, 2)); // 3

            redis.expire(key, 90);
            redis.incr(key);                       // 4, TTL preserved
            System.out.println(redis.get(key));   // "4" (String)
            System.out.println(redis.ttl(key));   // Remaining seconds
        } finally {
            client.shutdown();
        }
    }
}
```

In production, configure the URI using your environment's endpoint, ACL, TLS, and secret management; never hardcode credentials in source code. Likewise, design timeouts, reconnection behavior, and error handling per business flow.

### 8.2. Calling Asynchronously

Lettuce also offers async APIs, though invoking an async client API **does not change command atomicity on Redis**. What you must manage is result ordering, concurrency volume, and error handling:

```java
// Assumes conn is a StatefulRedisConnection<String, String>.
var async = conn.async();
var incrementFuture = async.incr("lesson:async:counter");

incrementFuture.thenAccept(value ->
    System.out.println("New counter: " + value)
);
```

Never ignore failed futures, and do not assume completion order across different connections. If an HTTP endpoint must respond only after Redis confirms the increment, wait on or compose the command future according to your framework's async model.

### 8.3. Retries Can Cause Double-Counting

Consider this event sequence:

```text
App -> INCR order:count
Redis executes successfully, value goes 100 -> 101
Network drops before App receives reply 101
App times out, unsure whether command ran
App resends INCR order:count
Redis increments again 101 -> 102
```

No lost update occurred, yet one business event was counted **twice**. `INCR` is not idempotent. Consequently:

- For approximate metrics, limited double-counting may be acceptable under SLA.
- When events must be counted strictly once, use an event ID with an appropriate deduplication mechanism and retain an authoritative source for reconciliation.
- When incrementing multiple counters as one unit, design transaction boundaries, Redis scripts/Functions, or perform updates in the primary transactional store.
- Review your client/framework's **command replay** policy on reconnect; blindly auto-retrying every command is unsafe for non-idempotent writes.

Redis replication is usually asynchronous. A successful reply does not guarantee durability if the primary fails before replicas or persistence receive the write. Choosing AOF/RDB, replication, failover, and backups are operational decisions separate from single-command atomicity.

## 9. Application Example: Fixed-Window Rate-Limit Counter

A practical use case is capping each user at 60 requests per 60-second window. With a **fixed window** aligned to UTC minutes, the application can name keys by user ID and window identifier, such as:

```text
ratelimit:api:user:42:20261129T0810
ratelimit:api:user:42:20261129T0811
```

Each window has its own counter, so in the next minute the same user hits a new key. Use a standardized clock (e.g., UTC from synchronized clocks) and identical window calculation across all Java instances; clock skew between nodes can cause inconsistent decisions near minute boundaries.

### 9.1. INCR + EXPIRE in a Lua Script

To prevent keys without TTL if a client dies between commands, use a script:

```lua
-- KEYS[1]: user's counter key for the current window
-- ARGV[1]: retention seconds after creation, e.g., 120
local retentionSeconds = tonumber(ARGV[1])
if not retentionSeconds or retentionSeconds < 1
   or retentionSeconds % 1 ~= 0 then
    return redis.error_reply('retention must be a positive integer')
end

local count = redis.call('INCR', KEYS[1])
if redis.call('TTL', KEYS[1]) == -1 then
    redis.call('EXPIRE', KEYS[1], retentionSeconds)
end
return count
```

Explanation:

1. The script validates the TTL argument **before** mutating the counter.
2. `INCR` both creates the key if missing and increments the request count.
3. If the key lacks a TTL (`TTL == -1`), the script assigns one; if it already has a TTL, the script **does not refresh the expiration** on every call.
4. Operations inside the script run sequentially without interleaving from other clients. Thus, incrementing and setting TTL are atomic under Redis execution.
5. `count` is returned so the app can decide: allow if `count <= 60`, reject if greater than 60.

Redis scripts do not automatically roll back prior writes if a runtime error occurs later in execution. This pattern keeps operations minimal, validates inputs upfront, and uses dedicated String keys; production deployments should enforce namespace conventions and input bounds to prevent type errors.

Example invocation in `redis-cli`:

```bash
redis-cli EVAL "local s=tonumber(ARGV[1]); if not s or s<1 or s%1~=0 then return redis.error_reply('invalid retention') end; local c=redis.call('INCR',KEYS[1]); if redis.call('TTL',KEYS[1])==-1 then redis.call('EXPIRE',KEYS[1],s) end; return c" 1 ratelimit:lab:user:42:window:01 120
redis-cli TTL ratelimit:lab:user:42:window:01
```

Because the script accesses **one key**, it executes cleanly on a single shard in Redis Cluster. If expanded to multiple keys, verify hash slot constraints and `KEYS` declarations per Redis Cluster rules.

### 9.2. Calling from Java Lettuce

Lettuce supports `EVAL` and typed script output modes. Example returning an integer result:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

static boolean allowRequest(
        RedisCommands<String, String> redis,
        String windowKey,
        String script) {
    long count = redis.eval(
        script,
        ScriptOutputType.INTEGER,
        new String[]{windowKey},
        "120"
    );
    return count <= 60L;
}
```

Above, `script` holds the Lua code from Section 9.1 and `windowKey` is built from user ID plus time window. The app must distinguish Redis failures from "rate-limited": a timeout or execution error does not mean `count > 60`. Whether to **fail-open** or **fail-closed** when Redis is unreachable depends on endpoint sensitivity and SLOs.

**Limitation of fixed windows:** a user can send 60 requests at the end of one minute and 60 at the start of the next, totaling 120 requests in a short burst across the boundary. When smoother enforcement is required, consider a sliding window or token bucket, noting their added state, computation, and cost.

### 9.3. Using Redis Cluster and Bounded TTLs

At scale, distribute keys sensibly by user or tenant. Avoid putting one shared hash tag `{ratelimit}` on every key, which concentrates all counters into a single hash slot. A key like `ratelimit:{user:42}:20261129T0810` co-locates a single user's windows in one slot while spreading different users across slots; base hash tag selection on which keys genuinely need atomic multi-key operations.

Window-counter TTLs must be **long enough not to expire while the window is still active**. For instance, 120 seconds retention for a 60-second window with synchronized clocks is an illustrative choice; systems with high latency, clock skew, or delayed processing must re-evaluate. If a key expires prematurely while requests for that window still arrive, the counter resets and unintentionally relaxes the limit.

## 10. INCRBY in Metrics and Event Processing

`INCRBY` fits cases where one event represents multiple units, such as a batch of 25 sent notifications:

```redis
INCRBY metric:notification:sent:2026-11-29 25
DECRBY queue:pending:2026-11-29 25
```

These two commands are **two independent mutations**. You cannot assume `pending` and `sent` always sum to a constant invariant, because another client could read between the two commands, or one command could fail.

If business logic requires updating multiple keys together, `MULTI/EXEC` guarantees queued commands execute contiguously on one Redis instance, yet **does not roll back prior successful commands if an inner command fails at runtime**. Moreover, in Redis Cluster, multi-key transactions generally require all keys to reside in the same hash slot. Design those guarantees explicitly.

### 10.1. String Counters vs. Hash Counters

| Option | Example | Strengths | Trade-offs |
|---|---|---|---|
| **One String key per counter** | `metric:views:home` | Simple `INCR`, per-key TTL, easy Cluster routing | Many small keys add overhead; a hot counter still hits one primary |
| **One Hash holding multiple counter fields** | `HINCRBY metrics:views home 1` | Groups related counters, Hash-level queries | Standard TTL applies per key; a huge/hot Hash concentrates load |
| **Sharded counters** | `metric:views:home:00` … `:15` | Spreads writes across slots/primaries | Requires reading/aggregating multiple keys; no atomic cross-primary sum snapshot |

`HINCRBY` increments an integer field inside a Hash; it is **not** equivalent to calling `INCR` directly on a Hash key. Choose based on counter count, access patterns, TTL needs, required atomicity, and big-key/hot-key risks.

### 10.2. Hot-Key Challenges

`INCR` is very fast, yet a continuously updated key is still owned and executed by **one primary**. If write QPS saturates a single shard, options include:

- Batching multiple events in the app and calling `INCRBY` when reporting delay, retry accuracy, and batch-loss tolerance allow.
- Striping the counter into buckets and summing on read; each bucket needs TTL and idempotency handling.
- Moving long-term metric aggregation to a dedicated stream/event processor while keeping hot derived results in Redis.

Avoid sharding a counter if the requirement demands **a single instantaneous authoritative value** for strict invariants, unless aggregation consistency can be handled properly.

## 11. When Should a Redis Counter Not Be the Sole Source of Truth?

Some requirements look like "increment/decrement a number" on the surface but require stronger guarantees:

| Requirement | What INCR/DECR Provides | What Must Be Added |
|---|---|---|
| Approximate view counts | Atomic per-key add/subtract | Retries may double-count; TTL, partitioning, retention |
| Basic rate limiting | Per-key counter | Windows, expiration, atomic increment+expiry, Redis-down handling |
| Non-negative stock | Atomic decrement | Atomic stock check-and-deduct, authoritative DB, idempotency |
| Monetary balances | Integer addition/subtraction | Ledger, reconciliation, transactions, audit, durability, recovery |
| Monotonic IDs | Sequential increment on one primary | Failover/retry gaps, durable uniqueness, no "gapless" promise |
| Cross-shard counters | Each individual counter updated on its primary | Non-atomic aggregation/sync, topology, load distribution |

**IDs issued via `INCR`:** numbers increase sequentially during normal operation on one primary, yet gaps occur when apps discard IDs, time out, or retry. After data loss from failover/persistence issues, a recovered counter may revert to earlier numbers already handed to clients. Thus, if a system requires globally permanent, non-reusable IDs, use an architecture with matching durability guarantees rather than relying solely on an unpersisted Redis counter.

## 12. Diagnosing Counters in Operations

### 12.1. Inspection Commands

```bash
redis-cli TYPE lesson:counter:demo
redis-cli GET lesson:counter:demo
redis-cli EXISTS lesson:counter:demo
redis-cli TTL lesson:counter:demo
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli SLOWLOG GET 10
```

For a valid String counter, `TYPE` returns `string`; `GET` returns a numeric string; `EXISTS` confirms presence; and `TTL` reports expiration status. If the key was accidentally turned into a List or Hash, increment/decrement commands return `WRONGTYPE`.

`INFO commandstats` shows counts and total execution time per command type; `SLOWLOG` records only commands exceeding the configured execution threshold and **excludes network latency**. If a hot counter executes many ultra-fast commands, `SLOWLOG` may not flag that key. Combine CPU, QPS, p95/p99 latency, connections, and Java-side metrics to pinpoint root causes.

### 12.2. Common Troubleshooting Table

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `INCR` errors with "not an integer or out of range" | Non-integer String, invalid delta, or overflow | Inspect `GET`, schema, and 64-bit bounds; do not silently reset to 0 |
| `WRONGTYPE` | Same key reused for Hash/List/Set | Check `TYPE` and enforce namespace conventions |
| `DECR` returns negative numbers | Redis enforces no ≥ 0 invariant | Implement atomic check-and-deduct in business logic |
| Counter unexpectedly resets to 1 | Key expired, deleted, or evicted | Verify retention, eviction policy, and write paths |
| `TTL = -1` on a rate-limiter key | Key created without expiry or overwritten by plain `SET` | Fix creation flow with an atomic script and unify write contracts |
| Value increments twice after timeout | Non-idempotent retry | Track request IDs and design deduplication / at-least-once semantics |
| View counts diverge across failover | Replica or persistence missed recent writes | Evaluate RPO/RTO, AOF/RDB settings, and replication |
| High primary CPU despite tiny counter value | Hot key / hot shard, excessive QPS | Shed/batch traffic if allowed, or use controlled sharded counters |

## 13. Practice Exercises

### Exercise 1 — Predicting State and Replies

On a lab Redis instance, run:

```redis
DEL lesson:practice:counter
DECR lesson:practice:counter
INCRBY lesson:practice:counter 8
DECRBY lesson:practice:counter 3
INCR lesson:practice:counter
GET lesson:practice:counter
```

**Answer:** `DECR` creates the key with `-1`; `INCRBY 8` yields `7`; `DECRBY 3` yields `4`; `INCR` yields `5`; `GET` returns the String `"5"`.

### Exercise 2 — TTL and Invalid Data

1. Create a key holding `10` with a 30-second TTL.
2. Call `INCR` twice; verify `TTL` did not become `-1`.
3. Call `SET key 99`; explain why the TTL was cleared by default.
4. Write the String `"1.2"` to the key, call `INCR`, and check whether the key was modified.
5. Try incrementing a counter at the 64-bit maximum integer; explain the error.

### Exercise 3 — Two Concurrent Java Workers

Initialize a counter to 0; run two Java task groups, each calling `INCR` 1,000 times, and wait for all completions. Provided all 2,000 commands are acknowledged by the server with no competing writes/deletes and no data loss, the final value must equal 2,000.

Now replace each `INCR` with `GET` → compute → `SET`. Observe lost updates when multiple threads read the same stale value. To reproduce contention reliably in a lab, synchronize when the two threads perform their reads instead of relying on accidental timing overlap.

### Exercise 4 — Designing a Rate Limiter

Design a limiter of **20 requests per minute per user**. Requirements:

- Keys include user ID and UTC minute identifier; all instances generate identical keys.
- Each request increments the counter and sets a controlled TTL inside an atomic script.
- Above 20, the API returns a rate-limited response; Redis timeouts must be handled as distinct errors.
- Explain why two adjacent minutes can permit up to 40 requests in a short burst.
- Describe how to test behavior when a user is near 20 and concurrent requests arrive.

### Exercise 5 — Handling Retries and Idempotency

A service handles `order-created` events and runs `INCR metric:orders`. Redis executes the increment, but the reply is lost over the network. Upon redelivery of the same `eventId`, the service increments again. Design a mechanism to recognize processed events, determine marker retention duration, evaluate memory cost, and analyze what happens if an event arrives after the marker expires. Distinguish incrementing accurately in Redis from **exactly-once event processing** end-to-end.

## 14. Self-Check Questions

1. Does `INCR` return the value before or after incrementing? Why does `GET` return a different reply type?
2. What does `DECR` on a nonexistent key return, and what does Redis store?
3. Does `INCR` treat an empty string `""` the same as a nonexistent key?
4. What are the minimum and maximum values of a Redis counter? What happens on overflow?
5. Can you run `INCRBY key -5`? How should Java code validate arguments?
6. Why do concurrent `INCR` calls avoid lost updates while `GET + SET` can lose them?
7. Does `INCR` remove an existing TTL? What about `SET`?
8. Why can separate `INCR` and `EXPIRE` calls leave a counter without a TTL?
9. Can retrying a counter after a timeout increment it twice? What must be added if business rules forbid that?
10. Why is `DECRBY` alone insufficient to enforce non-negative stock?
11. Does Redis Cluster distribute a single hot String counter across multiple primaries?
12. When switching from `INCR` to `HINCRBY`, how do key layout and TTL behavior change?

## 15. Principles to Remember

| When You Need | Choose | Keep in Mind |
|---|---|---|
| Add 1 | `INCR key` | Initializes from 0 if missing; returns post-increment integer |
| Subtract 1 | `DECR key` | Can produce negative values |
| Add an integer delta | `INCRBY key n` | Argument must be a valid integer; result stays within signed 64-bit bounds |
| Subtract an integer delta | `DECRBY key n` | Does not enforce business lower bounds automatically |
| Counter with TTL | Counter command + atomic expiry when needed | Increment/decrement keeps existing TTL but never sets TTL on a new key |
| Conditional increment/decrement | Script/Function or suitable transaction/primitive | One atomic command differs from an atomic multi-step workflow |
| Events with retries | Idempotency / deduplication | `INCR` is not idempotent |
| Extremely high-traffic counter | Consider bucketing, batching, or another pipeline | Measure hot keys and weigh aggregation/consistency costs |

The four commands `INCR`, `DECR`, `INCRBY`, and `DECRBY` provide a direct, efficient way to update **Redis Strings containing integers**. They deliver single-command atomicity on a single server, while any additional guarantees around TTLs, business bounds, durability, and retry correctness must be explicitly engineered by the application.

### Official References

- [Redis INCR](https://redis.io/docs/latest/commands/incr/) — command semantics, missing-key behavior, and complexity.
- [Redis DECR](https://redis.io/docs/latest/commands/decr/) — decrement by one.
- [Redis INCRBY](https://redis.io/docs/latest/commands/incrby/) — increment by an arbitrary integer.
- [Redis DECRBY](https://redis.io/docs/latest/commands/decrby/) — decrement by an arbitrary integer.
- [Redis EXPIRE](https://redis.io/docs/latest/commands/expire/) — key expiration and interaction with value-modifying commands.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — command grouping and transaction limits.
