# HINCRBY and HINCRBYFLOAT in Redis Hash

> **Chapter:** Hash  
> **Scope:** Redis Hash in key–value systems; integer counters, floating-point metrics, atomicity, data types, data expiration, load management, and access from Java Jedis.

A Redis Hash stores multiple **field → value** pairs under a single key. Values are stored as strings, yet Redis can interpret a field's content as a number to perform server-side addition directly. Two key commands are **`HINCRBY`** for integers and **`HINCRBYFLOAT`** for floating-point numbers. They are useful when a record holds multiple counters, such as view counts, error counts, purchase counts, or metrics with fractional parts.

Instead of reading a number into Java, adding to it, and writing it back, these two commands **read the current value, add an increment, and store the result in one Redis operation**. This both reduces round trips and prevents lost updates common when concurrent requests increment the same field. However, single-increment atomicity does not automatically guarantee end-to-end exactly-once business execution, does not prevent decrementing below zero, and does not replace TTL, type validation, or load limits.

After studying this lesson, you will be able to:

- Explain the syntax, key/field creation conditions, and return values of both commands.
- Choose integer or floating-point types appropriately and detect format errors, overflow, and non-finite numbers.
- Distinguish atomic increments from a `HGET → compute → HSET` workflow.
- Analyze the effects of key TTL, field TTL, overwrite operations, and data expiration timing.
- Design per-user counters, metric groups, and time-windowed counters with retry deduplication.
- Use Java Jedis to update counters, check results, and track operational metrics.

## 1. A Hash Is a Group of Fields Under the Same Key

Example representing counters for a user:

```text
Key: stats:user:17                  (Redis Hash)
├── page_views      → "120"
├── purchases       → "8"
├── refunds         → "1"
└── avg_load        → "0.75"
```

These values are **fields within the same key**, not four independent Redis keys. You can read, write, and increment individual fields:

```redis
HSET stats:user:17 page_views 120 purchases 8 refunds 1 avg_load 0.75
HGET stats:user:17 page_views
HINCRBY stats:user:17 page_views 1
HINCRBYFLOAT stats:user:17 avg_load 0.05
```

The key name chooses the shared storage unit, while the field name identifies the metric. A Hash can hold a few fields or many; you should not assume every kind of counter belongs inside a single large Hash.

### 1.1. When to Use a Hash Instead of Multiple String Keys?

| Storage approach | Example | Characteristics |
| --- | --- | --- |
| One String key per counter | `INCRBY stats:user:17:views 1` | Per-key TTL, more keys overall |
| Multiple fields in one Hash | `HINCRBY stats:user:17 views 1` | Groups fields by entity, shared key TTL |
| One JSON string holding all metrics | `GET` then `SET` new JSON | Hard to update a contended counter with plain read–write |

A Hash works well when fields belong to the same entity, share ownership scope, and have a manageable field count. If each counter needs to expire independently, evaluate the Redis version's **hash field expiration** feature or partition across keys.

## 2. HINCRBY: Incrementing or Decrementing an Integer Field

Syntax:

```redis
HINCRBY key field increment
```

- `key`: Redis key holding the Hash.
- `field`: field to update.
- `increment`: **signed integer**, positive to increment, negative to decrement; `0` adds zero.

Example on a test Redis instance:

```redis
HSET lab:hash:005:stats views 10 errors 3
HINCRBY lab:hash:005:stats views 5
HINCRBY lab:hash:005:stats errors -1
HINCRBY lab:hash:005:stats new_visitors 1
HMGET lab:hash:005:stats views errors new_visitors
```

Expected results for the three increments:

```text
HINCRBY views 5         → 15
HINCRBY errors -1       → 2
HINCRBY new_visitors 1  → 1
HMGET ...               → ["15", "2", "1"]
```

The direct return value of `HINCRBY` is the **new integer value of the field**. Subsequent `HGET` or `HMGET` calls read back the content as Strings.

### 2.1. Non-Existent Key or Field

Redis automatically handles the following cases:

