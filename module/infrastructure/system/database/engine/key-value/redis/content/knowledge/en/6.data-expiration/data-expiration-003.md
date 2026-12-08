# SET with EX, PX, EXAT, PXAT, and KEEPTTL in Redis

Redis stores key–value data in RAM and supports setting a **Time To Live (TTL)** on keys. Instead of running `SET` to write data and then executing `EXPIRE` in a separate step, Redis lets you declare the expiration right at write time using the **`EX`, `PX`, `EXAT`, `PXAT`** options. The **`KEEPTTL`** option solves a different need: updating the value while preserving the existing expiration timestamp.

In the **Data Expiration** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, understanding these options helps design caches, sessions, temporary tokens, rate limiting, and key-based structures consistently. TTL principles also affect memory, persistence, replication, and how Java applications interact with Redis.

After this lesson, you will be able to explain when to use **relative** versus **absolute** time, distinguish **seconds** from **milliseconds**, accurately predict TTL after each `SET` command, and verify results using `TTL`/`PTTL`.

## 1. What Is TTL in Redis?

A Redis key can be in one of three states:

1. **Does not exist**: the key was deleted, evicted, or has expired.
2. **Exists without an expiration**: the key remains until overwritten, deleted, evicted, or changed by another operation.
3. **Exists with an expiration**: Redis stores an expiration timestamp and considers the key invalid once that time arrives.

Example of a cache entry:

```redis
SET cache:product:42 '{"name":"Work Desk"}' EX 60
GET cache:product:42
TTL cache:product:42
```

The `SET` command above writes the value with a 60-second TTL. Reading immediately afterward typically returns a `TTL` around 60 seconds, counting down. Once expired, `GET` returns null unless another operation has recreated the key.

**TTL applies to the entire key, not to individual Hash fields or Set members under `SET` syntax.** Redis has other commands/features related to field-level expiration in newer versions; this lesson covers only **key** TTL configured via `SET` options.

## 2. General Syntax of SET

Syntax of the relevant options:

```text
SET key value [NX | XX] [GET] [EX seconds | PX milliseconds |
                         EXAT unix-time-seconds | PXAT unix-time-milliseconds | KEEPTTL]
```

Where:

| Option | Input value | Meaning | Quick intuition |
| --- | --- | --- | --- |
| `EX seconds` | Positive integer seconds | Expires **after** the specified seconds | Relative expiration, seconds |
| `PX milliseconds` | Positive integer milliseconds | Expires **after** the specified milliseconds | Relative expiration, ms |
| `EXAT unix-time-seconds` | Unix timestamp, seconds | Expires **at** an absolute timestamp | Absolute expiration, seconds |
| `PXAT unix-time-milliseconds` | Unix timestamp, milliseconds | Expires **at** an absolute timestamp | Absolute expiration, ms |
| `KEEPTTL` | No argument | Preserves existing expiration when overwriting the key | Does not extend or reset TTL |

The options in the final group (**`EX`, `PX`, `EXAT`, `PXAT`, `KEEPTTL`**) are **mutually exclusive alternatives**: a single `SET` command selects at most one of them. `NX` and `XX` are also mutually exclusive conditions. `GET` requests returning the previous value of the key if the operation applies; it is not an expiration option.

**Common pitfall:** `EX 30` and `PX 30` are not the same. The former sets a 30-**second** lifetime; the latter sets only a 30-**millisecond** lifetime.

### Version Compatibility

Option support has evolved over time: `EX`/`PX` have been supported since older Redis versions; `KEEPTTL` arrived in Redis 6.0, while `EXAT`, `PXAT`, and the `GET` option on `SET` arrived in Redis 6.2. The deadline inspection commands `EXPIRETIME`/`PEXPIRETIME` appeared in Redis 7.0. When running multi-node setups or managed Redis with mixed versions, verify support before deploying commands into client code or automation; `TTL`/`PTTL` remain the standard way to inspect remaining time on older versions.

## 3. EX: Expire After a Number of Seconds

`EX` fits when expiration requirements are expressed in seconds or minutes, such as a 5-minute cache or a 30-minute temporary session.

```redis
SET cache:article:17 "article-data" EX 300
TTL cache:article:17
PTTL cache:article:17
```

