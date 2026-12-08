# SET, GET, and Conditional Write Options in Redis

Redis is a primarily in-memory key–value data store supporting String, Hash, Set, Sorted Set, and Streams. Among these, **String** is the simplest yet foundational data type: it can hold text, JSON, binary data, or numeric representations used as counters. The two foundational commands for working with Strings are **`SET`** (write a value) and **`GET`** (read a value).

In the **Strings and Counters** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, this lesson focuses on **unconditional** and **conditional** writes: writing only if the key does not exist (`NX`), writing only if the key already exists (`XX`), returning the previous value (`GET` within `SET`), and combining those options with a time-to-live (TTL). These operations frequently appear when building caches, sessions, idempotency markers, handling concurrent contention, and integrating Redis into Java applications.

**Objectives:** after this lesson, you will be able to predict the outcome of `GET`/`SET`, distinguish `nil` from an empty string, use `NX` and `XX` appropriately for business requirements, set TTL atomically at write time, explain the atomicity boundaries of a single command, and recognize when a transaction or prior-value check is required.

## 1. Redis Strings and the Key–Value Model

A Redis key has **one data type** at any given time. For the String type, the value is actually **a sequence of bytes**, not necessarily Unicode text. Redis can store UTF-8 strings, JSON-encoded strings, integers represented as characters, or binary payloads. The application decides how to serialize and decode the value.

Example in a Redis lab:

```redis
SET user:42:name "Lan"
GET user:42:name

SET user:42:theme "dark"
GET user:42:theme

SET view:article:17 0
GET view:article:17
```

The respective results are `Lan`, `dark`, and the string representation of `0`. For `view:article:17`, we can use `INCR` to increment the count atomically instead of writing read–add–write logic in Java.

| Concept | Meaning |
| --- | --- |
| **Key** | Identifier name such as `user:42:name`; used to locate data |
| **Value** | String contents; can be text or binary bytes |
| **Type** | Data type of the key, e.g., `string`, `hash`, `set` |
| **TTL** | Optional expiration lifetime of the **entire key** |
| **Reply** | Redis response: success, value, `nil`, or error |

**Do not confuse a Redis String with Java's character-based `String`.** For example, a small compressed file or a protobuf payload can be stored in a Redis String, but reading it with a UTF-8 codec will not necessarily yield meaningful text. For binary data, use a client and serializer that support `byte[]`.

## 2. GET: Reading the Contents of a String Key

Syntax:

```text
GET key
```

Example:

```redis
SET lab:strings:color "blue"
GET lab:strings:color
GET lab:strings:missing
```

| Scenario | GET Result |
| --- | --- |
| Key exists and holds String `blue` | Returns byte sequence containing `blue` |
| Key exists with an empty String | Returns empty String (`""`), **distinct from null** |
| Key does not exist or has expired | Returns `nil` / Null Reply |
| Key holds a Hash/List/Set/... | Returns `WRONGTYPE` error |

Example distinguishing an empty string from a missing key:

```redis
SET lab:strings:empty ""
GET lab:strings:empty
EXISTS lab:strings:empty
GET lab:strings:missing
EXISTS lab:strings:missing
```

`GET` **does not automatically refresh the TTL**. A key with a 60-second expiration continues counting down after each `GET` read. If business logic requires extending the expiration on read, an appropriate mechanism such as `GETEX` on supported versions or another TTL-updating command must be used; you cannot rely on a plain `GET`.

When using `redis-cli`, the default output mode displays an empty string and `(nil)` differently, whereas `--raw` can omit certain visual cues. Do not rely on a CLI screenshot alone to conclude that an empty string is a nonexistent key.

### 2.1. When Does GET Return an Error?

The following command creates a Hash:

```redis
HSET lab:strings:profile name "Lan"
TYPE lab:strings:profile
GET lab:strings:profile
```

`TYPE` reports `hash`. Because `GET` requires a String, Redis returns `WRONGTYPE`; the server does not automatically convert a Hash into JSON or a String. To read the `name` field of the Hash, use `HGET lab:strings:profile name`.