| Before command | Operation example | After command |
| --- | --- | --- |
| Hash key does not exist | `HINCRBY newhash clicks 1` | Creates a Hash key, field `clicks = 1` |
| Hash exists, field does not exist | `HINCRBY stats downloads 7` | Field is treated as starting at `0`, then incremented to `7` |
| Field holds a valid integer string | `HINCRBY stats views -3` | Stores the new integer |
| Field holds non-integer content | `HINCRBY stats name 1` | Returns an error; does not concatenate strings |
| Key holds String, List, Set, etc. | `HINCRBY not_a_hash views 1` | `WRONGTYPE` error |

Self-check example:

```redis
HINCRBY lab:hash:005:fresh items 4
TYPE lab:hash:005:fresh
HGET lab:hash:005:fresh items
TTL lab:hash:005:fresh
```

The newly created Hash has field `items = "4"`. Without an explicit expiration command, a new key typically has `TTL = -1`, meaning it persists with no TTL limit.

### 2.2. 64-Bit Integer Limits and Overflow Errors

`HINCRBY` accepts values within the signed 64-bit integer range:

```text
Min = -9,223,372,036,854,775,808
Max =  9,223,372,036,854,775,807
```

If the addition produces a result outside this range, Redis returns an **overflow** error. There is no default wrap-around to 0 or saturation at the maximum value.

Test on an isolated key in a learning environment:

```redis
HSET lab:hash:005:bounds amount 9223372036854775807
HINCRBY lab:hash:005:bounds amount 1
HGET lab:hash:005:bounds amount
```

The increment command is expected to return an overflow error; the existing value should still be checked/observed after the error. In Java applications, do not downcast the result to a 32-bit `int` if real-world data can exceed 32-bit integer bounds; corresponding Jedis methods typically work with `long`/`Long`.

### 2.3. A Field Holding "12.5" Is Not an Integer

`HINCRBY` does not automatically round decimal fields:

```redis
HSET lab:hash:005:invalid count "12.5"
HINCRBY lab:hash:005:invalid count 1
```

The result is an error because the current string cannot be interpreted as a valid integer. If the schema requires an integer counter, prevent other clients from writing improperly formatted values to the same field. For floating-point numbers, look at `HINCRBYFLOAT`.

## 3. HINCRBYFLOAT: Incrementing or Decrementing a Floating-Point Field

Syntax:

```redis
HINCRBYFLOAT key field increment
```

This command interprets the current value and `increment` as floating-point numbers, performs addition, and stores the result. A negative `increment` decrements the value. Non-existent keys or fields are likewise initialized from `0`.

```redis
HSET lab:hash:005:measure temperature 21.5
HINCRBYFLOAT lab:hash:005:measure temperature 0.25
HINCRBYFLOAT lab:hash:005:measure temperature -1.1
HINCRBYFLOAT lab:hash:005:measure humidity 0.5
HMGET lab:hash:005:measure temperature humidity
```

Mathematically expected values across the steps:

```text
temperature: 21.5 → 21.75 → 20.65
humidity:    (missing) → 0.5
```

In Redis, the `HINCRBYFLOAT` reply is a **bulk string** representing the new number, such as `"20.65"`, rather than a RESP integer reply. A Java client can parse this value into a `double`. Do not build whole-system string comparisons assuming every floating-point string formats decimal points, digits, or trailing zeros identically.

### 3.1. Floating-Point Numbers and Precision

With floating-point values, distinguish:

- **Mathematically expected value:** adding `0.1 + 0.2` yields `0.3`.
- **Computer representation:** floating-point arithmetic can introduce tiny rounding inaccuracies.
- **String returned by Redis:** Redis normalizes the result to a numeric string representation for storage/exchange, yet that does not turn floating-point values into exact decimal numbers for every business domain.

Floating-point values are convenient for temperatures, ratios, measurements, and statistics that tolerate defined rounding error. For **currency or amounts that must be exact down to the smallest unit**, prefer integers in the smallest unit (VND, xu, cents, etc.) with `HINCRBY`. Do not use floats to represent money where every addition/subtraction must be strictly exact.

Examples:

```text
price_vnd      = 125000         → HINCRBY, integer VND
amount_cents   = 1299           → HINCRBY, integer cents
cpu_load       = 0.875          → HINCRBYFLOAT if business rules allow
sensor_offset  = -0.125         → HINCRBYFLOAT if rounding rules are defined
```

### 3.2. Wrong Type, Non-Numeric Strings, and Non-Finite Numbers

