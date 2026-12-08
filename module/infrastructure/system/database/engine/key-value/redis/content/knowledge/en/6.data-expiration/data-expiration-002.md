# EXPIRE, PEXPIRE, EXPIREAT, and PEXPIREAT in Redis

## 1. Objectives and Context

Redis is a key–value data store commonly used for caches, sessions, rate-limit counters, temporary state, and short-lived data. In these use cases, the **expiration** of a key is just as important as the value it holds: caches must be refreshed, sessions must expire, and rate-limit counters must be cleared at the right time.

In the **Data Expiration** chapter, the following four commands are the direct ways to set an expiration timestamp on **an existing key**:

- `EXPIRE`: sets a relative time to live, in **seconds**.
- `PEXPIRE`: sets a relative time to live, in **milliseconds**.
- `EXPIREAT`: sets an absolute expiration timestamp, **Unix timestamp in seconds**.
- `PEXPIREAT`: sets an absolute expiration timestamp, **Unix timestamp in milliseconds**.

After this lesson, readers will be able to choose the right command for a given problem, inspect TTL with `TTL` and `PTTL`, use `NX`/`XX`/`GT`/`LT` conditions where supported, and avoid bugs caused by time units, accidental TTL resets, or concurrency across multiple clients.

> **Core takeaway:** These four commands change the expiration timestamp of the **entire key**, regardless of whether that key holds a String, Hash, Set, Sorted Set, List, or Stream. They do not set individual TTLs on a Hash field, a Set member, or a Stream entry.

## 2. How Does Redis Understand Data Expiration?

A key can be in one of three states with respect to expiration:

| State | Meaning | Result of `TTL key` / `PTTL key` |
| --- | --- | --- |
| Does not exist | Key has not been created, was deleted, or has expired | `-2` |
| Exists, no expiration | Key will not expire automatically by TTL; can still be deleted or evicted | `-1` |
| Exists, has expiration | Redis stores the key's expiration timestamp | Remaining seconds / milliseconds |

TTL stands for *time to live*. Internally, Redis represents the expiration point as an absolute timestamp with millisecond precision. When using `EXPIRE key 60`, Redis computes an expiration timestamp from the moment the command is processed; when using `EXPIREAT key timestamp`, the application supplies that timestamp directly.

```text
Time Redis processes the command
          |
          |----- 60 seconds ---|        EXPIRE key 60
          |
          |--------------------|        EXPIREAT key <corresponding Unix timestamp>
                               |
                         Key expires
```

Redis uses a combination of **check on access** (*passive/lazy expiration*) and **periodic active checks** (*active expiration*) to remove expired keys. A key past its expiration is treated as no longer valid when accessed, even though full memory reclamation may not occur at the exact millisecond of expiration. Therefore, memory reclamation timing should not be used as a business clock.

Expiration accuracy also depends on the Redis host's system clock. If the server clock is adjusted or machines have significant clock skew, actual expiration times can shift. For absolute expirations, the machines producing timestamps and the Redis server must agree on Unix time.

## 3. Quick Comparison of the Four Commands

| Command | Basic syntax | Time type | Example | Interpretation |
| --- | --- | --- | --- | --- |
| `EXPIRE` | `EXPIRE key seconds` | Relative, seconds | `EXPIRE cart:u42 900` | Expires 15 minutes after Redis processes the command |
| `PEXPIRE` | `PEXPIRE key milliseconds` | Relative, milliseconds | `PEXPIRE lock:o77 1500` | Expires after about 1.5 seconds |
| `EXPIREAT` | `EXPIREAT key unix-time-seconds` | Absolute, seconds | `EXPIREAT report:q1 1893456000` | Expires at 00:00:00 UTC on 2030-01-01 |
| `PEXPIREAT` | `PEXPIREAT key unix-time-milliseconds` | Absolute, milliseconds | `PEXPIREAT report:q1 1893456000000` | Also 00:00:00 UTC on 2030-01-01 |

