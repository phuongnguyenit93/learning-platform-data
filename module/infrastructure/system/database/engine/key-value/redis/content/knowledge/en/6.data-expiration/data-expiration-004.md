# PERSIST and Operations That Modify Key Expiration

A Redis key can exist indefinitely or carry an **expiration timestamp**. When learning TTL, many people only remember `EXPIRE` to set a lifetime and `TTL` to read remaining seconds. In real-world applications, however, **a data update command can preserve, remove, replace, or transfer a key's expiration**. Understanding the difference between these behaviors prevents caches from living forever unexpectedly, sessions from expiring too early, counters from never being cleaned up, or keys from being overwritten after a rename operation.

Redis is a key–value store supporting String, Hash, Set, Sorted Set, Streams, and other structures. The rules in this lesson mainly apply to **key-level TTL**, regardless of the value's type. This belongs to the **Data Expiration** section of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, preparing for key design, caching, transactions, replication, clustering, Java clients, and performance diagnostics.

After this lesson, you should be able to explain when `PERSIST` should be called, which commands preserve existing TTLs, which commands clear TTLs, how to preserve TTL with `KEEPTTL`, how to extend or shorten lifetimes using `GETEX`/`EXPIRE`, and how to verify state with `TTL`/`PTTL`.

## 1. Expiration State of a Key

Redis maintains a key's data and, if set, metadata about **when the key will expire**. TTL (*time to live*) is the **remaining** duration until that time. Once the time has passed, Redis treats the key as non-existent for access commands; physical memory cleanup may occur via active expiration or when the key is accessed.

```mermaid
flowchart LR
    A[Key does not exist] -->|SET key value| B[Key exists, no TTL]
    B -->|EXPIRE key seconds| C[Key exists, has TTL]
    C -->|PERSIST key| B
    C -->|Expires or DEL| A
    B -->|DEL| A
    C -->|SET key value without expiration option| B
```

To inspect which state a key is in, use:

```redis
TTL lab:expire:example
PTTL lab:expire:example
EXISTS lab:expire:example
```

| Result | Meaning |
| --- | --- |
| `TTL key` returns `-2` | Key does not exist (including when already expired) |
| `TTL key` returns `-1` | Key exists but has no expiration set |
| `TTL key` returns a non-negative integer | Remaining seconds, rounded down; can be `0` when under one second remains |
| `PTTL key` returns a non-negative integer | Remaining milliseconds; also uses `-1`/`-2` with the same meanings |
| `EXISTS key` returns `1` or `0` | Key exists or not; does not tell whether the key has a TTL |

`TTL` returns the **remaining time**, not the number of seconds initially configured. The value can change between two calls; do not write tests expecting it to always equal 60 immediately after `EXPIRE 60`. Redis also supports `EXPIRETIME`/`PEXPIRETIME` to query the **absolute expiration timestamp**, on Redis versions that support those commands.

**Distinguish expiration from eviction:** expiration comes from a timestamp configured for the key; eviction comes from a memory policy such as `allkeys-lru` when Redis needs to free RAM. A key with a remaining TTL can still be evicted if the policy allows it. Also, never treat TTL as a backup or durability guarantee: persistence and replication address different requirements.

## 2. PERSIST: Removing Expiration While Keeping the Key and Value

`PERSIST` is a command that **removes expiration metadata** from an existing key. It **does not delete the key, does not change its type or value**, and does not set a new expiration.

Syntax:

```redis
PERSIST key
```

Return value:

| Value | Interpretation |
| --- | --- |
| `1` | Successfully removed the key's expiration |
| `0` | No expiration to remove: the key does not exist or currently has no TTL |

Practice:

```redis
SET lab:expire:profile:7 "An" EX 120
TTL lab:expire:profile:7
PERSIST lab:expire:profile:7
TTL lab:expire:profile:7
GET lab:expire:profile:7
PERSIST lab:expire:profile:7
```

Expected output: the first `TTL` is a positive number near 120; the first `PERSIST` returns `1`; the next `TTL` returns `-1`; `GET` still returns `An`; the second `PERSIST` returns `0`. If you wait too long and let the key expire before calling `PERSIST`, the first call can also return `0`.