**Complexity:** `GET` has an average lookup complexity of O(1), but for large values, total response time also includes data copying, network transfer, and client-side decoding. Therefore, you should not assume a `GET` of a multi-MB value is as fast as a `GET` of a few bytes.

## 3. SET: Writing a New Value or Overwriting an Existing One

Basic syntax:

```text
SET key value
```

```redis
SET lab:strings:status "pending"
GET lab:strings:status

SET lab:strings:status "approved"
GET lab:strings:status
```

Without conditional options, `SET` **creates the key if it does not exist** and **overwrites it if it does**. If the command succeeds without the `GET` option, Redis returns `OK`.

### 3.1. SET Can Change a Key's Type

Unlike `GET`, `SET` does not require the existing value to be a String. If a key currently holds a Hash, an unconditional `SET` replaces the previous content with a String:

```redis
HSET lab:strings:record name Lan
TYPE lab:strings:record
SET lab:strings:record "replaced"
TYPE lab:strings:record
GET lab:strings:record
```

After `SET`, the key has type `string`. This is standard Redis behavior, but also a risk if an application reuses the same key name for different purposes. Design namespaces such as `user:42:profile` (Hash) separately from `user:42:name` (String), and clearly define data ownership.

### 3.2. A Plain SET Clears the Existing TTL

```redis
SET lab:strings:token "v1" EX 120
TTL lab:strings:token

SET lab:strings:token "v2"
TTL lab:strings:token
```

The second `SET` command has no expiration option; when the write succeeds, Redis **removes the existing expiration**. `TTL` then returns `-1` (key exists, no TTL), rather than continuing to count down from 120. This is a very common cause of caches or sessions living longer than intended.

## 4. Full SET Syntax and Option Groups

In modern Redis versions, the standard syntax is:

```text
SET key value [NX | XX] [GET]
              [EX seconds | PX milliseconds |
               EXAT unix-time-seconds | PXAT unix-time-milliseconds | KEEPTTL]
```

| Option | Condition / Effect | Group |
| --- | --- | --- |
| `NX` | Only SET if the key **does not exist** | Write condition |
| `XX` | Only SET if the key **already exists** | Write condition |
| `GET` | Returns the **previous String value before writing** (if any) | Reply mode |
| `EX n` | Sets a new TTL of `n` seconds | Relative expiration |
| `PX n` | Sets a new TTL of `n` milliseconds | Relative expiration |
| `EXAT t` | Expires at Unix timestamp `t` in seconds | Absolute expiration |
| `PXAT t` | Expires at Unix timestamp `t` in milliseconds | Absolute expiration |
| `KEEPTTL` | Retains the key's existing expiration when overwriting | Preserved expiration |

`NX` and `XX` are **mutually exclusive**. Likewise, choose **at most one** of `EX`, `PX`, `EXAT`, `PXAT`, or `KEEPTTL`. You can combine one write condition with one expiration option, such as `SET key value NX EX 60`.

**Compatibility note:** `SET` options have expanded over time. `KEEPTTL` was introduced in Redis 6.0, while `GET` inside `SET` and `EXAT`/`PXAT` were introduced in Redis 6.2. Always verify the actual server and client versions before using newer features on a cluster or managed Redis service.

## 5. NX: Create a Key Only If It Does Not Exist

`NX` stands for *Not eXists*. When passed to `SET`:

```text
SET key value NX
```

Redis checks whether the key exists and writes only if the key **does not exist** at the moment the command executes. Both the check and the write occur **within the same command**, eliminating the race window between checking and writing.

Example:

```redis
DEL lab:strings:once
SET lab:strings:once "worker-A" NX
SET lab:strings:once "worker-B" NX
GET lab:strings:once
```

Assuming no other client modifies the key:

1. The first `SET ... NX` succeeds, returns `OK`, and stores `worker-A`.
2. The second `SET ... NX` does not write and returns a Null Reply (typically displayed as `(nil)` by `redis-cli`).
3. `GET` returns `worker-A`, not `worker-B`.