Explanation:

- Redis creates/updates key `cache:article:17` and sets a relative expiration of **300 seconds** from when the server processes the command.
- `TTL` returns remaining time in seconds; `PTTL` returns milliseconds.
- Using one `SET ... EX 300` command makes writing data and setting TTL **atomic at the Redis command level**.

Example of separated operations:

```redis
SET cache:article:17 "article-data"
EXPIRE cache:article:17 300
```

Two separate commands leave a **window between commands**: if the client disconnects or crashes right after `SET`, the key can persist **with no TTL**. When the goal is "a new value always has an expiration", prefer:

```redis
SET cache:article:17 "article-data" EX 300
```

This is atomicity within a single Redis command; it is not a guarantee that data has been synced to disk before the server replies, because durability depends on RDB/AOF.

### When Is EX a Good Choice?

| Need | Example | Reason |
| --- | --- | --- |
| 10-minute product cache | `SET cache:product:42 data EX 600` | Simple relative duration |
| 2-minute verification code | `SET verify:token:abc value EX 120` | After a fixed duration, key becomes invalid |
| 30-minute temporary session | `SET session:42 payload EX 1800` | Easy to express in seconds |

Expiration time is computed against the **Redis server's** clock when processing the command, so it can differ from when the client prepared/sent the request due to networking, queuing, and clocks.

## 4. PX: Expire After a Number of Milliseconds

`PX` has the same semantics as `EX` but uses milliseconds. It is suitable for short lifetimes or sub-second tuning.

```redis
SET token:temporary:42 "abc" PX 1500
PTTL token:temporary:42
TTL token:temporary:42
```

This key has an initial lifetime of **1.5 seconds**. `PTTL` lets you observe sub-second remaining time more accurately than `TTL`.

Some conversion examples:

| Desired duration | Using EX | Using PX |
| --- | --- | --- |
| 5 seconds | `EX 5` | `PX 5000` |
| 90 seconds | `EX 90` | `PX 90000` |
| 250 milliseconds | Cannot be represented accurately with integer-second EX | `PX 250` |
| 1.5 seconds | Cannot be represented accurately with integer-second EX | `PX 1500` |

Note: setting `PX 250` does not mean Redis triggers a business callback at exactly 250 ms. It only sets the **timestamp after which the key is no longer considered valid**. Network timing, scheduling, and key cleanup mechanics can shift when results are observed.

### Example of a Contention-Control Lock

```redis
SET lock:daily-report "request-8f21" NX PX 30000
```

Meaning: write the key only if it **does not exist yet** (`NX`), while setting a maximum lifetime of **30 seconds**. This pattern is used for simple coordination locks, though it **does not by itself guarantee correct distributed locking across all failures/failovers**.

If used as a lock, the value should be a unique token and release must verify that the token still belongs to the caller rather than unconditionally `DEL`-eting a key that may have expired and been recreated by another process. For business operations requiring strong guarantees, fencing tokens, failover semantics, and idempotency must also be considered.

## 5. EXAT: Expire at a Unix Timestamp in Seconds

`EXAT` uses an **absolute timestamp**, measured in seconds since the Unix epoch (`1970-01-01T00:00:00Z`). Unlike `EX 600` ("10 minutes after write"), `EXAT 1893456000` means "expire at **00:00:00 UTC on 2030-01-01**" regardless of when before that timestamp the command is executed.

```redis
SET campaign:offer:2029 "active" EXAT 1893456000
TTL campaign:offer:2029
EXPIRETIME campaign:offer:2029
```

Meaning:

- `EXAT 1893456000` is a timestamp in **seconds**.
- `EXPIRETIME` (on supported versions) returns the expiration timestamp in Unix **seconds**.
- `TTL` reports the remaining time **from now**, not the fixed timestamp.

An application can use `EXAT` for events ending at a scheduled time (promo cutoff, ticket deadline, tokens invalidated at a timestamp recorded in the business system).

**Do not use `EXAT 600` when you want a 10-minute TTL.** The value 600 is a timestamp far in the past, so the key will expire immediately under absolute-timestamp semantics.

### Note on UTC and Time Zones