`PERSIST` applies to the **entire key**: if `lab:expire:profile:7` is a Hash, Set, or Sorted Set, it removes that key's TTL as well. Do not confuse this with Hash field-level TTL features that may exist in newer Redis versions: `PERSIST` here is a key-level operation.

### When Is PERSIST Useful?

- Promoting a temporary record into one that should be kept longer, **when that is an intentional business decision**.
- Restoring the state of a key that had a TTL attached by mistake, after confirming it should be retained.
- Practicing the distinction between "existing key with no TTL" and "expired key".

Be especially careful with caches and sessions: calling `PERSIST` on a cache key can keep stale data from ever expiring automatically; stripping TTL from a session can violate session expiration policy. Keeping a key indefinitely also does not guarantee Redis will never lose it due to eviction, restarts, crashes, or persistence settings.

## 3. Commands That Update Values While Usually Keeping TTL

**Rule of thumb:** operations that only **modify the contents of an existing key**, without replacing the entire key, generally preserve the assigned expiration timestamp. For example:

| Data type | Commands that usually keep existing TTL | Why pay attention? |
| --- | --- | --- |
| Integer String | `INCR`, `INCRBY`, `DECR` | Counters still expire even after being incremented many times |
| String | `APPEND`, `SETRANGE` | Modifies existing content rather than `SET` replacing the whole value |
| Hash | `HSET`, `HDEL`, `HINCRBY` | Updating a field does not automatically clear the Hash's TTL |
| List | `LPUSH`, `RPUSH`, `LPOP` | List operations preserve TTL **if the key still exists** |
| Set | `SADD`, `SREM` | Modifies Set membership |
| Sorted Set | `ZADD`, `ZINCRBY`, `ZREM` | Updating scores/members does not automatically refresh expiration |
| Stream | `XADD`, `XTRIM` | Adding/trimming entries does not automatically reset the Stream key's TTL |

**Important exception:** a command that removes the last remaining element can cause the **entire key to be deleted**; in that case the TTL also vanishes because the key is gone. If a command runs on a non-existent key and creates a new key (such as `INCR` or `SADD`), the new key does not automatically get a TTL. You must set an expiration separately if it should expire.

Example:

```redis
SET lab:expire:views 10 EX 90
INCR lab:expire:views
TTL lab:expire:views

HSET lab:expire:user:7 name "An"
EXPIRE lab:expire:user:7 90
HSET lab:expire:user:7 level "intermediate"
TTL lab:expire:user:7

SADD lab:expire:members learner:7
EXPIRE lab:expire:members 90
SADD lab:expire:members learner:8
TTL lab:expire:members
```

Subsequent `TTL` calls will still show time remaining near 90 seconds, not `-1`. More importantly, `INCR`, `HSET`, and `SADD` **do not automatically extend** the TTL back to 90 seconds; the clock keeps counting down from when `EXPIRE` or `SET ... EX` was set.

## 4. Overwriting the Whole Key Can Remove the Old TTL

A plain `SET key value` command **replaces the key's value** and **clears its existing TTL**. This is a common cache bug: an application calls `SET` to refresh a payload but forgets to reapply the expiration, turning the key persistent under expiration rules.

```redis
SET lab:expire:cache:42 "version-1" EX 120
TTL lab:expire:cache:42
SET lab:expire:cache:42 "version-2"
TTL lab:expire:cache:42
GET lab:expire:cache:42
```

Result: after the second `SET`, `TTL` returns `-1` and the value is `version-2`. Similarly, commands that replace the entire String value such as `GETSET` or overwriting via `MSET` can clear the old expiration on the rewritten keys. In an `MSET` example, keys not included in the write list remain unchanged.

By contrast, if a key already has a TTL and you use `HSET` to add a field or `ZADD` to update a score, the expiration is preserved per Section 3. Do not apply `SET`'s rule to every write command, nor assume every write command preserves TTL.

Some commands recreate a value together with a defined expiration:

```redis
SET lab:expire:cache:42 "version-3" EX 60
TTL lab:expire:cache:42
SET lab:expire:cache:42 "version-4" PX 15000
PTTL lab:expire:cache:42
```

