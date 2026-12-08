# TTL, PTTL, and the Meaning of Return Values

Redis is a key–value data store supporting String, Hash, Set, Sorted Set, Streams, and many other data structures. In caching, login sessions, temporary data, counters, or processing state problems, a key often only needs to exist for a certain period of time. Redis supports a **key's time to live** (*TTL*) and can automatically invalidate the key after that duration.

The two commands `TTL` and `PTTL` help observe the **remaining time** of a key. To use them properly, you need to understand the difference in units, the exact meaning of `-2`, `-1`, and non-negative values, as well as how expiration changes when the application writes data. This lesson belongs to the *Data Expiration* chapter of the Redis module, aimed at designing and testing expiring data in real-world applications, including Java applications.

## 1. Learning Objectives

After this lesson, learners can:

- Use `TTL key` and `PTTL key` to inspect the remaining lifetime of a key.
- Distinguish between a non-existent key, an existing key without an expiration, and an existing key with a counting-down expiration.
- Understand why `TTL` can return `0` while `PTTL` is still positive, and why the result changes between two calls.
- Apply `EXPIRE`, `PEXPIRE`, `SET ... EX/PX`, and `PERSIST` to set, modify, or remove an expiration.
- Avoid common mistakes when using TTL values in business logic, monitoring, and testing.

## 2. What Is TTL?

Every Redis key can be in one of three important states:

1. **Non-existent:** the key has not been created, has been deleted, has expired, or has been removed by the memory management mechanism.
2. **Existing indefinitely under the current configuration:** the key holds a value, but no expiration timestamp is attached to it.
3. **Existing with an expiration:** Redis stores an expiration timestamp for the key; the remaining time decreases as real time passes.

TTL in this context is the **remaining time until the key expires**, not the age of the key and not the initially configured duration. For example, if a key was created with a 60-second expiration and about 18 seconds have elapsed, the remaining time is approximately 42 seconds.

Redis expiration applies at the **key level**. A Hash with multiple fields still has a single shared key-level TTL when checked with `TTL hash:key`; a Stream or Sorted Set behaves similarly. Some newer Redis versions provide commands to manage expiration per Hash field, but `TTL` and `PTTL` are not used to query the expiration of individual fields.

## 3. Syntax and Differences Between TTL and PTTL

```redis
TTL key
PTTL key
```

Neither command requires knowing the key's data type. They return a **signed integer**, in their respective units:

| Command | Unit when remaining time is non-negative | Example |
| --- | --- | --- |
| `TTL user:session:123` | Seconds | `42` means about 42 seconds remaining |
| `PTTL user:session:123` | Milliseconds (ms) | `42135` means about 42.135 seconds remaining |

One second equals 1,000 milliseconds. `PTTL` is suitable when you need to distinguish short intervals under one second, check timeouts at millisecond resolution, or observe the remaining time of keys with short TTLs. `TTL` is usually sufficient for caches and sessions with lifetimes of tens of seconds, minutes, or hours.

Both commands have `O(1)` time complexity for querying a single key. **They only read the expiration; they do not automatically extend or refresh the TTL.**

### 3.1. Return Value Meaning Table

| Return value | `TTL` | `PTTL` | Meaning to understand |
| --- | --- | --- | --- |
| `-2` | Key does not exist | Key does not exist | May never have been created, was deleted, expired, or was evicted |
| `-1` | Key exists but has no expiration | Same | Key is retained until deleted, modified, or affected by another mechanism |
| `0` | **Less than one second** remaining when rounded down | **Less than one millisecond** remaining when rounded down | Key may still exist at the moment the command returns |
| Positive integer | Remaining seconds | Remaining milliseconds | Key has an expiration and has not expired at the time of measurement |

The two negative values `-2` and `-1` are **status codes**, not negative durations. You should not use them as a number of seconds to calculate an expiration timestamp.

Note: the table above describes modern Redis semantics (since Redis 2.8). Very old versions returned a different value for non-existent keys; when building new systems, verify the actual Redis version instead of relying on assumptions from outdated documentation.