The command can return an error if:

1. `key` holds data of a type other than Hash.
2. The content of `field` cannot be parsed as a valid floating-point number.
3. `increment` cannot be parsed as a valid floating-point number.
4. The operation produces an invalid result such as NaN or infinity.

`HINCRBYFLOAT` should not be treated as a sanitizer for dirty data. For example:

```redis
HSET lab:hash:005:badfloat ratio "unknown"
HINCRBYFLOAT lab:hash:005:badfloat ratio 0.25
```

Input constraints must be validated at the API boundary, while still handling Redis errors because another writer might modify data after client validation.

### 3.3. Replication and AOF for Floating-Point Increments

Redis computes the floating-point result and, when propagating `HINCRBYFLOAT` to replicas or the Append Only File, writes an equivalent `HSET` operation containing the computed value. This prevents floating-point computation differences across execution environments during recovery or replication.

That **does not mean** a system using asynchronous replicas will immediately read every new value right after the primary responds. Replication lag, failover, and persistence policies still must be analyzed separately.

## 4. Comparing the Two Commands

| Criterion | `HINCRBY` | `HINCRBYFLOAT` |
| --- | --- | --- |
| Numeric data | Signed 64-bit integer | Floating-point number |
| Increment | Negative, positive, or 0 integer | Negative, positive, or 0 float |
| Key does not exist | Creates new Hash | Creates new Hash |
| Field does not exist | Starts from `0` | Starts from `0` |
| Return value | RESP integer | Bulk string |
| Typical errors | Wrong type; not integer; overflow | Wrong type; not float; NaN/Infinity |
| Stated complexity | `O(1)` | `O(1)` |
| Use cases | Views, call counts, currency in minor units | Measurements, ratios, quantities accepting rounding |
| Single-call atomicity | Yes, on one Redis node | Yes, on one Redis node |
| Auto-created TTL for new key | No | No |

**`O(1)` does not mean zero cost.** Redis still has to parse and format the numeric value, dispatch the command, and transmit the response. An oversized Hash, a hot key, or hundreds of thousands of increments per second can still put pressure on a single Redis node.

## 5. Why Is a Single Increment Atomic?

Compare two ways to update a page view counter.

**Unsafe approach when multiple clients run concurrently:**

```text
Client A: HGET stats views  → "10"
Client B: HGET stats views  → "10"
Client A: HSET stats views 11
Client B: HSET stats views 11
Final result: 11, despite two increments → one update lost
```

**Using an atomic increment command:**

```redis
HINCRBY stats views 1
```

When both A and B send this operation to the same Redis node, each increment executes as an independent, ordered command, and assuming no other operation interferes, the final value increases by 2. You do not need application-level locks merely to protect a single field increment.

### 5.1. Atomicity Has Bounded Scope

The atomicity of `HINCRBY`/`HINCRBYFLOAT` **covers only one update to one field**. The following cases require separate analysis:

- Incrementing `successful` and incrementing `total` are **two commands** if issued as two calls; another client can read an intermediate state in between.
- Reading a field, checking quota, and subtracting 1 with `HINCRBY ... -1` is **two steps**; another client can exceed the quota during the gap.
- Calling Redis and then writing related data to PostgreSQL/Kafka does not form a distributed transaction.
- Execution of an increment by Redis does not mean the result is already synchronized to replicas or flushed to disk under all configurations.

If multiple Redis commands on the same node must run consecutively without interleaving, consider `MULTI`/`EXEC`; if conditional logic based on current values is needed inside a single operation, consider a Redis Lua script or Function. Do not use pipelining as a substitute for atomicity guarantees.

### 5.2. Quota Example: Cannot Go Negative

Suppose `quota:user:17 available` equals 1 and two requests both want to deduct 1. If each request runs:

```text
HGET quota:user:17 available
if current > 0:
    HINCRBY quota:user:17 available -1
```

both could read 1 and then decrement down to -1. `HINCRBY` is atomic on its own, yet the `current > 0` check happened outside Redis.

One implementation pattern uses a script to **read, check, and update in a single execution**. Here is an illustrative Lua script for small quotas that do not exceed Lua's safe integer precision via `tonumber`:

```lua
-- KEYS[1]: Hash key, ARGV[1]: field to deduct.
-- Deduct exactly 1 unit only if current >= 1.
local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = tonumber(raw or '0')
if current == nil or current < 1 or current ~= math.floor(current) then
    return redis.error_reply('NO_AVAILABLE_QUOTA')
end
return redis.call('HINCRBY', KEYS[1], ARGV[1], -1)
```

This is an **illustrative pattern** for small integer quotas; when values near 64-bit boundaries are needed, do not rely on `tonumber` casually due to Lua's integer precision limits. If quota is critical business data, you must also handle idempotency on request retries, cross-system failures, and quota replenishment.

## 6. Returning a New Value Does Not Mean Exactly-Once from the Client's Perspective

Suppose a service sends:

```redis
HINCRBY stats:order:17 processed 1
```

Redis processes the command, yet the connection drops **before Java receives the response**. Java only sees a timeout. If the client automatically retries, `processed` can increment a second time. Command-level atomicity **does not solve business-level exactly-once semantics**.

| Operation type | On retry after timeout | What to do? |
| --- | --- | --- |
| Incrementing views for approximate stats | Small duplicates may be acceptable | Define and document accuracy expectations |
| Incrementing processed items / billing | Duplicates can corrupt ledgers | Attach an idempotency key/event ID and deduplicate |
| Deducting bounded quota | Could deduct twice for one request | Check request ID atomically alongside quota update |
| Incrementing real-time metrics | Depends on analytics goal | Use sequences/windowed aggregation |

An event-driven design can track applied event IDs in a Set or suitable structure, then within a script check the ID, increment the counter, and record the processed marker. The deduplication marker's TTL must be aligned with how long messages can be redelivered. `HINCRBY` itself has no request ID parameter.

### 6.1. Do Not Issue Arbitrary Compensating Decrements After a Timeout

If a timeout occurs, blindly sending `HINCRBY ... -1` to "undo" can make the counter even more wrong when the original command **never executed at all**. For business events, establish an authoritative source of truth for reconciliation alongside conditional deduplication/reversal mechanisms.

## 7. Hash Key TTL and Per-Field Expiration

### 7.1. Whole-Hash TTL

`EXPIRE` sets an expiration on the **key** holding the Hash. When the key expires, all fields inside vanish together:

```redis
HINCRBY lab:hash:005:window requests 1
EXPIRE lab:hash:005:window 300
TTL lab:hash:005:window
HINCRBY lab:hash:005:window requests 1
TTL lab:hash:005:window
```

An `HINCRBY` on a field of an existing key **does not automatically renew the key's TTL**. Over time, subsequent `TTL` calls return smaller values; once expired, the key disappears and a new `HINCRBY` can create another Hash with the same name but no TTL. Thus you must distinguish "incrementing a value" from "extending a lifetime."

On a non-existent key:

```redis
HINCRBY lab:hash:005:new_window requests 1
TTL lab:hash:005:new_window
```

`TTL` is typically `-1` unless an expiration command is run. When using counters for time windows, **forgetting to set TTL on creation** can cause keys to accumulate indefinitely.

### 7.2. Organizing Time Windows

For example, storing one Hash per hour where each field is an event type:

```text
stats:api:2026-11-29:08
├── ok        → "1250"
├── timeout   → "37"
└── error     → "12"
```

```redis
HINCRBY stats:api:2026-11-29:08 ok 1
EXPIRE stats:api:2026-11-29:08 86400 NX
```

`EXPIRE ... NX` (supported in Redis 7.0+) sets the TTL only if the key does not already have an expiration. This is useful for maintaining a fixed TTL, yet **the two commands above are not atomic**: if the client disconnects after `HINCRBY` and before `EXPIRE`, the key may remain without a TTL. For strict workloads, bundle creation check + `HINCRBY` + `EXPIRE` into a script/Function, or structure writers around another consistent flow.

If you want the TTL recalculated from the latest request, omitting `NX` makes every `EXPIRE` extend the lifetime of the entire Hash. That is **sliding expiration**, distinct from fixed-window TTL. Choose the right business semantics.

### 7.3. Hash Field Expiration Since Redis 7.4