### 5.1. NX with TTL: Creating an Expiring Marker

```redis
SET dedup:request:8f21 "processing" NX EX 600
TTL dedup:request:8f21
```

This command has two properties:

- If the key does not exist, it creates the value `processing` **and** a 600-second TTL in a single operation.
- If the key already exists, it **does not** modify the value and **does not** extend the TTL.

This pattern commonly helps prevent duplicate processing of a repeated request within a time window. However, it **does not guarantee exactly-once** side effects outside Redis. If the marker expires before the workflow finishes, or a Redis failover loses the write, the request may execute again. For payments or orders, durable idempotency at the transactional source of truth and proper retry handling are still required.

### 5.2. NX and Expired Keys

Redis treats an expired key as nonexistent when evaluating write conditions. Consequently, once a key with a TTL expires, `SET ... NX` can create that key again. Do not rely on `NX` to guarantee that an ID is created only once over all history if the key can expire or be deleted.

## 6. XX: Overwrite Only an Existing Key

`XX` stands for *eXists*. With `SET key value XX`, Redis writes only if the key exists **at execution time**:

```redis
DEL lab:strings:session
SET lab:strings:session "v2" XX
GET lab:strings:session

SET lab:strings:session "v1"
SET lab:strings:session "v2" XX
GET lab:strings:session
```

When the key does not exist, `XX` does not create it and returns a Null Reply. When the key exists, `XX` writes the new value. If the entry expired before the command executes, `XX` does not "resurrect" it.

### 6.1. XX Does Not Preserve TTL Unless Requested

```redis
SET lab:strings:session "v1" EX 180
SET lab:strings:session "v2" XX
TTL lab:strings:session
```

**Result:** `XX` only checks whether the key exists; it does not automatically keep the previous expiration. Upon a successful update, a plain `SET` clears the TTL, so `TTL` returns `-1`.

To update an existing key while **keeping the same expiration deadline**:

```redis
SET lab:strings:session "v1" EX 180
SET lab:strings:session "v2" XX KEEPTTL
TTL lab:strings:session
```

To update and **extend the expiration from the write time**:

```redis
SET lab:strings:session "v2" XX EX 180
```

These two strategies have different semantics:

| Strategy | Command | Expiration Deadline |
| --- | --- | --- |
| **Absolute session lifetime** | `SET ... XX KEEPTTL` | Preserves the existing deadline |
| **Sliding session lifetime** | `SET ... XX EX 180` | Starts a fresh 180-second expiration |

`XX` does not mean "update only if the old value matches an expected value." It is an **existence check**, not a *value-based compare-and-set*.

## 7. Comparing Unconditional, NX, and XX

| State Before Calling SET | `SET k "B"` | `SET k "B" NX` | `SET k "B" XX` |
| --- | --- | --- | --- |
| Key does not exist | Writes `B`, `OK` | Writes `B`, `OK` | No write, Null |
| Key holds String `A` | Overwrites with `B`, `OK` | No write, Null | Overwrites with `B`, `OK` |
| Key holds a Hash | Replaces Hash with String `B`, `OK` | No write, Null | Replaces Hash with String `B`, `OK` |
| Key has expired | Treated as missing, writes `B` | Can write `B` | No write if expired |

These cases assume no concurrent modification by another client and no `GET` option inside `SET`. When a `SET` command is skipped due to `NX` or `XX`, **the existing value and TTL remain unchanged**. When `SET` actually writes successfully, normal `SET` TTL-modification rules apply.

```mermaid
flowchart TD
    Start["Client: SET k v"] --> Cond{"Has NX / XX option?"}
    Cond -->|No| Write["Write v; apply new TTL or clear/keep TTL per option"]
    Cond -->|NX| Nx{"Key does not exist?"}
    Cond -->|XX| Xx{"Key exists?"}
    Nx -->|Yes| Write
    Nx -->|No| Skip["Skip; value and TTL unchanged"]
    Xx -->|Yes| Write
    Xx -->|No| Skip
    Write --> Success["Success reply: OK if GET not used"]
    Skip --> NoWrite["Null reply if GET not used"]
```