The 2030 timestamps in the table only illustrate timestamp meaning; when testing, use a timestamp in the future. Notably, `1893456000` and `1893456000000` represent the exact same instant but differ by a factor of **1,000 in numeric value**. Choosing the wrong unit can cause a key to be deleted immediately or live far longer than intended.

**Choosing a command:** if the rule is "live for N more seconds", use `EXPIRE`; if sub-second resolution is needed, use `PEXPIRE`. If the rule is "expire at a specific point in time", such as end of a reporting period or promotion cutoff time, use `EXPIREAT` or `PEXPIREAT` according to the required resolution.

## 4. EXPIRE: Relative Time to Live in Seconds

### 4.1. Syntax and Return Values

```redis
EXPIRE key seconds [NX | XX | GT | LT]
```

`seconds` is a duration in seconds (integer). Without conditional options, Redis will **set or replace** any existing expiration on the key.

```redis
SET demo:session:u42 "logged-in"
EXPIRE demo:session:u42 1800
TTL demo:session:u42
```

After `EXPIRE ... 1800`, the key has an expiration of approximately 30 minutes. Because time continues elapsing between commands, `TTL` may return a number smaller than `1800`. Do not write automated assertions that require TTL to equal the exact value just set.

Commands that set expiration return an **integer**:

- `1`: the expiration was applied (or the key was deleted immediately because the duration is non-positive).
- `0`: the key does not exist, or the optional condition was not satisfied.

For example, running `EXPIRE missing:key 10` returns `0`; the command **does not create a new key**. If the key exists and the number of seconds is non-positive, such as `EXPIRE demo:key 0`, Redis deletes the key immediately.

### 4.2. Extending and Shortening

```redis
SET demo:cache:product:p104 "cached"
EXPIRE demo:cache:product:p104 600
EXPIRE demo:cache:product:p104 120
TTL demo:cache:product:p104
```

The second `EXPIRE` command **replaces** the 600-second expiration with 120 seconds from the time the second command is processed. Similarly, `EXPIRE ... 900` extends the key to a later time if it has not yet expired.

This point is especially important for features updated concurrently by multiple tasks: one request setting a short TTL can accidentally shorten the expiration set moments earlier by another request. The `GT` and `LT` options allow controlling TTL increases/decreases atomically where supported by the Redis version.

### 4.3. When to Use It?

`EXPIRE` is suitable when second-level precision is enough, such as a 5-minute product cache, a 60-second temporary code, a 30-minute idle session, or a 1-minute window counter. When **creating a new key and setting its TTL at the same time**, consider a write command with an expiration option such as:

```redis
SET demo:cache:product:p104 "cached-value" EX 300
```

This sets both value and expiration in **a single command**, avoiding a gap between `SET` and `EXPIRE` if the client disconnects right after writing the value.

## 5. PEXPIRE: Relative Time to Live in Milliseconds

### 5.1. Syntax and Meaning

```redis
PEXPIRE key milliseconds [NX | XX | GT | LT]
```

One second equals 1,000 milliseconds. `PEXPIRE key 1500` means a 1.5-second lifetime; `PEXPIRE key 300000` is 5 minutes.

```redis
SET demo:short-lived "temporary"
PEXPIRE demo:short-lived 1500
PTTL demo:short-lived
```

`PTTL` reports the remaining lifetime in **milliseconds**. Using `TTL` in this example loses sub-second precision because it has second-level resolution; the value can change quickly during countdown.

Like `EXPIRE`, `PEXPIRE`:

- Applies only to an existing key.
- Overwrites any existing expiration when no extra condition is provided.
- Returns `1` when applied successfully and `0` when it cannot be applied.
- Deletes the key immediately upon receiving `0` or a negative duration instead of waiting for a cleanup cycle.

### 5.2. Resolution Is Not a Real-Time Execution Guarantee