Redis 7.4 introduced expiration at the **field** level with commands such as `HEXPIRE`, `HPEXPIRE`, `HTTL`, `HPTTL`, and `HPERSIST`. Example on a supported version:

```redis
HSET lab:hash:005:fieldttl a 10 b 20
HEXPIRE lab:hash:005:fieldttl 60 FIELDS 1 a
HTTL lab:hash:005:fieldttl FIELDS 1 a
HINCRBY lab:hash:005:fieldttl a 1
HTTL lab:hash:005:fieldttl FIELDS 1 a
```

According to Redis documentation for `HEXPIRE`, operations that **modify a field value in place without replacing it with a new value under overwrite semantics** preserve the field TTL; commands that overwrite or delete fields such as `HSET` or `HDEL` can clear the corresponding field expiration. `HINCRBY` mutates the existing numeric value, so distinguish it from `HSET` when designing field lifecycles. Verify behavior on your exact Redis version, especially with managed Redis services.

**Key TTL still takes precedence over lifetime**: if both the Hash key and a field have TTLs, when the key expires all fields are lost, even fields with longer remaining lifetimes. Do not assume an `HTTL` longer than `TTL` lets a field outlive its key.

## 8. Counter Design: Fields, Keys, Versioning, and Partitioning

### 8.1. One Hash per User

```text
metrics:user:17
  views:         "102"
  likes:         "19"
  shares:        "3"
  revenue_cents: "120050"
```

Pros: aligns closely with the business object, easy to use `HGET`/`HMGET` for needed fields, and atomic numeric updates with `HINCRBY`.

Cons: Hashes that accumulate more fields than expected are prone to full reads via `HGETALL`, costing time and bandwidth. If fields require distinct TTLs, you must evaluate Redis 7.4+ or split keys by lifecycle.

### 8.2. One Hash per Window and Metric Group

```text
api:metrics:2026-11-29T08
  /login:success  → "500"
  /login:error    → "12"
  /cart:success   → "1030"
```

Each API call updates one field. You can configure a window-level TTL and scan incrementally with `HSCAN`. However, if a single hour produces millions of unique endpoint/client combinations, one Hash can grow too large. In that case, consider sharding by tenant, endpoint, smaller time buckets, or appropriate hash tags to spread load.

### 8.3. Hot Keys and Redis Cluster

`HINCRBY`/`HINCRBYFLOAT` are single-key commands. In Redis Cluster, a key routes to the node owning its hash slot. Different fields inside **the same Hash key** also live on that same node; you cannot use hash tags to split fields of one Hash across multiple nodes.

If all services concurrently increment hundreds of thousands of fields inside `stats:global`, the node holding that key can become a hotspot. Measure throughput in commands/sec, p95/p99 latency, and CPU, then consider **sharded counters** (multiple keys per shard) or partitioning by user/tenant/time bucket with read-side aggregation. Sharded designs increase total-read cost, so use them only for measured bottlenecks.

### 8.4. Avoid Overloading One Field with Multiple Meanings

Do not use `balance` to store Vietnamese Dong in one place and US Dollars or percentages elsewhere. Encode units explicitly in field names:

```text
orders_count
amount_vnd
revenue_cents
cpu_load_ratio
latency_ms_sum
```

If a field changes units or schema, perform a controlled migration with versioned namespaces. Keeping the same field name while changing its format from integer to a JSON string will break `HINCRBY`.

## 9. Java Jedis: Incrementing Integers and Floats