The diagram illustrates command-level semantics. Redis processes the check and write steps of **a single `SET` command** atomically on that key; persistence and failover details belong to a separate layer of guarantees.

## 8. GET as a Read Command vs. GET Inside SET to Fetch the Old Value

The two uses of the word `GET` have distinct meanings:

| Syntax | Function | Modifies the Key? |
| --- | --- | --- |
| `GET key` | Reads the current String | No |
| `SET key newValue GET` | Writes the new String and returns the String **before the write** | Yes, if the write condition permits |

Example replacing a value and retrieving the prior version:

```redis
SET lab:strings:mode "draft"
SET lab:strings:mode "published" GET
GET lab:strings:mode
```

`SET ... GET` returns `draft`, while the subsequent `GET` returns `published`. In simple cases this behaves like `GETSET`, though `SET` is more flexible because it can combine conditions and TTL options depending on the version.

When the key does not exist yet, `SET k "new" GET` writes `new` but returns `nil` because **there was no previous value**. Therefore, **`nil` from `SET ... GET` does not by itself prove that the write failed**.

### 8.1. GET Inside SET and TTL

```redis
SET lab:strings:mode "draft" EX 60
SET lab:strings:mode "published" GET KEEPTTL
TTL lab:strings:mode
```

The write returns the old value and preserves the deadline. Omitting `KEEPTTL` causes `SET ... GET` to clear the TTL just like any `SET` without an expiration option.

### 8.2. GET Inside SET with NX/XX

```redis
SET lab:strings:guard "first" NX EX 30
SET lab:strings:guard "second" NX GET EX 30
GET lab:strings:guard
```

The second command does not write because the key already exists; with `GET`, Redis can return the **existing String value** (`first`) instead of `OK`. Do not write code assuming every conditional `SET` returns `OK` or `nil` when combined with `GET`. Check the exact reply semantics for the option combination and Redis version your application runs.

If the key currently holds a non-String type, `SET ... GET` can return a `WRONGTYPE` error because it needs to retrieve the **old String value**; this differs from a plain `SET`, which can overwrite a Hash with a String.

## 9. SET with EX, PX, EXAT, PXAT, and KEEPTTL

For expiring Strings, applications should attach the TTL directly in the write command rather than splitting `SET` and `EXPIRE` into two commands whenever business rules require the key to always have a TTL.

| Option | Example | Meaning |
| --- | --- | --- |
| `EX 60` | `SET cache:42 v EX 60` | Expires after 60 seconds |
| `PX 1500` | `SET cache:42 v PX 1500` | Expires after 1,500 milliseconds |
| `EXAT 1893456000` | `SET campaign:42 v EXAT 1893456000` | Expires at 00:00:00 UTC on 2030-01-01 |
| `PXAT 1893456000000` | `SET campaign:42 v PXAT 1893456000000` | Same timestamp, in milliseconds |
| `KEEPTTL` | `SET session:42 v2 KEEPTTL` | Preserves the existing deadline if the key exists |

Combining conditions and TTLs:

```redis
# Create if absent; maximum lifetime of 10 minutes
SET cache:product:42 "{json}" NX EX 600

# Update only if the key exists, preserving the old expiration
SET cache:product:42 "{new-json}" XX KEEPTTL

# Update only if the key exists and set a new TTL
SET cache:product:42 "{new-json}" XX PX 30000
```

Do not use `EX` together with `KEEPTTL` in a single `SET`, as they are mutually exclusive. `EX`/`PX` specify **relative** durations; `EXAT`/`PXAT` specify **absolute** timestamps measured from the Unix epoch. Using the wrong timestamp unit can cause a key to expire immediately or persist far longer than intended.

Inspection commands:

```redis
TTL cache:product:42
PTTL cache:product:42
EXISTS cache:product:42
```

`TTL` returns remaining time in seconds and `PTTL` in milliseconds; `-1` indicates the key exists without an expiration, and `-2` indicates the key does not exist. Because time elapses between commands, tests should not assert an exact fixed TTL value.

## 10. Atomicity and Race Conditions

Redis executes a single `SET` command with `NX`/`XX` without allowing other commands to interleave between **the check and the write**. However, if the application splits an operation into multiple commands, contention can occur between them.

### 10.1. Wrong: Calling GET Then Deciding to SET on the Client

Suppose two workers both attempt to create a key:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant Redis as Redis
    participant B as Worker B
    A->>Redis: GET job:42:owner
    Redis-->>A: nil
    B->>Redis: GET job:42:owner
    Redis-->>B: nil
    A->>Redis: SET job:42:owner A
    Redis-->>A: OK
    B->>Redis: SET job:42:owner B
    Redis-->>B: OK
    Note over A,B: Worker B overwrote Worker A
```

Both observe the key missing, and the final result becomes `B`. Replacing this with `SET job:42:owner A NX` and `SET job:42:owner B NX` ensures only one command can create the key on a sequentially executing Redis primary.

**However**, the atomicity of `NX` is not equivalent to guaranteeing zero write loss across network errors, crashes, or failovers under every persistence/replication configuration. When resource ownership carries critical consequences, evaluate failure modes, timeouts, fencing tokens, and the authoritative transactional system.

### 10.2. XX Checks Existence, Not Value Compare-and-Set

Suppose a profile currently has version `v1`. Two clients both read `v1`, and each executes `SET profile:42 v2 XX`. Both commands can succeed because the key continues to exist. Redis has no way of knowing the second client wanted to avoid overwriting the first client's update.

If you need "write only if the current value is still `v1`," use an appropriate mechanism:

- **`WATCH` + `MULTI`/`EXEC`:** optimistic locking; the transaction aborts if the watched key is modified between `WATCH` and `EXEC`. The client must read, check the condition, attempt `EXEC`, and handle retries.
- **Lua script or Redis Function:** performs the value check and update inside an atomic execution block, keeping the script short and operating only on appropriate keys.
- **Authoritative database with transactions/version columns:** necessary if business decisions require strong durable constraints or span multiple entities.

Example compare-and-set logic in Lua for **one String key**:

```lua
-- KEYS[1]: key to update
-- ARGV[1]: expected old value
-- ARGV[2]: new value
local oldValue = redis.call('GET', KEYS[1])
if oldValue == false or oldValue ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 1
```

The script returns `1` when updated and `0` when the key does not exist or the value does not match. It preserves the existing TTL upon a successful update. This is a learning example illustrating **check-and-write within the same execution scope**, not a complete distributed compare-and-swap system. On Redis Cluster, keys in the script must satisfy hash slot constraints and be declared via `KEYS`.

## 11. Counters: Why GET Then SET Cannot Replace INCR

Redis Strings are also used to store integers as text:

```redis
SET stats:page:17 0
INCR stats:page:17
GET stats:page:17
```

`INCR` reads, increments, and writes back the result **in one command**, so two clients incrementing the same key will not lose an increment as happens in a split read–write pattern.

By contrast, the following logic breaks under concurrent requests:

```text
GET stats:page:17        -> 10
Application adds 1       -> 11
SET stats:page:17 11     -> write
```

If both clients read `10` and both write `11`, the total increase is only 1 instead of 2. `SET ... XX` still fails to solve this because it does not verify the **previous value**. When incrementing or decrementing a number, use `INCR`/`INCRBY`/`DECR`/`DECRBY` and handle TTL requirements separately.

`INCR` does not automatically set an expiration. If you need a "windowed counter," design timestamps, bucketed keys, or an appropriate atomic operation to ensure the TTL is applied reliably when a new key is created.

## 12. Java / Spring Data Redis: Conditional Writes and Checking Replies

Java applications typically use Lettuce, Jedis, or Spring Data Redis rather than speaking raw RESP over sockets. Example using Spring Data Redis `StringRedisTemplate`:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisStringService {
    private final StringRedisTemplate redis;

    public RedisStringService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean createOnce(String requestId) {
        Boolean created = redis.opsForValue().setIfAbsent(
            "dedup:request:" + requestId,
            "processing",
            Duration.ofMinutes(10)
        );
        return Boolean.TRUE.equals(created);
    }

    public String readStatus(String requestId) {
        return redis.opsForValue().get("dedup:request:" + requestId);
    }

    public boolean refreshExistingSession(String sessionId, String payload) {
        Boolean updated = redis.opsForValue().setIfPresent(
            "session:" + sessionId,
            payload,
            Duration.ofMinutes(30)
        );
        return Boolean.TRUE.equals(updated);
    }
}
```