### 3.2. Does `TTL = 0` Mean the Key Has Expired?

**Not necessarily.** For example, a key with 850 ms remaining:

- `PTTL key` may return around `850`.
- `TTL key` returns `0`, because the remaining time in seconds is less than one full second.
- If the key expires before the next query, both `TTL` and `PTTL` may return `-2`.

Therefore, checking `TTL > 0` is **not equivalent** to checking whether the key still exists. A key close to expiration can still yield `TTL = 0`. If you need to distinguish states accurately at millisecond granularity, use `PTTL`; if you need to check existence, use an appropriate operation such as `EXISTS` or read the value and handle the result.

## 4. Practice in redis-cli: From Non-Existent to Expired

The commands below illustrate the lifecycle of a dedicated learning key. Assume no important data exists under `demo:ttl:session`; the countdown numbers shown are **examples**, not fixed outputs.

### 4.1. Key Does Not Exist Yet

```redis
DEL demo:ttl:session
TTL demo:ttl:session
PTTL demo:ttl:session
```

The result of both `TTL` and `PTTL` is `-2`. The `DEL` command may return `0` if the key did not exist beforehand; that is the **result of DEL**, not a TTL code.

### 4.2. Key Exists Without an Expiration

```redis
SET demo:ttl:session "user-42"
TTL demo:ttl:session
PTTL demo:ttl:session
```

Here `SET` does not declare an expiration, so both query commands return `-1`. A key does not expire automatically just because the application treats it as a session; you must attach an expiration with an appropriate command.

### 4.3. Attaching a 60-Second Expiration

```redis
EXPIRE demo:ttl:session 60
TTL demo:ttl:session
PTTL demo:ttl:session
```

`EXPIRE` returns `1` when it successfully attaches an expiration to an existing key. Immediately afterward, `TTL` may return `60` or `59` depending on elapsed time; `PTTL` may return a positive number not exceeding roughly `60000`. Subsequent calls continue counting down.

Example output at a given moment:

```text
TTL demo:ttl:session
(integer) 42

PTTL demo:ttl:session
(integer) 41820
```

The difference is normal: the two commands run at **two different points in time**, and `TTL` returns seconds while `PTTL` returns milliseconds.

### 4.4. Removing Expiration While Keeping the Value

```redis
PERSIST demo:ttl:session
TTL demo:ttl:session
GET demo:ttl:session
```

If the key still exists and has an expiration, `PERSIST` returns `1`, `TTL` afterward returns `-1`, and `GET` can still read `"user-42"`. `PERSIST` returns `0` when the key does not exist or has no expiration to remove.

### 4.5. Creating a Key with TTL from the Start

```redis
SET demo:ttl:session "user-42" EX 10
PTTL demo:ttl:session
```

The key is written and assigned a 10-second expiration in the same command. After 10 seconds have passed, reads such as `GET` will no longer retrieve the value and `TTL` / `PTTL` will return `-2` (assuming the key was not rewritten in the meantime).

There is no need to call `SET` first and `EXPIRE` afterward if you can use `SET ... EX` or `SET ... PX`: the single-command form avoids the window where a key has been created without a TTL attached yet.

## 5. Commands to Set, Modify, and Remove TTL

| Command | Effect | Unit / notes |
| --- | --- | --- |
| `EXPIRE key seconds` | Attach a relative expiration to an existing key | Seconds |
| `PEXPIRE key milliseconds` | Attach a relative expiration | Milliseconds |
| `EXPIREAT key unix_seconds` | Attach an absolute expiration timestamp | Unix timestamp, seconds |
| `PEXPIREAT key unix_milliseconds` | Attach an absolute expiration timestamp | Unix timestamp, milliseconds |
| `SET key value EX seconds` | Write a String and attach an expiration in the same command | Seconds |
| `SET key value PX milliseconds` | Write a String and attach an expiration in the same command | Milliseconds |
| `SET key value KEEPTTL` | Overwrite a String while keeping the current expiration if any | Does not reset the countdown clock |
| `PERSIST key` | Remove the expiration while keeping the key's value | `TTL` afterward is usually `-1` |
| `TTL key` / `PTTL key` | Only query remaining time | Does not extend the expiration |