The example below uses a `JedisPool` configured and managed according to application lifecycle. In production, host, ACL/TLS, connect timeouts, command timeouts, and pool size must come from deployment configuration without hard-coded secrets.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class MetricsService {
    private final JedisPool pool;

    public MetricsService(JedisPool pool) {
        this.pool = pool;
    }

    public long countPageView(long userId) {
        String key = "metrics:user:" + userId;
        try (Jedis jedis = pool.getResource()) {
            // HINCRBY is executed atomically by Redis.
            return jedis.hincrBy(key, "page_views", 1L);
        }
    }

    public double addSensorReading(long deviceId, double delta) {
        if (!Double.isFinite(delta)) {
            throw new IllegalArgumentException("delta must be finite");
        }

        String key = "metrics:device:" + deviceId;
        try (Jedis jedis = pool.getResource()) {
            // Redis replies with a string; Jedis decodes it to Double.
            return jedis.hincrByFloat(key, "offset", delta);
        }
    }

    public long decreasePending(long userId) {
        String key = "metrics:user:" + userId;
        try (Jedis jedis = pool.getResource()) {
            return jedis.hincrBy(key, "pending", -1L);
        }
    }
}
```

In Jedis, `hincrBy` typically returns `long`/`Long` and `hincrByFloat` returns `double`/`Double`; exact types depend on the API version. The example avoids creating a new connection per HTTP request and uses try-with-resources to **return the connection to the pool**.

The `decreasePending` method only illustrates a negative delta; it **does not enforce a floor of 0**. If `pending` must never go negative, use an atomic check-and-decrement mechanism like the quota pattern, alongside duplicate-retry protection.

### 9.1. Separating Data Errors from Network Errors

Java code should handle these separately:

- **Data errors:** field is not an integer/float, wrong key type, overflow. Retrying the exact same command with the same data generally will not fix these.
- **Infrastructure errors:** timeouts, connection drops, failover, pool exhaustion. Policy-driven backoff and retry may help, though for increments you must evaluate duplicate-execution risks.
- **Business errors:** insufficient quota, already-processed event, out-of-schema field. Return a clear error to the caller without blindly incrementing or decrementing further.

Never log passwords or entire sensitive Hash payloads on error. Track metrics for errors by command type, retry frequency, and end-to-end latency.

## 10. Performance and Observability in Redis Systems

Both commands have stated `O(1)` complexity relative to field count, yet incrementing a hot key heavily still funnels through its owning Redis node. If each HTTP request makes 20 sequential `HINCRBY` calls, **round trips** can dominate latency. Pipelining independent operations reduces wait time, though pipelining does not turn 20 increments into a transaction and does not ensure exactly-once execution on retry.

| Question | Command/metric | Interpretation |
| --- | --- | --- |
| How many fields does the Hash have? | `HLEN key` | Field count; does not reveal total bytes |
| What is a field's current value? | `HGET key field` | One specific field |
| Need to read several fields? | `HMGET key field...` | Fetch only what is needed |
| Need to traverse a large Hash? | `HSCAN key cursor ...` | Incremental scan; `COUNT` is only a hint |
| Estimated memory footprint of Hash? | `MEMORY USAGE key` | Includes overhead; sampled depending on options |
| Are increment commands slow on server? | `INFO commandstats`, `SLOWLOG GET` | Slowlog excludes network round-trip time |
| Is the system seeing latency spikes? | `LATENCY DOCTOR`, client p95/p99 | Combine Redis and Java metrics |
| Does the key/field have a TTL? | `TTL key`, `HTTL ...` on supported Redis | Distinguish key TTL and field TTL |

Fetching everything via `HGETALL` typically has `O(N)` complexity where `N` is the number of fields; avoid calling it on every request just to read one counter. `HINCRBY` on a single field has a completely different cost profile from `HGETALL` on a Hash with millions of fields.

### 10.1. Diagnostic Sample in a Test Environment

```redis
TYPE lab:hash:005:stats
HLEN lab:hash:005:stats
HGET lab:hash:005:stats views
MEMORY USAGE lab:hash:005:stats
INFO commandstats
SLOWLOG GET 10
```

Combine with application-side metrics: increments/second, connection-pool borrow wait time, in-flight command count, RTT, `WRONGTYPE`/overflow error rates, timeouts, and duplicate-processed events. A single fast run does not prove the system handles high concurrency.

## 11. Use Cases and Corresponding Choices

| Requirement | Appropriate choice | Constraints |
| --- | --- | --- |
| Per-user view count | `HINCRBY metrics:user:17 views 1` | Is slight overcounting on retry acceptable? |
| Count errors and successes | Two integer fields in a Hash | Two increments do not automatically form a consistent snapshot |
| Money in cents | `HINCRBY ... revenue_cents delta` | Integer units, check overflow and idempotency |
| Temperature offset adjustment | `HINCRBYFLOAT ... offset delta` | Accepts float rounding/formatting |
| Non-negative inventory | Script/Function checks then `HINCRBY` | Must enforce invariant and prevent duplicate processing |
| Requests per minute | Timestamped Hash + TTL | Whole-key TTL; handle windows and key creation atomically |
| Very high-throughput global counters | Partition keys/shard if bottlenecked | Read-side aggregation and consistency |
| Metrics with separate lifecycles | Split keys or Redis 7.4+ field TTL | Check compatibility and key expiring earlier |

When Redis acts as a cache or temporary counter layer, losing some increments after an incident may be acceptable if counts can be recomputed from the source of truth. For ledgers, transaction limits, or data requiring strict durability, do not rely solely on a Redis Hash without durable writes, reconciliation, and proper retry/failover semantics.

## 12. Hands-On Practice on an Isolated Redis Instance

Run on a test Redis server using only keys prefixed with `lab:hash:005:`. Never run database-wide flush commands.

### 12.1. Integer Counter

```redis
HINCRBY lab:hash:005:practice visits 1
HINCRBY lab:hash:005:practice visits 4
HINCRBY lab:hash:005:practice visits -2
HGET lab:hash:005:practice visits
TYPE lab:hash:005:practice
```

Expect the three increments to return `1`, `5`, `3` in order; the final field holds string `"3"` and the key has type `hash`.

### 12.2. Floating-Point Counter

```redis
HINCRBYFLOAT lab:hash:005:practice temperature 0.5
HINCRBYFLOAT lab:hash:005:practice temperature 1.25
HINCRBYFLOAT lab:hash:005:practice temperature -0.25
HGET lab:hash:005:practice temperature
```

Expected values are `0.5`, `1.75`, `1.5`; note that `HINCRBYFLOAT` returns a string whereas `HINCRBY` returns an integer. Do not infer absolute decimal precision for all arithmetic from these results.

### 12.3. Controlled Error Testing

```redis
HSET lab:hash:005:errors non_integer "1.5"
HINCRBY lab:hash:005:errors non_integer 1
SET lab:hash:005:not_hash "hello"
HINCRBY lab:hash:005:not_hash visits 1
HSET lab:hash:005:limits v 9223372036854775807
HINCRBY lab:hash:005:limits v 1
```

Record the three error types: non-integer field, wrong key type, and overflow. Afterward, read the old values to confirm failed commands did not alter existing data.

### 12.4. Key and Field TTL

```redis
HINCRBY lab:hash:005:expiring requests 1
TTL lab:hash:005:expiring
EXPIRE lab:hash:005:expiring 120
HINCRBY lab:hash:005:expiring requests 1
TTL lab:hash:005:expiring
```

If Redis supports hash field expiration (Redis 7.4+), also test:

```redis
HSET lab:hash:005:fieldttl count 2
HEXPIRE lab:hash:005:fieldttl 120 FIELDS 1 count
HTTL lab:hash:005:fieldttl FIELDS 1 count
HINCRBY lab:hash:005:fieldttl count 1
HTTL lab:hash:005:fieldttl FIELDS 1 count
```

Expect `HTTL` to remain positive after incrementing and decrease over time, unless the field has expired or environment policy differs. Do not run `HEXPIRE`/`HTTL` on unsupported Redis versions.

### 12.5. Cleaning Up Lab Keys

```redis
UNLINK lab:hash:005:stats lab:hash:005:fresh lab:hash:005:bounds
UNLINK lab:hash:005:invalid lab:hash:005:measure lab:hash:005:badfloat
UNLINK lab:hash:005:window lab:hash:005:new_window lab:hash:005:fieldttl
UNLINK lab:hash:005:practice lab:hash:005:errors lab:hash:005:not_hash
UNLINK lab:hash:005:limits lab:hash:005:expiring
```

Other analytical examples do not create real keys. Never run `FLUSHDB`, `FLUSHALL`, or `KEYS *` on a shared Redis instance for cleanup.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| `HGET → add in Java → HSET` under concurrent increments | Lost updates | Use `HINCRBY` or `HINCRBYFLOAT` directly |
| Calling `HINCRBY` on a field holding `"10.25"` | Non-integer error | Standardize schema or use float command as required |
| Using floats for exact monetary sums | Rounding errors | Store smallest currency unit as integer |
| Ignoring overflow checks | Errors when counters grow huge | Enforce business bounds and monitor thresholds |
| Treating `HINCRBY ... -1` as non-negative subtraction | Counter can drop below 0 | Perform conditional updates via script/transaction |
| Retrying the same command after timeout | Can increment twice | Use event/request idempotency and deduplication |
| Incrementing a counter on a new key without setting TTL | Keys accumulate forever | Set TTL on creation; handle windows atomically |
| Assuming HINCRBY automatically extends key TTL | Key expires despite ongoing activity | Define fixed vs. sliding TTL clearly |
| Assuming every field has independent TTL across all Redis versions | Unsupported or unexpected behavior | Check Redis 7.4+ and field-TTL commands |
| Concentrating all counters into one global Hash | Hot key, huge read payloads | Partition by user/tenant/window or shard when needed |
| Using `HGETALL` to read a single metric | Response size and CPU grow with field count | Use `HGET`/`HMGET` |
| Assuming increment commands form a transaction with external databases | Divergence when one step fails | Build idempotency and sync/reconciliation mechanisms |

## 14. Self-Check Questions

**Question 1.** What happens when `HINCRBY new:hash views 3` runs on a non-existent Redis key? What is returned, and does the key have a TTL?

**Question 2.** Does `HINCRBY stats views -10` automatically guarantee `views` stays non-negative? When do business conditions need to be added?

**Question 3.** Why does `HINCRBYFLOAT` return a bulk string in the Redis protocol while `HINCRBY` returns an integer? What should Java applications watch out for?

**Question 4.** Two requests both read 10 and call `HSET` to write 11. Why can the final value be 11 instead of 12, and which command fixes this race?

**Question 5.** A client times out after `HINCRBY`. Can you be sure Redis did not execute the command? Why is unconditional retry dangerous for payment counters?

**Question 6.** A Hash has a 60-second TTL. Does every `HINCRBY` call automatically reset the TTL back to 60 seconds? What happens if the key expires before the next increment?

**Question 7.** Redis 7.4+ supports per-field TTL. How do `HEXPIRE` and `HTTL` differ from `EXPIRE` and `TTL`? What happens if the whole-Hash TTL expires first?

**Question 8.** Why can a `metrics:global` Hash with many fields become a hotspot in Redis Cluster? Can fields of one Hash be spread across multiple nodes?

**Question 9.** When should you choose `HINCRBY` vs. `HINCRBYFLOAT`? Give one example where floating-point should never be used due to precision requirements.

**Answer hints:** (1) Creates a Hash and sets field to 3; no TTL by default. (2) No; requires a script/Function or atomic conditional workflow. (3) Float command returns string representation of result; client must decode per API and manage rounding error. (4) Lost update from split read–write; use HINCRBY. (5) No; it may have executed and lost the reply, requiring idempotency. (6) No; key may expire and later be recreated without TTL. (7) Field TTL vs. key TTL; if the key expires, all fields disappear. (8) One key maps to one slot/node; split across keys or shard. (9) Integers for counts/minor-unit money, floats for measurements accepting bounded rounding error.

## References

- [Redis HINCRBY — syntax, 64-bit integers, replies, and complexity](https://redis.io/docs/latest/commands/hincrby/)
- [Redis HINCRBYFLOAT — float formatting, results, and replication/AOF](https://redis.io/docs/latest/commands/hincrbyfloat/)
- [Redis Hashes — data type and hash field expiration](https://redis.io/docs/latest/develop/data-types/hashes/)
- [Redis HEXPIRE — field expiration and commands that preserve/clear field TTL](https://redis.io/docs/latest/commands/hexpire/)
- [Redis HTTL — reading remaining field lifetime](https://redis.io/docs/latest/commands/httl/)
- [Redis EXPIRE — key expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis Transactions — MULTI, EXEC, WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Scripting — executing conditions atomically on the server](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO — commandstats and metrics](https://redis.io/docs/latest/commands/info/)
- [Redis SLOWLOG — measuring server-side command execution time](https://redis.io/docs/latest/commands/slowlog/)

**Takeaway:** `HINCRBY` and `HINCRBYFLOAT` update a field atomically at low cost, yet choosing the right numeric type, key/field TTL, magnitude bounds, business-level concurrency control, and retry handling is what determines whether a counter system operates accurately and reliably.