Here:

- `setIfAbsent(..., Duration)` expresses `SET ... NX EX/PX ...`: creates only if missing and assigns the TTL immediately.
- `setIfPresent(..., Duration)` expresses `SET ... XX EX/PX ...`: updates only an existing key and **resets the TTL** to `Duration`.
- `get` reads the value and returns `null` when the key does not exist; with JSON/binary serializers, the return type depends on the template/codec.
- Using `Boolean.TRUE.equals(...)` safely distinguishes success from failure; in some Spring Data Redis transactional or pipelined contexts, operations may return `null` directly instead of an immediate Boolean.

**Security:** do not concatenate an unvalidated `requestId` directly into sensitive namespaces; enforce length and character restrictions, avoid key collisions, and do not log secret tokens. TTL only controls the Redis key's lifetime and does not replace application-level authentication and authorization.

### 12.1. Why Prefer Single-Command APIs?

Avoid writing code like this when the requirement is "the marker must be created with a TTL":

```java
// UNSAFE if the process crashes between the two commands.
redis.opsForValue().set("dedup:request:42", "processing");
redis.expire("dedup:request:42", Duration.ofMinutes(10));
```

If the process stops after `set` but before `expire`, the key remains without a TTL. Replace it with `setIfAbsent(key, value, Duration)` or an appropriate single-command operation. At the same time, do not infer from that command alone that an external transaction executed exactly once.

## 13. Verifying with redis-cli in a Lab Environment

The following commands use keys prefixed with `lab:strings:` and are intended for a dedicated test instance. Do not use production keys or pass real tokens/credentials on the command line.

### Experiment A — Overwriting a String and Distinguishing `nil`

```bash
redis-cli DEL lab:strings:name lab:strings:empty
redis-cli GET lab:strings:name
redis-cli SET lab:strings:empty ""
redis-cli GET lab:strings:empty
redis-cli EXISTS lab:strings:empty
redis-cli SET lab:strings:name "Lan"
redis-cli GET lab:strings:name
redis-cli TYPE lab:strings:name
```

Prediction: a missing key returns nil; an empty String key still has `EXISTS` equal to 1; the `name` key has type `string`.

### Experiment B — NX and XX

```bash
redis-cli DEL lab:strings:owner
redis-cli SET lab:strings:owner "A" NX
redis-cli SET lab:strings:owner "B" NX
redis-cli GET lab:strings:owner
redis-cli SET lab:strings:owner "C" XX
redis-cli GET lab:strings:owner
```

Prediction: the first `NX` creates `A`, the second leaves `A` unchanged, and `XX` then changes it to `C`.

### Experiment C — TTL Under Conditional Writes

```bash
redis-cli SET lab:strings:session "v1" EX 60
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v2" NX EX 60
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v3" XX KEEPTTL
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v4" XX
redis-cli TTL lab:strings:session
```

Explain why a failed `NX` does not refresh the TTL; a successful `XX KEEPTTL` preserves the deadline; and `XX` without an expiration option removes the TTL, resulting in `TTL = -1`.