`EX 60` sets a new expiration in seconds; `PX 15000` sets a new expiration of 15,000 milliseconds. Both operations **replace** the previous expiration. Dedicated commands like `SETEX` and `PSETEX` also write a value with an expiration, though for new code, `SET` with expiration options keeps syntax unified and clear.

## 5. SET KEEPTTL: Updating a String Without Clearing Expiration

When you want to overwrite a String value while **keeping the previous expiration timestamp**, use the `KEEPTTL` option:

```redis
SET lab:expire:cache:42 "payload-a" EX 120
TTL lab:expire:cache:42
SET lab:expire:cache:42 "payload-b" KEEPTTL
TTL lab:expire:cache:42
GET lab:expire:cache:42
```

`TTL` after `KEEPTTL` continues counting down from the original timestamp rather than resetting to 120 seconds. `KEEPTTL` differs from `EX`, `PX`, `EXAT`, and `PXAT`: one **keeps** the old expiration while the others **set** a new one. Do not combine `KEEPTTL` with a new-expiration option in the same `SET` command.

Commonly used options:

| Syntax | Effect on TTL |
| --- | --- |
| `SET k v` | Replaces value, clears old expiration |
| `SET k v KEEPTTL` | Replaces value, preserves old expiration if the key already had one |
| `SET k v EX 60` | Replaces value, sets 60-second expiration |
| `SET k v PX 1500` | Replaces value, sets 1,500-millisecond expiration |
| `SET k v EXAT 1893456000` | Sets **absolute expiration timestamp** in Unix seconds |
| `SET k v PXAT 1893456000000` | Sets **absolute expiration timestamp** in Unix milliseconds |
| `SET k v NX EX 60` | Creates only if key does not exist; sets TTL if creation succeeds |
| `SET k v XX KEEPTTL` | Writes only if key already exists; keeps old expiration |

The timestamps in the table illustrate syntax only, not recommended deadlines for live data. If a timestamp in the past is passed, the key may be treated as immediately expired. `NX` and `XX` are mutually exclusive write conditions and cannot be used together. When the write condition is not met, Redis changes neither the key's value nor its TTL.

**Note when using a Java client:** APIs for `SET` may name options `SetParams`, `SetArgs`, or similar structures depending on Jedis, Lettuce, or library version. Inspect the actual command sent to Redis; a simple `set(key, value)` call typically strips TTL even if the key was previously created with `setex`.

## 6. EXPIRE, PEXPIRE, and Conditions for Extending/Shortening

`EXPIRE` sets a relative expiration in **seconds**, while `PEXPIRE` uses **milliseconds**. `EXPIREAT`/`PEXPIREAT` take absolute timestamps in Unix seconds/milliseconds.

```redis
SET lab:expire:job "pending"
EXPIRE lab:expire:job 60
TTL lab:expire:job
PEXPIRE lab:expire:job 15000
PTTL lab:expire:job
```

Calling `EXPIRE` again **replaces the current expiration timestamp**; it does not add seconds onto the old TTL. The command returns `1` when the expiration is set and `0` when it cannot be set (for example, the key does not exist or the condition is not satisfied). A relative duration of 0 or negative, or an absolute timestamp in the past, causes the key to be deleted immediately rather than keeping the key with a "negative TTL".

Starting in Redis 7, `EXPIRE`/`PEXPIRE`/`EXPIREAT`/`PEXPIREAT` support several **conditional options**:

| Option | Meaning | Example purpose |
| --- | --- | --- |
| `NX` | Set expiration only when the key **has no** expiration yet | Attach TTL for the first time; avoid refreshing an existing expiration |
| `XX` | Set expiration only when the key **already has** an expiration | Avoid accidentally making a persistent key temporary |
| `GT` | Set only when the new expiration is **later than** the current one | Extend without shortening |
| `LT` | Set only when the new expiration is **earlier than** the current one | Shorten without extending |

`GT` and `LT` treat a key with no TTL as having an **infinite** expiration. Consequently, `EXPIRE key 60 GT` will not attach a TTL to a persistent key, whereas `EXPIRE key 60 LT` can. Do not combine `NX` with `XX`, `GT`, or `LT`; `GT` and `LT` are also mutually exclusive.

Small experiment on one key:

```redis
SET lab:expire:conditional "value"
EXPIRE lab:expire:conditional 60 NX
EXPIRE lab:expire:conditional 120 NX
EXPIRE lab:expire:conditional 120 GT
EXPIRE lab:expire:conditional 30 LT
TTL lab:expire:conditional
```

Under rapid execution, the `EXPIRE` commands return `1`, `0`, `1`, and `1` respectively. The final TTL is close to 30 seconds. Try running `PERSIST` first and then `EXPIRE ... GT` to verify the infinite-expiration rule.

## 7. GETEX: Reading While Adjusting Expiration

`GETEX` reads a **String value** and can **modify its expiration in the same command**. Syntax:

```text
GETEX key [EX seconds | PX milliseconds | EXAT unix-seconds | PXAT unix-milliseconds | PERSIST]
```

Example extending a session on each access:

```redis
SET lab:expire:session:7 "active" EX 60
TTL lab:expire:session:7
GETEX lab:expire:session:7 EX 60
TTL lab:expire:session:7
```

`GETEX ... EX 60` reads the value and resets the expiration to **60 seconds from the GETEX command**, refreshing the expiration on activity. Do not confuse this with plain `GET`: `GET` is read-only and **does not change** the expiration time. Redis also supports:

```redis
GETEX lab:expire:session:7 PERSIST
TTL lab:expire:session:7
```

In this example, `GETEX ... PERSIST` both returns `active` and **removes the TTL**: `TTL` becomes `-1`. This behavior is easy to overlook when sessions are required to have an expiration. `GETEX` requires a String key (or a non-existent key); if the key is a Hash/List, the command returns `WRONGTYPE`.

### Is Extending Sessions Always Appropriate?

A login session may have two bounds: **idle timeout** (expires after inactivity) and **absolute lifetime** (mandatory expiration after a point in time). If `GETEX ... EX 60` is called on every request, the key can survive indefinitely as long as the user keeps accessing it. When business rules require an absolute limit, the application must store and check that limit separately and refuse to extend past the allowed cutoff.

Similarly, automatically extending cache TTL after **every read** can keep rarely refreshed but frequently accessed data stale indefinitely. Caches need **freshness** and invalidation policies, not just sliding expiration.

## 8. How Renaming, Copying, and Restoring Keys Affect TTL

Write commands are not the only ones that change a key's lifecycle. Several **key transfer** operations also move or replace expirations:

| Command | Main TTL behavior |
| --- | --- |
| `RENAME source destination` | Transfers both value and TTL from `source` to `destination`; if destination already exists, its state is replaced by source's |
| `RENAMENX source destination` | Renames only when destination does not exist; if not renamed, both keys' TTLs remain unchanged |
| `COPY source destination [REPLACE]` | Copies value and TTL metadata to the destination key; source remains |
| `MOVE key db` | If successfully moved to another database, the key carries its TTL; not used to move keys arbitrarily across Cluster nodes |
| `DEL`/`UNLINK` | Deletes the key (or unlinks it from the keyspace), thereby removing its TTL too |
| `DUMP` combined with `RESTORE` | Payload from `DUMP` does not include expiration; `RESTORE` takes a separate TTL in milliseconds or the `ABSTTL` option |

Test renaming and copying on two separate key groups:

```redis
SET lab:expire:rename:source "old-value" EX 90
SET lab:expire:rename:dest "previous-dest" EX 300
RENAME lab:expire:rename:source lab:expire:rename:dest
TTL lab:expire:rename:dest
TTL lab:expire:rename:source

SET lab:expire:copy:source "copy-me" EX 120
COPY lab:expire:copy:source lab:expire:copy:dest
TTL lab:expire:copy:source
TTL lab:expire:copy:dest
```

After `RENAME`, destination TTL is near 90 seconds, while the source key no longer exists (`-2`). The destination's old 300-second TTL was replaced by the source key's TTL. After `COPY`, both source and destination exist and have remaining TTLs near 120 seconds (not necessarily identical to the exact second).

In Redis Cluster, multi-key operations like `RENAME`/`COPY` are also subject to hash slot constraints. Do not design cross-shard key movement flows based solely on single-node Redis behavior.

## 9. Concurrency Races: Is INCR Followed by EXPIRE Truly Safe?