`PEXPIRE` lets you express expirations at millisecond granularity; it **does not mean Redis or the application guarantees executing any action at that exact millisecond**. Network latency, command queues, CPU scheduling, clock drift, and Redis key removal mechanics all affect what is observed.

For distributed locks or leases, simply setting `PEXPIRE lock:key 1500` is not sufficient to guarantee correctness. Ownership tokens, safe renewal/release mechanisms, and protection of downstream resource operations are required; the application must not assume that "because a TTL was set, two owners can never act concurrently".

To create a new value with millisecond precision, you can use:

```redis
SET demo:short-lived "temporary" PX 1500
```

## 6. EXPIREAT: Expiring at a Unix Timestamp in Seconds

### 6.1. Syntax

```redis
EXPIREAT key unix-time-seconds [NX | XX | GT | LT]
```

`unix-time-seconds` is the number of seconds since **00:00:00 UTC on 1970-01-01** (Unix epoch). A timestamp is an absolute point in time; it does not change just because a user is in a different time zone.

For example, at 00:00:00 UTC on 2030-01-01:

```text
Unix timestamp (seconds): 1893456000
ISO 8601 (UTC):           2030-01-01T00:00:00Z
```

To illustrate when this point in time **has not arrived yet**, we can create a key and set the deadline:

```redis
SET demo:campaign:2030 "active"
EXPIREAT demo:campaign:2030 1893456000
TTL demo:campaign:2030
```

If you run this example on or after 2030-01-01 UTC, the key will be deleted immediately. The purpose of the example is to show how timestamps are interpreted, not to recommend a fixed expiration date for every environment.

### 6.2. Suitable Use Cases

`EXPIREAT` is useful when a group of keys must share a **common cutoff time**:

- Caching information for a promotion ending at a defined UTC timestamp.
- Reporting-period data that must expire after the cutoff hour.
- State valid only until the end of a session or business schedule.

For instance, if all keys of a campaign must expire at 00:00 UTC, having different clients compute `EXPIRE key remainingSeconds` can produce discrepancies due to how time is sampled and latency. Using the same `EXPIREAT key deadline` ensures Redis records the exact same expiration point across keys, provided clients agree on the timestamp.

**Watch out for time zones:** a requirement like "expire at 23:59 on December 31 in Vietnam" must be converted into a UTC instant using a time-zone-aware date/time library before extracting the Unix timestamp. Do not manually assemble day/month/hour numbers and assume they are UTC.

## 7. PEXPIREAT: Expiring at a Unix Timestamp in Milliseconds

### 7.1. Syntax

```redis
PEXPIREAT key unix-time-milliseconds [NX | XX | GT | LT]
```

`unix-time-milliseconds` is the number of milliseconds since the Unix epoch. For example:

```text
2030-01-01T00:00:00Z
EXPIREAT:   1893456000
PEXPIREAT:  1893456000000
```

If the deadline is 00:00:00.250 UTC on the same day, it can be represented as `1893456000250` with `PEXPIREAT`, whereas `EXPIREAT` only accepts second resolution.

```redis
SET demo:window:2030 "value"
PEXPIREAT demo:window:2030 1893456000250
PTTL demo:window:2030
```

`PEXPIREAT` fits well when deadlines are already computed as an `Instant`, timestamps come from external systems with millisecond precision, or an application needs to store an absolute point with fractional seconds.

### 7.2. Avoiding Unit Mix-Ups

A common mistake is taking Java's `System.currentTimeMillis()` and passing it to `EXPIREAT`. Redis interprets those milliseconds as **seconds**, pushing the expiration absurdly far into the future. The reverse mistake is passing Unix seconds to `PEXPIREAT`; that value corresponds to early 1970 and the key may be deleted immediately.

Variable names should encode the unit, such as `expiresAtEpochSeconds` and `expiresAtEpochMillis`, rather than a generic `expiration`.