Redis also supports options for setting absolute timestamps and conditional expiration on certain commands in appropriate versions; when implementing, check the syntax and server version.

### 5.1. Distinguishing Return Values of Set Commands vs. Query Commands

Do not confuse `EXPIRE` with `TTL`:

```redis
SET demo:counter 7
EXPIRE demo:counter 30
TTL demo:counter
PERSIST demo:counter
TTL demo:counter
```

- `EXPIRE` usually returns `1` when the expiration was set, and `0` if the key does not exist or the expiration condition is not satisfied.
- `TTL` after `EXPIRE` returns the **remaining time**, for example `29`, not the success code `1`.
- `PERSIST` returns `1` if it actually removed an expiration; `TTL` afterward returns `-1`.

An `EXPIRE key 0` command or a negative relative duration effectively expires (deletes) the key immediately if that key exists. At that point `TTL key` becomes `-2`, **not `0`**. This differs from the case where `TTL` naturally returns `0` because the key has less than one second left.

### 5.2. Overwriting a Value Can Lose the TTL

This is a very common bug in cache or session systems:

```redis
SET demo:token abc EX 300
TTL demo:token
SET demo:token xyz
TTL demo:token
```

A plain `SET demo:token xyz` command **clears the expiration currently attached to the key**; therefore, the final `TTL` returns `-1`. The token previously expected to expire after 5 minutes has now become a key without a TTL.

If the intent is to **keep the previous expiration timestamp**, use:

```redis
SET demo:token abc EX 300
SET demo:token xyz KEEPTTL
PTTL demo:token
```

In this case, the value changes to `xyz` while the expiration clock keeps running. Conversely, if you want to **extend** the lifetime by 300 seconds from the update, use `SET demo:token xyz EX 300`.

*In-place* value modification operations such as `INCR` or `HSET` generally preserve the existing TTL of a key. Operations that replace the entire value with a plain `SET` remove the TTL unless an appropriate option is provided. You should not infer TTL behavior solely from whether a command is considered a "write".

## 6. Interpreting Results in Application Code

In code, you should handle each state with explicit conditions instead of treating every value `<= 0` as "key is dead".

### 6.1. Decision Table

| `PTTL key` | Application classification | Common handling |
| --- | --- | --- |
| `-2` | `MISSING` | Cache miss, data has expired or was never stored |
| `-1` | `NO_EXPIRATION` | Retain, alert, or attach a TTL depending on business policy |
| `0` | `EXPIRING_IMMINENTLY` | Key is at an ultra-short threshold; do not conflate with missing |
| `> 0` | `EXPIRING` | Has an expiration; remaining time can be computed in ms |

With `TTL`, the classification logic is similar, except `0` can represent anything from 1 to 999 ms remaining; `PTTL` is preferable if the program makes decisions on sub-second intervals.

### 6.2. Java Example with a Redis Client

Suppose the application already has a Lettuce connection and uses the synchronous API:

```java
import io.lettuce.core.api.sync.RedisCommands;

public final class TtlInspector {
    public static String describe(
            RedisCommands<String, String> redis,
            String key) {
        Long remainingMs = redis.pttl(key);

        if (remainingMs == -2L) {
            return "MISSING";
        }
        if (remainingMs == -1L) {
            return "NO_EXPIRATION";
        }
        if (remainingMs == 0L) {
            return "EXPIRING_IMMINENTLY";
        }
        if (remainingMs > 0L) {
            return "EXPIRING: " + remainingMs + " ms";
        }
        throw new IllegalStateException("Unexpected PTTL: " + remainingMs);
    }
}
```

Here `pttl` returns `Long`; connection and client configuration are created elsewhere in the application. This snippet illustrates **branching on the result**, not a complete session lifecycle management solution. When switching between clients or frameworks, check how the API represents special values: some libraries wrap TTL into a `Duration` or another result type.

In particular, do not use:

```java
// Wrong: -1 (no TTL) and 0 (under 1 second left) are treated as a missing key.
boolean missing = redis.ttl(key) <= 0;
```