### Experiment D — `SET GET` Returning the Previous Value

```bash
redis-cli SET lab:strings:mode "draft"
redis-cli SET lab:strings:mode "published" GET
redis-cli GET lab:strings:mode
```

Prediction: `SET ... GET` returns `draft`; the subsequent `GET` returns `published`. Do not type `GET` twice inside `SET` just because you see both the `GET` command name and the `GET` option.

### Additional Observation Commands

```bash
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli MEMORY USAGE lab:strings:session
redis-cli TTL lab:strings:session
redis-cli PTTL lab:strings:session
```

`INFO commandstats` shows per-command statistics and `SLOWLOG` helps spot slow commands on the server; neither replaces end-to-end latency measurement in the Java client. Whether `MEMORY USAGE` increases or decreases depends on the value, overhead, and how Redis encodes/allocates memory.

## 14. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Writing `GET` then `SET` to create a unique key | Two clients can both see the key absent and overwrite each other | Use `SET ... NX` |
| Thinking `XX` checks the previous value | Concurrent updates can silently overwrite each other | Use `WATCH`/transactions, Lua, or proper versioning |
| Calling `SET` on a key holding a Hash | Replaces the entire Hash with a String | Design clear namespaces and check `TYPE` when needed |
| Confusing `GET key` with `SET key value GET` | Misreading old vs. new values | Distinguish the `GET` command from the `GET` option |
| Treating every Null Reply from `SET ... GET` as a failed write | Mishandling successful creation of a new key | Check the semantics of the combined options |
| Rewriting a cache key with `SET` and no TTL | Accidentally removes the key's TTL | Specify a new `EX/PX` or `KEEPTTL` |
| Writing an `NX` token without an expiration | Key can block retries indefinitely | Choose an appropriate TTL and handle stuck states |
| Assuming `SET NX EX` guarantees payment exactly-once | Redis crash/failover or marker expiration causes reprocessing | Use durable idempotency in the transactional source |
| Calling `GET` repeatedly to extend a session | `GET` does not refresh TTL | Design sliding TTL with supported commands |
| Using `GET` then `SET` to increment a counter | Lost increments under concurrency | Use `INCR`/`INCRBY` |
| Storing multi-MB values while only thinking of O(1) | High network, copy, and decoding latency | Bound value sizes and measure end-to-end |

## 15. Questions and Practice Exercises

**Exercise 1 — State Table.** Starting from a nonexistent key, predict the reply and value after each command:

```redis
SET lab:exercise:k "A" NX
SET lab:exercise:k "B" NX
SET lab:exercise:k "C" XX
GET lab:exercise:k
```

**Exercise 2 — TTL.** A key currently has a TTL of 50 seconds. After `SET k "new" XX`, what is `TTL k`? How does the answer change if you use `XX KEEPTTL` or `XX EX 120`?

**Exercise 3 — System Design.** An API receives payment requests with a `requestId`. Propose a way to use `SET ... NX EX` to block close-together retries, and explain why an idempotency key / unique constraint is still required in the primary transactional database.

**Exercise 4 — Concurrency.** Two clients both want to transition status `pending` to `approved` only if the status is still `pending`. Why is `SET state approved XX` insufficient? Outline a workflow using `WATCH`/`MULTI`/`EXEC` or Lua to verify the value before writing.

**Exercise 5 — Java Client.** Write a method accepting `sessionId`, `payload`, and `Duration` that updates the session only if the key still exists and resets the TTL. Contrast those semantics with updating while preserving the original deadline.

**Key takeaway:** `GET` reads a String, `SET` creates or overwrites a String; `NX` requires the key not to exist, `XX` requires the key to exist, and the `GET` option inside `SET` returns the previous value. The condition check and write of **a single `SET` command** are atomic, but `NX`/`XX` do not compare old values, do not turn Redis into a durable transactional store, and do not replace failure/failover handling. Always verify TTL semantics, reply values, Redis version behavior, and concurrent access edge cases before adopting a command pattern in production Java services.