## 8. The NX, XX, GT, and LT Options

Starting in **Redis 7.0**, all four expiration commands above support conditional options:

| Option | Applies only when | Typical effect |
| --- | --- | --- |
| `NX` | The key **has no expiration yet** | Only sets expiration the first time; does not overwrite an existing TTL |
| `XX` | The key **already has an expiration** | Only updates expiration on keys that already have a TTL |
| `GT` | The new expiration time is **later than** the currently stored one | Only allows extending the expiration |
| `LT` | The new expiration time is **earlier than** the currently stored one | Only allows shortening the expiration |

`GT` and `LT` compare the **new expiration timestamp** against the old timestamp, not simply the number of seconds passed into two commands separated in time. For a key without an expiration, Redis treats the old TTL as **infinite** when evaluating `GT`/`LT`. Consequently, `GT` cannot set a TTL for the first time on a persistent key; `LT` can.

### 8.1. NX Example: Setting Expiration Once Only

```redis
SET demo:counter:login:u42 1
EXPIRE demo:counter:login:u42 60 NX
EXPIRE demo:counter:login:u42 60 NX
TTL demo:counter:login:u42
```

The first `EXPIRE ... NX` may return `1`; the second usually returns `0` because the key already has an expiration. This is useful when you do not want each counter update to restart the 60-second window from scratch.

### 8.2. XX Example: Updating Only Keys That Already Have a TTL

```redis
SET demo:session:u42 "active"
EXPIRE demo:session:u42 900
EXPIRE demo:session:u42 1800 XX
```

`XX` rejects the operation if the key has no TTL. This helps prevent accidentally turning a long-lived key into an expiring key, though it is not a complete safeguard if the session design itself is flawed.

### 8.3. GT and LT Example: Changing Expiration in One Direction Only

```redis
SET demo:lease:item "owner"
EXPIRE demo:lease:item 60
EXPIRE demo:lease:item 120 GT
EXPIRE demo:lease:item 30 GT
EXPIRE demo:lease:item 30 LT
```

The `GT` command with 120 seconds can extend the expiration; the `GT` command with 30 seconds does not shorten the key; the final `LT` command can shorten it. Exact outcomes also depend on elapsed time and the key's actual state.

**Note on combining options:** `NX`, `GT`, and `LT` cannot be combined arbitrarily; conditional options have compatibility rules depending on the Redis version. When writing code, consult the documentation for the Redis version and client in use. If the system runs Redis prior to 7.0, syntax with these options is unavailable and an alternative handling approach must be designed.

One advantage of evaluating conditions directly inside the expiration command is that Redis checks the condition and updates the expiration as a **single command operation**. A "read `TTL` then decide whether to call `EXPIRE`" pattern across two separate requests risks races when another client alters the TTL in between.

## 9. Checking Remaining Time with TTL and PTTL

```redis
SET demo:cache:a "v"
EXPIRE demo:cache:a 120
TTL demo:cache:a
PTTL demo:cache:a
PERSIST demo:cache:a
TTL demo:cache:a
DEL demo:cache:a
TTL demo:cache:a
```

Expected interpretation:

1. After `EXPIRE`, `TTL` is the remaining seconds (approx. 120) and `PTTL` is the remaining milliseconds (approx. 120,000).
2. `PERSIST` removes **only the expiration**, keeping the key and its value intact. If removal succeeds, it returns `1`.
3. After `PERSIST`, `TTL` returns `-1` if the key still exists.
4. After `DEL`, `TTL` returns `-2` because the key no longer exists.

`TTL` and `PTTL` return `-2` when the key does not exist and `-1` when the key exists without an expiration. These are two distinct states; applications should not treat both as "key lives forever".

**Example check before access:**

```text
PTTL == -2  -> key is gone; handle cache miss or expired state
PTTL == -1  -> key is still present but lacks an expiration; verify whether that matches design
PTTL >= 0   -> key has an expiration; returned value continues decreasing over time
```