A Unix timestamp does not "contain Vietnam time zone". For example, a program receiving an expiration of `2030-01-01T07:00:00+07:00` converts it to `2030-01-01T00:00:00Z`, corresponding to timestamp `1893456000`.

Converting a local date/time to a Unix timestamp should use a time-zone-aware date/time library. Avoid manually adding or subtracting seven hours across code paths, especially when serving users across multiple time zones or regions with daylight saving time.

## 6. PXAT: Expire at a Unix Timestamp in Milliseconds

`PXAT` also sets an absolute timestamp, but in **milliseconds**. For the same instant 00:00:00 UTC on 2030-01-01:

```redis
SET campaign:offer:2029 "active" PXAT 1893456000000
PTTL campaign:offer:2029
PEXPIRETIME campaign:offer:2029
```

- `PXAT 1893456000000` has **13 digits** because the unit is milliseconds.
- `PEXPIRETIME` (on supported versions) returns the Unix timestamp in **milliseconds**.
- `EXAT 1893456000` and `PXAT 1893456000000` refer to the exact same instant; their representation precision differs.

When an expiration has sub-second millisecond precision, `PXAT` expresses it more accurately than `EXAT`. Still, physical memory cleanup may lag behind the expiration point; upon read, Redis must treat expired data as invalid.

**Common bug:** passing Unix seconds to `PXAT` or milliseconds to `EXAT`. Both errors can cause keys to expire immediately or live absurdly long. Do not rely on digit count as the only check; include the unit in variable names and types.

## 7. KEEPTTL: Replace Value While Preserving Existing Expiration

By default, **`SET key new-value` overwrites the value and deletes the key's previous TTL**, turning the key into one with no expiration. This is a common source of cache/session leaks when applications update keys frequently and forget to reapply TTL.

Example of default behavior:

```redis
SET session:42 "version-1" EX 120
TTL session:42
SET session:42 "version-2"
TTL session:42
```

After the second `SET`, `TTL session:42` typically returns **-1**, meaning the key **exists but no longer has an expiration**.

If you want to update the payload **without changing the expiration date/time**, use:

```redis
SET session:42 "version-1" EX 120
TTL session:42
SET session:42 "version-2" KEEPTTL
TTL session:42
```

Now the remaining lifetime keeps counting down. `KEEPTTL` **does not extend the TTL by another 120 seconds** and **does not restart the clock**. It preserves the deadline that existed at update time.

### Contrasting Scenarios

| State before SET | Command | State after successful SET |
| --- | --- | --- |
| Key has 120-second TTL | `SET k v2` | New value, **TTL lost** |
| Key has 120-second TTL | `SET k v2 EX 120` | New value, **TTL reset to 120 seconds** |
| Key has 120-second TTL | `SET k v2 KEEPTTL` | New value, **old deadline kept** |
| Key has no TTL | `SET k v2 KEEPTTL` | New value, **still has no TTL** |
| Key does not exist | `SET k v KEEPTTL` | Creates new key **with no TTL** |

**`KEEPTTL` does not mean "the key will always have a TTL".** If the key originally had no expiration or did not exist, there is no deadline to keep.

```mermaid
flowchart TD
    S["Key k currently has a 120-second TTL"] --> A{"Update with SET k v2"}
    A -->|No expiration option| B["TTL is cleared; key becomes persistent"]
    A -->|EX 120 / PX 120000| C["New deadline, computed from SET time"]
    A -->|KEEPTTL| D["Old deadline kept; TTL continues counting down"]
    A -->|EXAT / PXAT| E["New deadline at absolute timestamp"]
```

### When Should You Choose KEEPTTL?

- **Tokens with a fixed expiration date:** update metadata without extending lifetime.
- **Sessions with an absolute timeout:** update payload without letting the user extend the absolute lifetime just by triggering updates.
- **Caches timed to source data:** replace cached contents without shifting the shared expiration schedule.

If the requirement is **sliding expiration** (every valid access extends lifetime), `KEEPTTL` does **not** meet that requirement. When writing a new value, use `SET ... EX/PX ...` to extend; when reading and wishing to extend TTL, consider `GETEX` and an appropriate session design.

## 8. Interaction with NX, XX, GET, and Other Operations

`NX` and `XX` are write conditions:

- `NX`: write only when the key **does not exist**.
- `XX`: write only when the key **already exists**.
- When the condition is not met, Redis **changes neither the value nor the TTL** because the `SET` operation is not performed.

Example creating a token only once:

```redis
SET otp:phone:42 "code-123" NX EX 120
SET otp:phone:42 "code-456" NX EX 120
TTL otp:phone:42
```

The first command can succeed if the key does not exist; the second is rejected by the `NX` condition, so the TTL is not extended and the code is not overwritten. If the key already existed before the first command, even the first command will not write.

Example updating only while the key still exists, while preserving the old expiration:

```redis
SET session:42 "version-1" EX 120
SET session:42 "version-2" XX KEEPTTL
TTL session:42
```

In this example, `XX` prevents creating a new session if the session already expired; `KEEPTTL` preserves the deadline if the update succeeds. The two options solve **two separate problems**: existence condition and expiration time.

`GET` is a `SET` option to retrieve the previous value of the key, for example:

```redis
SET config:mode "old" EX 90
SET config:mode "new" GET KEEPTTL
TTL config:mode
```

The result of `SET ... GET ...` is the old value `old` (if present and a String), while the value in Redis changes to `new` and the old expiration is kept. The success response may differ from `OK` because `GET` changes the return value type. If the previous value is not a String, Redis may return a `WRONGTYPE` error.

**Do not combine two expiration options in one SET**, such as:

```redis
# Wrong: two mutually exclusive expiration options
SET cache:x value EX 60 PX 60000

# Wrong: requesting both a new TTL and keeping the old TTL
SET cache:x value EX 60 KEEPTTL
```

### Operations That Can Change or Preserve TTL Without SET

`EXPIRE`/`PEXPIRE` set relative expirations, `EXPIREAT`/`PEXPIREAT` set absolute expirations; `PERSIST` removes expiration. Several **non-SET** value-modifying operations such as `INCR` or `HSET` typically preserve the key's existing TTL. Therefore, you should not assume that "modifying any value always clears TTL": verify this behavior per command.

## 9. How Redis Enforces Expiration and Boundaries to Know

Redis stores expiration metadata and uses both **check on access (lazy expiration)** and **periodic cleanup (active expiration)** to remove expired keys. Accordingly:

- When a client reads a key past its expiration, Redis must treat the key as non-existent, even if memory has not yet been fully reclaimed.
- Do not rely on the actual instant a key is freed from RAM as a precise timer.
- Server time synchronization is critical, especially with `EXAT` and `PXAT`. Redis records expiration using absolute timestamps; adjusting the system clock can shift expiration timing.
- With RDB/AOF persistence and across restarts, TTLs are restored alongside data according to the corresponding mechanism; a key that has already expired by recovery time will not become valid again simply because the machine restarted.

Redis is not a job execution scheduler. If you need to *guarantee* sending an email at an exact time, use a scheduling/event system with retry mechanisms; key expiration only models data validity lifetimes.

### TTL, PTTL, and Special Return Codes

```redis
SET lab:ttl:present "ok"
TTL lab:ttl:present
PTTL lab:ttl:present

SET lab:ttl:short "ok" PX 5000
PTTL lab:ttl:short

TTL lab:ttl:missing
PTTL lab:ttl:missing
```

| Result | Meaning in `TTL` / `PTTL` |
| --- | --- |
| Non-negative number | Remaining time (seconds or milliseconds) |
| `-1` | Key **still exists**, but has **no expire** |
| `-2` | Key **does not exist** or has expired |

`TTL` returns seconds and `PTTL` returns milliseconds, so results may round/display differently near expiration. For short time thresholds, prefer `PTTL`. Do not write tests expecting a fixed exact TTL number upon read because time always advances between commands.

## 10. Choosing the Right Option for Business Needs