A common pattern is counting a user's requests within a window:

```text
INCR rate:user:7
EXPIRE rate:user:7 60
```

If `EXPIRE` is called **on every request**, the lifetime resets to 60 seconds after every increment, continually sliding the window forward. If `EXPIRE` is called only when `INCR` returns `1`, a gap still exists between the two commands: the process could crash after `INCR` before setting the TTL. The counter would then live indefinitely. Two independent calls are not an atomic transaction either.

An example **Lua script running in Redis** to increment the counter and set the initial expiration in the same operation:

```lua
-- KEYS[1]: counter key, e.g. lab:expire:rate:user:7
-- ARGV[1]: TTL in seconds, e.g. 60
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
```

Example executed directly from **interactive redis-cli**:

```redis
EVAL "local n = redis.call('INCR', KEYS[1]); if n == 1 then redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1])); end; return n" 1 lab:expire:rate:user:7 60
TTL lab:expire:rate:user:7
```

Because the script runs atomically on the server, commands from other clients cannot interleave between the script's `INCR` and `EXPIRE`. In Redis Cluster, scripts touching multiple keys must satisfy hash slot rules; this example uses only a single key.

The script demonstrates a **fixed window starting when the counter is created**. It does not cover all production rate-limiting concerns, such as boundary bursts, request retries, clocks, fallback behavior when Redis is unavailable, or cases where the key previously held wrong data or had its TTL stripped. Use concurrency tests and metrics before deploying to production.

## 10. Comprehensive Lab on Key Lifecycle

Run the following command groups on a **dedicated practice Redis instance**, using `redis-cli`. For clarity, use keys under the `lab:expire:` namespace. Commands can be rerun after deleting these keys; never run `FLUSHDB`/`FLUSHALL` on shared Redis instances.

### A. Distinguishing PERSIST, SET, and KEEPTTL

```redis
SET lab:expire:demo:a "v1" EX 180
TTL lab:expire:demo:a
PERSIST lab:expire:demo:a
TTL lab:expire:demo:a
EXPIRE lab:expire:demo:a 90
SET lab:expire:demo:a "v2"
TTL lab:expire:demo:a
EXPIRE lab:expire:demo:a 90
SET lab:expire:demo:a "v3" KEEPTTL
TTL lab:expire:demo:a
```

Results to explain: `PERSIST` clears the expiration; `SET ... "v2"` without an expiration option also clears the TTL; `SET ... KEEPTTL` preserves the expiration just set by `EXPIRE 90`.

### B. Comparing Field Updates and Read-with-Extension

```redis
HSET lab:expire:demo:hash field1 one
EXPIRE lab:expire:demo:hash 90
HSET lab:expire:demo:hash field2 two
TTL lab:expire:demo:hash

SET lab:expire:demo:session "online" EX 60
GET lab:expire:demo:session
TTL lab:expire:demo:session
GETEX lab:expire:demo:session EX 60
TTL lab:expire:demo:session
GETEX lab:expire:demo:session PERSIST
TTL lab:expire:demo:session
```

Point out: `HSET` preserves the Hash's TTL; `GET` does not extend; `GETEX ... EX 60` extends; `GETEX ... PERSIST` removes the String session's expiration.

### C. Testing Conditional Options and Immediate Expiration

```redis
SET lab:expire:demo:condition "x"
EXPIRE lab:expire:demo:condition 120 NX
EXPIRE lab:expire:demo:condition 30 LT
EXPIRE lab:expire:demo:condition 120 GT
TTL lab:expire:demo:condition
EXPIRE lab:expire:demo:condition 0
EXISTS lab:expire:demo:condition
TTL lab:expire:demo:condition
```

In this example, `EXPIRE ... 0` makes the key disappear immediately; the last two commands return `0` and `-2`. Distinguish a key that **has been deleted** from one that exists **with no expiration** (`TTL = -1`).

### D. Cleaning Up Only the Lesson's Data

```redis
UNLINK lab:expire:profile:7 lab:expire:views lab:expire:user:7 lab:expire:members lab:expire:cache:42 lab:expire:job lab:expire:conditional lab:expire:session:7 lab:expire:rename:source lab:expire:rename:dest lab:expire:copy:source lab:expire:copy:dest lab:expire:rate:user:7 lab:expire:demo:a lab:expire:demo:hash lab:expire:demo:session lab:expire:demo:condition
```