If the true goal is to check whether a key exists, do not use the condition above. And if the logic needs to **read and then modify** data based on TTL, two separate calls can suffer from race conditions.

## 7. TTL Changes Over Time: Accuracy and Race Conditions

### 7.1. TTL Is a Snapshot at Command Execution Time

Example:

```text
t = 0 ms:    SET k v PX 1500
t = 100 ms:  PTTL k  -> around 1400
t = 100 ms:  TTL  k  -> 1
t = 700 ms:  TTL  k  -> 0
t = 1500 ms: GET  k  -> nil (if not extended/rewritten)
              PTTL k  -> -2
```

The values above are illustrative. Network latency, scheduling, and actual command ordering make exact millisecond-level results non-deterministic. Even two back-to-back `TTL` and `PTTL` commands can observe different states if the key expires between the two calls.

Therefore, when writing tests:

- Avoid asserting `TTL key == 60` right after `EXPIRE key 60`; a fraction of a second may have elapsed.
- If you need a range check, assert `0 <= PTTL key <= 60000` when you are certain the expiration has not ended yet.
- In tests that actually wait, allow an appropriate margin of error and verify at the end that the data has expired using `PTTL == -2` or `GET == nil`.
- If the system undergoes clock changes, failover, or runs across different machines, avoid drawing wrong conclusions from a single TTL measurement.

### 7.2. Reading TTL and Acting Afterward Is Not Atomic

Suppose a program executes:

```text
1. PTTL session:42  -> 200
2. Business processing for 500 ms
3. GET session:42   -> nil
```

This is normal behavior: at step 1 the key had 200 ms left, but before step 3 it expired. `PTTL > 0` does not "reserve" the key for subsequent commands.

If you need to read a value and adjust its expiration in the **same operation**, Redis provides `GETEX` for Strings:

```redis
GETEX session:42 EX 1800
```

This command returns the current String value and resets the expiration to 1,800 seconds if the key exists. This is the **sliding expiration** pattern: selected accesses can refresh the expiration. Use it only when business logic genuinely requires extending lifetime on access; plain `GET` and `TTL` / `PTTL` do not have this effect.

If you need to inspect values, expirations, and modify multiple keys under a business condition, you can use a Redis Lua script or an appropriate transaction to bundle operations, subject to atomicity limits and same-hash-slot requirements in Redis Cluster. Simply calling `PTTL` before writing does not eliminate race conditions.

## 8. How Does Expiration Happen in Redis?

Redis uses two main approaches to handle expired keys:

- **Passive / lazy expiration:** when a command accesses a key that has passed its expiration, Redis detects it and treats the key as no longer existing.
- **Active expiration:** Redis periodically samples a subset of keys with expirations to clean up expired keys without waiting for direct access.

For application logic, once the expiration has passed and the key has not been rewritten, normal read operations will not treat the stale data as valid. However, Redis does not guarantee that every byte of memory for every newly expired key is freed **instantaneously** at that exact moment. Therefore, distinguish between:

1. **Validity on access:** an expired key is no longer considered valid data.
2. **Timing of memory reclamation:** may depend on the cleanup cycle and server load.
3. **Expiration event notifications:** keyspace notifications, if enabled, are neither an exact timer nor a guaranteed delivery queue at the exact expiration instant.

TTL also does not mean "the key is guaranteed to survive until the end of the expiration": the application can delete the key with `DEL`, overwrite it, or Redis can evict the key early depending on memory policy. Data persistence, replication, and failover are separate concerns; do not use TTL as a minimum retention guarantee.

## 9. Practical Scenarios to Watch Out For

### 9.1. Query Result Cache

```redis
SET cache:product:42 "{\"name\":\"Keyboard\",\"stock\":7}" EX 120
TTL cache:product:42
```

A result of `-2` means a cache miss; the application can fetch from the source of truth and rewrite it. A result of `-1` indicates the cache key has no expiration and may be a configuration bug if all cache entries are supposed to expire. A `0` or positive value means the cache was valid at measurement time; do not use `TTL` as a substitute for reading the actual data.