| Scenario | Suggested option | Why |
| --- | --- | --- |
| Query result cache kept 5 minutes from refresh | `EX 300` | Each newly written value gets a relative TTL |
| Simple sub-minute coordination lock | `NX PX 30000` | Allocates only if absent and sets millisecond lifetime in one command |
| Voucher ending at a pre-announced UTC time | `EXAT timestamp` | Multiple updates can still share the same deadline |
| Token expiring at a timestamp with millisecond precision | `PXAT timestamp_ms` | Exact millisecond timestamp format |
| Updating session payload without extending max lifetime | `KEEPTTL` | Preserves the old deadline |
| Sliding session 30 minutes after each update | `EX 1800` | Each write gets a fresh deadline |
| Modifying session only if it has not expired yet | `XX KEEPTTL` | Neither recreates a lost key nor extends its expiration |

**Choosing between EX and EXAT** depends on business time semantics:

- "Data is valid for 15 minutes from **write time**" → `EX 900`.
- "Data is valid only until **12:00 UTC on day X**" → `EXAT <Unix timestamp>`.

Repeatedly using `EX` to rewrite a token that is supposed to expire at an absolute timestamp can unintentionally extend the token's lifetime. Conversely, using `KEEPTTL` for a cache that needs a fresh TTL on each update can cause the newly refreshed value to expire immediately afterward.

## 11. Integrating with Java Applications

In Java Redis clients (Jedis/Lettuce/Spring Data Redis), APIs typically accept `Duration` for relative lifetimes or convert absolute timestamps into Redis command arguments. Exact method names depend on the library version; verify the corresponding API rather than assuming all clients share the same method names.

### 11.1. Duration for EX/PX

```java
import java.time.Duration;

Duration cacheTtl = Duration.ofMinutes(5);
long seconds = cacheTtl.getSeconds();      // 300 -> EX 300
long milliseconds = cacheTtl.toMillis();  // 300000 -> PX 300000
```

Only use `getSeconds()` when dropping milliseconds is acceptable. For instance, `Duration.ofMillis(1500).getSeconds()` is 1, not 1.5; to represent a full 1.5 seconds, use `PX 1500`. Some client APIs accept `Duration` directly and convert it to the appropriate unit automatically.

### 11.2. Instant for EXAT/PXAT

```java
import java.time.Instant;

Instant expiresAt = Instant.parse("2030-01-01T00:00:00Z");
long unixSeconds = expiresAt.getEpochSecond(); // 1893456000 -> EXAT
long unixMillis = expiresAt.toEpochMilli();    // 1893456000000 -> PXAT
```

If business logic stores timestamps as `ZonedDateTime` or `OffsetDateTime`, convert to `Instant` before extracting the Unix timestamp. Avoid confusing `Instant.getEpochSecond()` with `Instant.toEpochMilli()`.

### 11.3. Principles for Choosing APIs in a Java Client

Applications should treat `SET` with an expiration option as a single logical operation. For example, in Spring Data Redis, many `ValueOperations.set(key, value, Duration)` APIs allow setting TTL right at write time, though options like `KEEPTTL` or `EXAT` may require different APIs or an appropriate client version.

Do not replace a `SET ... EX` API with two ungrouped `set` and `expire` calls if the data must have an expiration right upon creation. Also define behavior when Redis is temporarily unavailable: retries may create a fresh `EX` window, whereas `EXAT` allows reusing a fixed deadline.

## 12. Reproducible Lab Exercises on a Redis Lab Instance

The following steps are intended for a **dedicated test instance**, using the prefix `lab:expiration:` to limit collisions with other keys. Observe approximate TTLs; latency between commands will vary the exact numbers.

### Experiment A — Distinguishing EX and PX

```bash
redis-cli SET lab:expiration:ex "a" EX 10
redis-cli SET lab:expiration:px "b" PX 1500
redis-cli TTL lab:expiration:ex
redis-cli PTTL lab:expiration:px
redis-cli GET lab:expiration:ex
redis-cli GET lab:expiration:px
```

After more than 1.5 seconds, `lab:expiration:px` will expire, whereas `lab:expiration:ex` can still exist if 10 seconds have not elapsed.

### Experiment B — Plain SET Clears TTL, KEEPTTL Preserves Deadline

```bash
redis-cli SET lab:expiration:keep "v1" EX 60
redis-cli TTL lab:expiration:keep
redis-cli SET lab:expiration:keep "v2" KEEPTTL
redis-cli TTL lab:expiration:keep
redis-cli SET lab:expiration:keep "v3"
redis-cli TTL lab:expiration:keep
```