In concurrent code, the `PTTL` result is only a snapshot at the time the command executed. The key can still expire or be deleted before the next read/write command runs. Do not use `PTTL` as a synchronization lock or as a substitute for existence/authorization checks.

## 10. Impact of Data Update Commands on TTL

A major source of bugs is assuming every write operation preserves TTL.

| Operation | Existing TTL |
| --- | --- |
| `HSET` add/modify Hash field | Keeps key's TTL |
| `INCR` increment numeric String | Keeps key's TTL |
| `LPUSH` push List element | Keeps key's TTL |
| `EXPIRE` / `PEXPIRE` / `EXPIREAT` / `PEXPIREAT` | Reassigns expiration timestamp if conditions are met |
| Plain `SET key value` | Replaces value and **clears old TTL** unless an option keeps/sets expiration |
| `SET key value KEEPTTL` | Keeps current TTL (if supported by Redis version) |
| `PERSIST key` | Removes TTL, keeps data |
| `DEL key` | Deletes both key and expiration |

Easy-to-make mistake:

```redis
SET demo:otp:u42 "code-1" EX 60
SET demo:otp:u42 "code-2"
TTL demo:otp:u42
```

The second plain `SET` clears the expiration; `TTL` may return `-1`. If business rules require OTP codes to expire after 60 seconds, the second write needs a clear rule: set a new expiration, preserve the old deadline, or disallow overwriting.

```redis
SET demo:otp:u42 "code-3" KEEPTTL
```

A command with `KEEPTTL` only makes sense if the key already had a TTL; if the TTL was cleared in an earlier step, it does not recreate one.

## 11. Applying to Cache, Sessions, and Rate Limiting

### 11.1. Product Cache: Sliding or Fixed Expiration?

If a product cache should live for 5 minutes **from the latest write**:

```redis
SET shop:cache:product:p104 '{"id":"p104"}' EX 300
```

If you only want to extend the TTL of a cache key **that still exists**, you can use:

```redis
EXPIRE shop:cache:product:p104 300 XX
```

However, extending on every read creates a *sliding expiration* cache, which can keep stale values around for a very long time if accessed continuously. When you need to cap maximum data age, use an absolute deadline or control when the source data is refreshed; do not extend on every read by default.

### 11.2. Sessions: Inactivity Expiration

A session can use TTL for idle timeout:

```redis
SET shop:session:s_8fa "authenticated" EX 1800
EXPIRE shop:session:s_8fa 1800 XX
```

On each valid activity, the application can extend the TTL. Still, authentication and permission revocation must be enforced: a key's mere existence does not prove the current request is authorized. When an absolute lifetime is required (e.g., max session duration of eight hours), store and check that timestamp separately in policy, preventing extensions past the cutoff time.

### 11.3. Rate Limiting: Avoiding Window Resets on Every Request

Suppose a failed-login counter must end 60 seconds after the **first attempt**:

```redis
INCR shop:rate-limit:login:actor:a91c
EXPIRE shop:rate-limit:login:actor:a91c 60 NX
```

With Redis 7.0+, `NX` prevents subsequent attempts from resetting the expiration when the key already has a TTL. However, **these two commands are not atomic together** if sent separately: if the application crashes after `INCR` and before `EXPIRE`, the counter can be left behind with no expiration.

When you need to guarantee counter increment and TTL assignment together, you can use a Lua script executed atomically on Redis versions supporting `EXPIRE ... NX`:

```lua
-- KEYS[1]: counter key name
-- ARGV[1]: window duration (seconds), e.g., 60
local count = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), 'NX')
return count
```

The application passes `KEYS[1]` and `ARGV[1]` when running the script. This only illustrates atomic TTL attachment for **a single key**; accurate rate limiting also requires windowing policy, request limits, failover handling, and anti-abuse design. On Redis older than 7.0, adjust how the TTL is initialized inside the script.