### 9.2. Login Sessions

If a session must expire after 30 minutes of **inactivity**, the policy can extend it upon valid activity. However, `TTL session:key` only observes the expiration, whereas `GETEX`, `EXPIRE`, or a corresponding business operation updates it. If a session must expire absolutely 12 hours after login, extending it indefinitely on every request can violate policy; store and check an absolute expiration timestamp as well.

### 9.3. Request Deduplication Keys

```redis
SET dedupe:payment:order-123 processed NX EX 86400
PTTL dedupe:payment:order-123
```

`SET ... NX EX` is commonly used to place a finite-lived marker in a single operation. `PTTL` tells you how long the marker remains, but it **does not prove** that the payment workflow outside Redis has completed. Once the key expires or is deleted, the same request could reappear and be processed as new; workloads requiring long-term correctness must have an appropriate durable idempotency mechanism.

### 9.4. Mistakes from Improper TTL Monitoring

A dashboard that counts every key with `TTL <= 0` as "expired" will erroneously lump together:

- `-2`: key does not exist.
- `-1`: key exists but has no TTL.
- `0`: key has a TTL with less than one second remaining.

The right approach is to categorize each value separately. Only aggregate non-negative values when computing remaining time; negative codes must be counted by status group.

## 10. Self-Check Exercises

**Exercise 1.** Calling `TTL order:1` returns `-1`. Can you conclude the key does not exist?  
**Answer:** No. The key exists but has no expiration timestamp attached. `-2` is the code for "key does not exist".

**Exercise 2.** `TTL cache:k` returns `0` and immediately afterward `PTTL cache:k` returns `275`. Do these two results contradict each other?  
**Answer:** No. The key has 275 ms left; in whole seconds that is under 1 second, so `TTL` can return `0`.

**Exercise 3.** You run `SET t x EX 30`, followed by `SET t y`. What is `TTL t` if no other commands run?  
**Answer:** `-1`, because a plain second `SET` clears the TTL. To keep the previous expiration, use `SET t y KEEPTTL`.

**Exercise 4.** `EXPIRE nonexistent 20` returns `0`. If you immediately call `PTTL nonexistent`, what is the expected value?  
**Answer:** `-2` because the key still does not exist; `EXPIRE` returning `0` only means the expiration was not set.

**Exercise 5.** An application wants every session read to extend the session by 15 minutes. Is calling `GET` followed by `TTL` enough?  
**Answer:** No. Neither command extends the expiration. You need a command that updates expiration such as `GETEX ... EX 900` for Strings, or an appropriate workflow for the data type and business requirements.

**Exercise 6.** After `EXPIRE token 0`, does `TTL token` return `0` or `-2`?  
**Answer:** `-2` if the token was deleted by immediate expiration. Distinguish **setting an expiration of 0** from **TTL returning 0 because less than one second remains**.

## 11. Checklist for Using TTL and PTTL

- [ ] Chose the right unit: `TTL` in seconds, `PTTL` in milliseconds.
- [ ] Handled `-2` (non-existent), `-1` (no expiration), and `0` (expiring imminently) separately.
- [ ] Avoided using `TTL <= 0` in place of a key existence check.
- [ ] Avoided expecting exact second/millisecond outputs across a sequence of networked commands.
- [ ] When creating caches or sessions, attached the expiration right in the write command when needed; avoided a gap between `SET` and `EXPIRE`.
- [ ] When updating a key, explicitly decided whether to keep the old TTL (`KEEPTTL`), reset the TTL, or remove it.
- [ ] Avoided relying on a prior TTL read to guarantee the key still exists for a later operation.
- [ ] Treated TTL as a data validity period; did not use it as a replacement for persistence requirements or business idempotency mechanisms.

Core takeaway: **`TTL` and `PTTL` both measure the remaining lifetime of a Redis key, differing only in unit**. `-2` indicates the key does not exist, `-1` indicates the key is present without an expiration, and `0` or a positive number indicates the key has an expiration at the time of measurement. Understanding these values helps prevent caching, session, and expiration-check bugs in Redis applications.