`UNLINK` detaches the specified keys and frees memory via the appropriate mechanism; the return value is the number of keys actually removed, which can be less than the list length if some already expired. Listing all lab key names explicitly avoids deleting other Redis data by mistake. If extended practice creates additional keys, confirm they belong to you before cleaning them up.

## 11. Common Mistakes in Java Applications and How to Verify

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Cache never expires after an update | New `SET` overwrote it without `EX`/`PX`/`KEEPTTL` | Define a clear TTL policy per write path; inspect `TTL` after updates |
| Session lives forever despite configured idle timeout | `PERSIST` or `GETEX ... PERSIST` was called by mistake | Audit Redis call sites and session expiration policy |
| Hash expires while application is still adding fields | `HSET` keeps the old TTL and does not auto-extend | Decide whether `EXPIRE` is needed on updates or only the initial deadline applies |
| Newly created counter lacks a TTL | `INCR` created the key and app crashed before `EXPIRE` | Use a Lua script/function or appropriate atomic strategy |
| Key deleted right after TTL command | `EXPIRE 0`, `PEXPIRE 0`, or past `EXPIREAT` timestamp | Check time values and seconds/milliseconds units |
| After `RENAME`, destination TTL differs from expected | Source's TTL transferred to destination, replacing destination's old TTL | Check TTL before/after and intent of renaming |
| Client-observed TTL varies slightly | Time elapsed between calls or network latency | Assert within a **reasonable range**; use `PTTL` for fine resolution |
| Key disappears early | Eviction, manual deletion, reset, or another app path | Inspect memory policy, eviction metrics, and write-path logs |

A Java application often has multiple write paths to the same key: a creation API uses `SET ... EX`, a sync job uses `SET`, a read request uses `GETEX`, and a cleanup task uses `PERSIST` or `DEL`. If even one write path breaks the TTL policy, the key's lifecycle diverges from the design. Centralize key creation/updates in a Redis access layer with explicit rules, verify after critical operations, and monitor anomalous `TTL = -1` cases for key groups that must expire.

**Note on persistence:** Redis can save expiration timestamp metadata to durable storage via the appropriate mechanism; a restart does not mean TTL resets to its initial value. Keys already past their expiration timestamp upon reload will not be treated as valid data. Therefore, when testing RDB/AOF recovery, distinguish persistence bugs from keys expiring as designed.

## 12. Self-Check Questions

1. After `SET k v EX 60`, what results do two consecutive calls to `PERSIST k` return? Why can `GET k` still read the value?
2. An application calls `SET k "new"` to refresh a cache key that currently has a TTL. How does the TTL change? Which `SET` syntaxes can **keep** or **replace** the expiration?
3. Why does `HSET` update a Hash without clearing its TTL, whereas a plain `SET` can clear TTL?
4. How do `GET k`, `GETEX k EX 60`, and `GETEX k PERSIST` differ regarding session lifecycle?
5. When does `EXPIRE key 120 GT` fail even though the key still exists? What is the difference between `NX`, `XX`, `GT`, and `LT`?
6. Why can `RENAME source dest` alter `dest`'s TTL without the application calling `EXPIRE dest`?
7. If multiple Java instances call `INCR` then `EXPIRE`, what problems can arise? What does putting the logic in a single script solve?
8. When `TTL` returns `-2`, can you conclude for certain that the key was evicted? What other causes must be checked?

**Remember:** `PERSIST` only **removes the expiration** without deleting data. In-place modification commands like `INCR`, `HSET`, or `SADD` usually **preserve existing expiration**; plain `SET` **clears the old expiration**, while `SET ... KEEPTTL` **keeps** it and `SET ... EX/PX` **replaces** it. `GETEX` both reads and adjusts expiration, `EXPIRE` accepts `NX`/`XX`/`GT`/`LT` conditions, and `RENAME`/`COPY` carry TTL metadata according to each command's rules. Understanding a key's lifecycle across every operation is foundational to designing reliable caches, sessions, counters, and Redis systems.