### 11.4. Shared Deadline: Promotional Campaign

If multiple keys must all expire at a single predetermined time:

```redis
EXPIREAT shop:promo:campaign:c21:detail 1893456000
EXPIREAT shop:promo:campaign:c21:stock 1893456000
```

Both keys receive the same deadline even if the commands are sent slightly apart. If a key does not exist yet, `EXPIREAT` does not create it; the application must create the key first or write the value with an appropriate expiration.

## 12. Using Accurate Time in Java

In the Redis module, Java applications typically derive expirations from `Duration` or `Instant`. Unit conversions should be explicit:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class RedisExpirationTimes {
    public static void main(String[] args) {
        // Relative TTL
        Duration cacheTtl = Duration.ofMinutes(5);
        long ttlSeconds = cacheTtl.getSeconds(); // EXPIRE: 300
        long ttlMillis = cacheTtl.toMillis();    // PEXPIRE: 300_000

        // Absolute deadline
        Instant deadline = Instant.parse("2030-01-01T00:00:00Z");
        long epochSeconds = deadline.getEpochSecond(); // EXPIREAT
        long epochMillis = deadline.toEpochMilli();     // PEXPIREAT

        // Business rule in Vietnam local time
        ZonedDateTime localDeadline =
            ZonedDateTime.of(2029, 12, 31, 23, 59, 0, 0,
                             ZoneId.of("Asia/Ho_Chi_Minh"));
        long localToUnixSeconds = localDeadline.toEpochSecond();

        System.out.println(ttlSeconds);
        System.out.println(ttlMillis);
        System.out.println(epochSeconds);
        System.out.println(epochMillis);
        System.out.println(localToUnixSeconds);
    }
}
```

In Redis clients (Lettuce, Jedis, or Spring Data Redis), call the method corresponding to `expire`, `pexpire`, `expireAt`, or `pexpireAt` depending on the API. **Do not coerce milliseconds into seconds** by passing an integer to the wrong-unit method; verify the library's method names and parameter types for the version in use.

If the program needs to compute "remaining TTL until end of day", it can use `Duration.between(Instant.now(), deadline)` and check that the result is positive before setting the TTL. When multiple keys share one deadline, passing the epoch timestamp directly via `EXPIREAT`/`PEXPIREAT` usually makes consistency easier to maintain.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Passing milliseconds to `EXPIREAT` | Key gets an unusually distant deadline | Use `getEpochSecond()` for `EXPIREAT`, `toEpochMilli()` for `PEXPIREAT` |
| Passing Unix seconds to `PEXPIREAT` | Key may be deleted immediately because the timestamp is in the past | Name variables clearly and check the ISO 8601 instant |
| Calling `EXPIRE` after `SET` in two independent requests | If the client fails between commands, the key may persist without a TTL | When creating keys, prefer `SET ... EX` or `SET ... PX` |
| Calling `EXPIRE` on every cache read | Cache can be extended forever, keeping stale data | Choose a fixed TTL or hard business deadline |
| Using `EXPIRE ... GT` on a key with no TTL | Not applied because the old TTL is treated as infinite | Initialize TTL first; pick the right condition |
| Using `EXPIRE ... XX` on a key without TTL | Command returns `0`; data stays persistent forever | Verify key state and initialization path |
| Calling `SET` without minding TTL | Old TTL is erased | `SET ... KEEPTTL` or re-apply expiration |
| Treating `-1` and `-2` as the same state | Masks missing-TTL bugs or cache misses | Clearly distinguish "no TTL" from "does not exist" |
| Assuming TTL removes keys at an exact millisecond | Business logic depends on memory cleanup timing | Check deadlines wherever correctness matters |
| Using TTL as the sole access-control/security mechanism | Race conditions or missing logic checks may exist | Combine authentication, authorization checks, and atomic operations |

**Operational note:** the number of keys **expired** by TTL differs from the number of keys **evicted** when Redis needs to free memory under `maxmemory`. When diagnosing premature data loss or keys surviving too long, inspect TTL, overwrite paths, and the corresponding statistics; do not attribute every key disappearance to `EXPIRE`.

## 14. Lab Exercise Verifying the Four Commands

Use a learning-environment Redis instance. Operate only on keys prefixed with `demo:expiry:` to avoid affecting other data.

### Step 1: Verify EXPIRE and TTL

```redis
SET demo:expiry:seconds "A"
EXPIRE demo:expiry:seconds 120
TTL demo:expiry:seconds
```

Expected: `EXPIRE` returns `1`; `TTL` shows a positive number of remaining seconds, around 120.

### Step 2: Verify PEXPIRE and PTTL

```redis
SET demo:expiry:millis "B"
PEXPIRE demo:expiry:millis 45000
PTTL demo:expiry:millis
```

Expected: remaining TTL is roughly 45,000 milliseconds. Explain why `TTL` for the same key does not provide fractional milliseconds.

### Step 3: Verify EXPIREAT and PEXPIREAT

Because fixed sample timestamps may already be in the past in the future, **compute two future timestamps** from today's date: one in seconds and one in milliseconds. Replace the placeholders with your integers:

```redis
SET demo:expiry:absolute-sec "C"
EXPIREAT demo:expiry:absolute-sec <future_epoch_seconds>
SET demo:expiry:absolute-ms "D"
PEXPIREAT demo:expiry:absolute-ms <future_epoch_millis>
TTL demo:expiry:absolute-sec
PTTL demo:expiry:absolute-ms
```

Placeholders are illustrative only; do not pass literal `<`, `>` characters to Redis CLI. Compare the two results and explain why two keys assigned the same deadline can still display slightly different observed TTLs due to command execution timing.

### Step 4: Verify Conditional Options (Redis 7.0+)

```redis
SET demo:expiry:conditional "E"
EXPIRE demo:expiry:conditional 60 NX
EXPIRE demo:expiry:conditional 120 NX
EXPIRE demo:expiry:conditional 120 GT
EXPIRE demo:expiry:conditional 30 LT
PTTL demo:expiry:conditional
```

Expected: the second `NX` is not applied; `GT` can extend; `LT` can shorten. Observe the `1`/`0` return codes and `PTTL` changes rather than relying solely on inference from the commands.

### Step 5: Verify Non-Existent Key Expiration and Immediate Deletion

```redis
EXPIRE demo:expiry:missing 10
SET demo:expiry:delete-now "F"
PEXPIRE demo:expiry:delete-now 0
EXISTS demo:expiry:delete-now
```

Expected: `EXPIRE` on a non-existent key returns `0`; `PEXPIRE` with duration 0 deletes the key; `EXISTS` afterward returns `0`.

## 15. Self-Assessment Questions and Takeaways

1. If a session needs to stay alive for 30 more minutes from each **valid activity**, which command should be used and what condition prevents accidentally affecting keys without a TTL?
2. If all keys of a promotional campaign must expire at an exact deadline in Vietnam time, how do you convert that time into an argument for `EXPIREAT`?
3. Why is `EXPIRE key 60 NX` not equivalent to calling `EXPIRE key 60` on every request?
4. When `PTTL` returns `-1`, is it certain that the key has disappeared?
5. Why is calling `PEXPIRE` alone on a lock insufficient to guarantee safety for shared data updates?
6. When `SET` updates a key that already has a TTL, what must be done to keep the old deadline?

**Practical conclusion:** Clearly distinguish **duration** from **point in time** and **seconds** from **milliseconds** before picking one of the four commands. Always determine whether a key truly needs a TTL, whether the expiration may be extended, whether update operations strip the TTL, and whether atomic conditions are needed to prevent races. Proper expiration design enables Redis to run caches, sessions, counters, and temporary data according to their intended lifecycle.