Prediction: after `KEEPTTL`, TTL remains slightly below 60; after `SET ... "v3"` without options, TTL is `-1`.

### Experiment C — EXAT and PXAT with Future Timestamps

```bash
# Example timestamp: 2030-01-01T00:00:00Z
redis-cli SET lab:expiration:exat "v" EXAT 1893456000
redis-cli SET lab:expiration:pxat "v" PXAT 1893456000000

# Run on Redis supporting EXPIRETIME/PEXPIRETIME
redis-cli EXPIRETIME lab:expiration:exat
redis-cli PEXPIRETIME lab:expiration:pxat
redis-cli TTL lab:expiration:exat
redis-cli PTTL lab:expiration:pxat
```

Both commands establish the same deadline. If you practice **after 2030-01-01 UTC**, update the example to a new future timestamp; absolute timestamps in the past can no longer be used to observe positive TTLs.

### Experiment D — XX and KEEPTTL Conditions

```bash
redis-cli DEL lab:expiration:session
redis-cli SET lab:expiration:session "v2" XX KEEPTTL
redis-cli EXISTS lab:expiration:session

redis-cli SET lab:expiration:session "v1" EX 60
redis-cli SET lab:expiration:session "v2" XX KEEPTTL
redis-cli GET lab:expiration:session
redis-cli TTL lab:expiration:session
```

Prediction: `XX` does not create the key on the first attempt when absent; after creating with `EX 60`, the `XX KEEPTTL` update succeeds without extending the deadline.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `SET key value` to update a cache key with a TTL | Clears TTL; cache may persist longer than intended | Use `SET ... EX/PX` or `KEEPTTL` as required |
| Using `KEEPTTL` to extend a session | Deadline does not change; session still expires soon | Use a fresh `EX/PX` if policy is sliding TTL |
| Confusing `EX 1500` with `PX 1500` | TTL is off by a factor of 1,000 | Name variables clearly and specify units |
| Confusing Unix timestamp seconds/milliseconds | Key expires immediately or lives far too long | `getEpochSecond()` vs `toEpochMilli()` |
| Running `SET` then `EXPIRE` as two separate operations | Failure in between creates a key without TTL | Pass the expiration option directly inside `SET` |
| Specifying both `EX` and `KEEPTTL` | Invalid command | Choose either keeping old deadline or setting a new one |
| Assuming TTL is lost on Redis restart | Restored data may carry old expiration timestamps | Evaluate RDB/AOF and absolute timestamps |
| Expecting keys to disappear from RAM at the exact millisecond | Misunderstanding lazy/active expiration | Rely on read semantics and TTL checks, not TTL as a scheduler |
| Rewriting a token with `EX` on every retry | Accidentally extends token past its absolute limit | Persist original deadline and use `EXAT`/`PXAT` or keep proper TTL |

## 14. Self-Check Questions

1. How do `SET key value EX 15` and `SET key value PX 15` differ in expiration duration?
2. Why is `SET k v EX 30` safer than `SET k v` followed by `EXPIRE k 30` when a key must have a TTL?
3. A key has 50 seconds remaining. After `SET k new`, what does `TTL k` return? What about after `SET k new KEEPTTL`?
4. When is `EXAT` needed instead of `EX`? Does a Unix timestamp carry local time zone information?
5. Do `PXAT 1893456000000` and `EXAT 1893456000` set the same deadline? Why?
6. What does `SET k v XX KEEPTTL` do if `k` expired just before the command runs?
7. Which two states do `TTL` return values `-1` and `-2` distinguish?
8. Why does reading an expired key not necessarily mean RAM is reclaimed at that exact millisecond?
9. A token must end strictly at 18:00 UTC, but the application retries writes multiple times. In which situations would you choose `EX`, `EXAT`, or `KEEPTTL`?

**Remember:** `EX` and `PX` declare **relative durations**; `EXAT` and `PXAT` declare **absolute timestamps**; `KEEPTTL` **preserves the existing deadline** when updating a value. A `SET` command without an expiration option clears the old TTL of the overwritten key. Choose the option that matches business semantics, verify with `TTL`/`PTTL`, and always distinguish seconds from milliseconds so caches, sessions, or tokens do not live for the wrong duration.
