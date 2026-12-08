# `GETDEL`, `GETEX`, and Updating Lifecycle on Read

## 1. Why Do Some Read Operations Modify Data at the Same Time?

In Redis, the **String** type stores a binary-safe value associated with a key name; the value can represent text, application-serialized JSON, an access token, or an integer used for a counter. `GET` and `SET` address basic reads and writes. However, many caching and temporary-state problems also require modifying the key's **lifecycle** at the exact moment it is read.

Two common scenarios:

- A code may be redeemed **only once**. The application needs to read the value and delete the key so two concurrent requests cannot both receive the same value.
- A session should expire after **30 minutes of inactivity**. On each valid access, the application wants to read the value and reset its expiration lifetime in a single Redis operation.

Redis provides two String commands for these scenarios:

- **`GETDEL key`**: retrieves the current String value and deletes the key in **one atomic command**.
- **`GETEX key [options]`**: retrieves the current String value and optionally updates or removes that key's expiration in **one atomic command**.

Both were introduced in **Redis 6.2.0**. They are valuable for caches, tokens, sessions, and Java workflows, though you must keep in mind that "atomic inside Redis" is not synonymous with "exactly-once business completion."

After this lesson, learners will be able to read and explain `GETDEL` and `GETEX` syntax, compare them with `GET` and `GET`–`DEL`/`EXPIRE` sequences, design TTLs per business requirements, recognize errors, and verify behavior using `redis-cli` or a Java client.

## 2. Reviewing the Lifecycle of a String Key

A key in Redis can have **no expiration** or a defined expiration deadline. Once that deadline passes, Redis treats the key as expired; it may be removed upon access (*passive expiration*) or by periodic background sweeps (*active expiration*). Consequently, a read after the expiration time will never return the stale value, even if physical memory reclamation happens slightly later.

Foundational commands:

| Command | Effect | Lifecycle Impact |
| --- | --- | --- |
| `GET key` | Reads the current String value. | Neither deletes nor extends TTL. |
| `SET key value` | Sets a String value. | Usually clears prior TTL on overwrite unless a TTL option is passed. |
| `SET key value EX 60` | Writes value and sets 60-second TTL. | Establishes expiration at write time. |
| `EXPIRE key 60` | Resets TTL to 60 seconds if key exists. | Updates expiration without returning the String value. |
| `TTL key` / `PTTL key` | Queries remaining lifetime. | Reads TTL without extending; resolution in seconds/milliseconds. |
| `PERSIST key` | Removes the expiration. | Key becomes non-expiring if it still exists. |
| `DEL key` | Deletes the key. | Returns count of deleted keys, not the prior value. |
| **`GETDEL key`** | Reads value and deletes key. | Ends lifecycle when command succeeds on an active String key. |
| **`GETEX key EX 60`** | Reads value and resets TTL. | Can extend **or shorten** remaining lifetime. |

Checking TTL:

```redis
SET lab:lifecycle "active" EX 60
TTL lab:lifecycle
PTTL lab:lifecycle
```

Shortly after writing, `TTL` returns around 60 and `PTTL` around 60,000. Note two special values:

- **`-1`**: the key exists but **has no TTL**.
- **`-2`**: the key **does not exist** (never created, deleted, or already expired).

Expiration counts down in real time. A check run separately is not an atomic measurement together with an earlier `GETDEL`/`GETEX` call.

## 3. `GETDEL`: Read Once and Delete Immediately

### Syntax and Result

```redis
GETDEL key
```

`GETDEL` takes one argument: the key name. If the key exists and holds a String, Redis returns the current value and deletes the key within the same command execution. If the key does not exist or has expired, the result is `nil` (decoded as `null` by most Java clients). If the key holds a non-String type such as a Hash or List, Redis returns a **`WRONGTYPE`** error instead of reading and deleting that type.

Example in a test environment:

```redis
SET lab:ticket:001 "admit-001" EX 120
TTL lab:ticket:001
GETDEL lab:ticket:001
GET lab:ticket:001
TTL lab:ticket:001
GETDEL lab:ticket:001
```

Typical output:

```text
SET                  -> OK
TTL                  -> remaining seconds, close to 120
First GETDEL         -> "admit-001"
Subsequent GET       -> (nil)
Subsequent TTL       -> -2
Second GETDEL        -> (nil)
```

If the key's TTL already expired before `GETDEL` executes, the command returns `nil` and does not serve the expired value. When `GETDEL` succeeds, the TTL also disappears because **the entire key has been deleted**.

### Why Not Replace It with `GET` Followed by `DEL`?

Consider two requests A and B targeting `ticket:001`. When an app combines two separate commands:

```text
Time          Request A                 Request B
---------------------------------------------------------
t1            GET ticket:001 -> "T"
t2                                      GET ticket:001 -> "T"
t3            DEL ticket:001 -> 1
t4                                      DEL ticket:001 -> 0
```

Both A and B already received `"T"`; B's `DEL` returning `0` cannot revoke the value already exposed by `GET`. If both requests start processing business logic before checking `DEL`'s result, a single-use code can be redeemed twice.

With a String key and `GETDEL`, Redis executes each command as a single isolated operation:

```text
Time          Request A                 Request B
---------------------------------------------------------
t1            GETDEL ticket:001 -> "T"
t2                                      GETDEL ticket:001 -> nil
```

If B executes before A, B receives the value and A receives `nil`; **no two `GETDEL` calls can claim the same value version** unless another operation recreates the key in between. This acts like an atomic single-claim *pop* within Redis.

This is **command atomicity on a single server/primary**, not a guarantee that the request completes downstream business work before deletion. Once the application receives `GETDEL`'s result, it could still crash before finishing subsequent steps.

### Appropriate vs. Inappropriate Use Cases

| Scenario | Suitable? | Reason |
| --- | --- | --- |
| Single-use access token, given exact token key | Usually suitable. | One request claims the value; later requests see nothing. |
| Reading a one-time config value and discarding immediately | Potentially suitable. | Value is intended to be consumed once per app rules. |
| Cache read multiple times | Unsuitable to replace `GET`. | First read destroys the cache and causes misses afterward. |
| Job queue needing retries, acks, and zero lost work | Usually unsuitable. | Value is deleted before external work is confirmed; consider Streams/queues with acks. |
| Operations on Hash, List, Set | Unsuitable. | `GETDEL` only supports String values. |

## 4. `GETEX`: Read and Decide TTL in the Same Command

### Full Syntax

```redis
GETEX key [EX seconds | PX milliseconds | EXAT unix-time-seconds | PXAT unix-time-milliseconds | PERSIST]
```

Options are mutually exclusive; specify **at most one**:

| Syntax | Effect on Key Expiration If Key Exists | Example Use Case |
| --- | --- | --- |
| `GETEX key` | Returns value only; leaves existing TTL unchanged. | Reading via `GETEX` syntax without actively updating expiration. |
| `GETEX key EX 1800` | Sets expiration to 1,800 seconds **from command execution time**. | Extending a session 30 minutes on valid activity. |
| `GETEX key PX 2500` | Sets expiration to 2,500 milliseconds from execution time. | Keeping a cache warm for 2.5 more seconds on read. |
| `GETEX key EXAT 1893456000` | Sets expiration at Unix timestamp in **seconds**. | Absolute end time for temporary data. |
| `GETEX key PXAT 1893456000000` | Sets expiration at Unix timestamp in **milliseconds**. | Absolute expiration with millisecond precision. |
| `GETEX key PERSIST` | Removes existing TTL; key becomes non-expiring. | Promoting temporary data to retained until explicit deletion. |

The two epoch timestamps in the table illustrate future points in time, not recommended production lifetimes. For `EX`/`PX`, durations must be valid positive integers. For `EXAT`/`PXAT`, supplying a timestamp in the past can expire the key immediately after the command; never pass past timestamps when intending to extend lifetime.

`GETEX` returns the same String value format as `GET`. If the key does not exist or has expired, it returns `nil`; `GETEX` never creates a new key. On keys holding a non-String type, Redis returns **`WRONGTYPE`**.

### Example: Sliding TTL for Sessions

```redis
SET lab:session:42 "user=42" EX 30
TTL lab:session:42
GETEX lab:session:42 EX 120
TTL lab:session:42
```

Assuming `GETEX` runs while the session is still valid:

- It returns `"user=42"`.
- TTL updates to nearly **120 seconds from the read time**, rather than adding 120 seconds onto the remaining TTL.
- If the previous TTL had 300 seconds left, `GETEX ... EX 120` actually **shortens** the remaining TTL to 120 seconds. Therefore, "updating TTL on read" does not always mean "extending."

Example reading a key and making it persistent:

```redis
SET lab:profile:42 "draft" EX 60
GETEX lab:profile:42 PERSIST
TTL lab:profile:42
```

When the key exists, `GETEX ... PERSIST` returns `"draft"`, and `TTL` then returns `-1`. This is a major lifecycle shift: the key will no longer auto-expire, so define a cleanup mechanism explicitly.

If you only want to read while keeping the existing TTL, plain `GET` is simpler. Even though `GETEX key` with no options does not alter expiration, **`GETEX` is classified by Redis as a write command** because it can modify TTL metadata; ACL permissions and read-replica routing must account for that classification.

### `GETEX` vs. `GET` Followed by `EXPIRE`

The sequence:

```redis
GET session:42
EXPIRE session:42 1800
```

consists of two independent commands. In between them, another request could delete, replace, or update the key; `EXPIRE` would then apply to a **different** version of the data than the one just read. `GETEX session:42 EX 1800` returns the value and updates the TTL of that exact key **within a single atomic operation**, closing the race window between the two commands.

```text
GET + EXPIRE:
 A: GET(session) -> old value
 B: DEL(session)
 B: SET(session, new value)
 A: EXPIRE(session, 1800)  <-- accidentally sets TTL on the new value

GETEX:
 A: GETEX(session, EX 1800) -> reads and sets TTL together
 B: can only execute before or after A's entire command
```

`GETEX` does not solve every concurrency problem: if business logic must inspect a state or version inside the value before extending TTL, you still need an appropriate conditional construct such as a Lua script or a `WATCH` transaction. Also restrict session renewal to properly authenticated requests.

## 5. Reading Values, Updating TTL, and Enforcing Absolute Deadlines

### Sliding Expiration and Absolute Expiration

**Sliding expiration:** the deadline extends after each valid activity. For example, a login stays active for 30 minutes from the last activity. Using `GETEX ... EX 1800`, each valid read resets the 30-minute timer.

**Absolute expiration:** a fixed end timestamp—for instance, a code must not remain valid past 12:00 today regardless of how often it is read. Using `GETEX ... EX 1800` unconditionally could push expiration past that limit.

A session policy enforcing both limits computes:

```text
New expiration time = min(
    current time + idle_timeout,
    absolute_deadline
)
```

Diagram:

```text
t0: login                           absolute_deadline
|-----------------------------------------------|
        ^          ^                ^
        |          |                |
     activity   activity       still active
      -> extends idle, but never past absolute_deadline
```

If the absolute deadline is stored inside the String payload, the app may need to compute it beforehand and coordinate via an atomic check-and-update (such as a properly designed Lua script or transaction) to prevent concurrent payload changes. If the deadline is managed independently and verified, `GETEX ... EXAT <deadline>` or `PXAT` sets that exact boundary, though **business policy** must still validate session status.

For cache entries whose underlying data does not change on read, continually extending TTL can keep stale data alive longer than acceptable. Distinguish TTL anchored to *write/update time* from TTL anchored to *last access time*.

### Missing Keys and Keys Expiring Right Before Read

Try:

```redis
SET lab:brief "hello" PX 1500
```

After more than 1.5 seconds of real time:

```redis
GETEX lab:brief EX 60
TTL lab:brief
```

The expected results are `nil` and `-2`: `GETEX` cannot "revive" an already-expired entry by supplying a new TTL. To obtain a new value, the application must create/write the key using a write command.

## 6. Quick Selection Table

| Requirement | Suitable Command | Why |
| --- | --- | --- |
| Read value only, leave TTL untouched | `GET key` | Modifies neither data nor expiration metadata. |
| Read value once and remove the key | `GETDEL key` | Value retrieval and deletion occur in one command. |
| Read and reset relative lifetime | `GETEX key EX seconds` / `PX milliseconds` | Atomic read and TTL update. |
| Read and set an absolute deadline | `GETEX key EXAT epoch` / `PXAT epochMs` | Expiration specified as a Unix timestamp. |
| Read and strip existing TTL | `GETEX key PERSIST` | Value remains; key becomes non-expiring. |
| Update TTL without returning the value | `EXPIRE`, `PEXPIRE`, `EXPIREAT`, `PEXPIREAT` | Avoids sending String payload back to the client. |
| Overwrite String and set TTL in one command | `SET key value EX seconds` / `PX milliseconds` | Avoids gap between creating value and setting TTL. |
| Replace String and receive the prior value | `SET key value GET` | This **writes a new value**, unlike `GETEX` and `GETDEL`. |

Note that `GETDEL` and `GETEX` **work only on the String type**, even when that String holds a number used alongside counter commands `INCR`/`DECR`. Updating a number via `INCR` on a key with a TTL preserves the existing TTL; if using `GETEX` to read a counter and reset its TTL, make sure resetting expiration matches your counting model.

## 7. Example with Counters and Time Windows

Suppose an application counts API calls within a 60-second window. A simple sketch:

```redis
SET lab:rate:api:42 0 EX 60 NX
INCR lab:rate:api:42
TTL lab:rate:api:42
```

`SET ... NX` initializes only if absent. `INCR` increments the value and preserves the existing TTL. Note this is **illustrative**: two separate initialize and increment commands do not form an atomic business operation, and production rate limiters must handle concurrency, mid-sequence failures, and window semantics properly.

If instead you run:

```redis
GETEX lab:rate:api:42 EX 60
```

every read restarts the 60-second timer. That turns the counter from a fixed window anchored at creation into an inactivity timeout from the last read. If the intent is **counting calls in a fixed window**, that is an unintended mutation. Conversely, for an inactivity-based session, extending on read may be the exact goal.

Never use `GETDEL` to "peek" at an active counter: it **deletes the counter**, causing the next increment to start over and break rate-limiting invariants.

## 8. Java Example with Lettuce

In Java applications connecting to standalone Redis, Lettuce provides synchronous APIs for `GETDEL` and `GETEX` in versions supporting Redis 6.2. This example is for test Redis only; real projects must configure authentication, TLS, and connection management appropriately.

```java
import io.lettuce.core.GetExArgs;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class ReadLifecycleExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            var redis = conn.sync();

            // Use a test token, never a real auth secret.
            redis.setex("lab:once:42", 120, "sample-secret");
            String first = redis.getdel("lab:once:42");
            String second = redis.getdel("lab:once:42");
            System.out.println("first=" + first + ", second=" + second);

            // Read session and update TTL to 1800 seconds.
            redis.setex("lab:session:42", 60, "user=42");
            String session = redis.getex(
                    "lab:session:42",
                    GetExArgs.Builder.ex(1800)
            );
            Long remainingSeconds = redis.ttl("lab:session:42");
            System.out.println("session=" + session
                    + ", ttl=" + remainingSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

Typical output: the first `getdel` returns `"sample-secret"`, the second returns `null`; `getex` returns `"user=42"` and `ttl` afterward is roughly 1,800 seconds. Application code must handle `null` explicitly: the token may never have existed, may have expired, or may already have been consumed by a competing request.

**Caution on network errors and retries:** if `GETDEL` executed on Redis and the reply was lost in transit, the client may perceive a failure; retrying the same command returns `nil` even though the first request already claimed and deleted the value. For critical business workflows, design state tracking and idempotency at the appropriate layer rather than assuming retries are harmless. With `GETEX`, a retry can push the TTL deadline later because each successful execution resets the relative timer.

### Using with Redis Cluster

Both `GETDEL` and `GETEX` operate on **one key**, so a Cluster client routes them directly to the primary owning that key's hash slot. Use a Cluster-capable client and a server version supporting both commands. Unlike `MGET`, they do not encounter multi-key `CROSSSLOT` errors, though a single command never provides atomicity across external databases or other services.

Read-only connections to replicas or ACL accounts granted only `@read` may reject `GETDEL`/`GETEX` because both are categorized as write commands even though they return values like `GET`. Route them to the primary and grant least-privilege permissions accordingly.

## 9. Atomicity, Durability, and Access Control

### Atomicity Does Not Mean End-to-End Exactly-Once Processing

Redis executes each `GETDEL` or `GETEX` command as a single unit on the server. However, a business flow often spans multiple steps:

```text
GETDEL token:key   -> retrieves token and deletes it from Redis
       |
       +--> validate business rules
       |
       +--> write record to primary database
       |
       +--> send notification
```

If the application process crashes midway, Redis has already deleted the token while the primary database may not have committed the record. Replication, AOF, and persistence settings also determine whether the deletion survives server crashes or failovers. For workloads requiring processing confirmation, retries, or reconciliation, use a queue/stream with explicit status and acknowledgements—such as Redis Streams or a durable message broker—rather than treating `GETDEL` as a work queue.

### Security for One-Time Tokens

For sensitive tokens, never write raw values to logs, and consider deriving key names from a hash of the token rather than embedding secrets directly in key names. Having `GETDEL` destroy the value immediately does not replace authentication, brute-force resistance, rate limiting, TLS, or access control. In particular, if you look up and delete a key by account before verifying the user entered the right code, an attacker could burn legitimate codes. Design the verification and consumption order safely.

### ACLs and Version Compatibility

Run verification commands in an environment with appropriate permissions:

```redis
INFO server
COMMAND INFO GETDEL GETEX
```

`COMMAND INFO` confirms whether the server registers these commands (provided your ACL allows inspection commands). Servers older than Redis 6.2 lack both commands. Some Redis-compatible engines or managed services may differ in command support; check the running server rather than relying solely on the Java client library version.

When upgrading is not possible, a properly designed and tested Lua script can perform atomic read-and-delete instead of `GETDEL`; never stitch `GET` + `DEL` on the client and treat them as equivalent. Illustrative script for a single String key:

```lua
local value = redis.call('GET', KEYS[1])
if value then
    redis.call('DEL', KEYS[1])
end
return value
```

Send scripts via `EVAL`/`EVALSHA`, passing the key through `KEYS[1]` per Redis conventions; this snippet does not replace testing, ACLs, or environment constraints. Where the server supports `GETDEL`, prefer the native command to reduce custom script maintenance.

## 10. Common Errors and Troubleshooting

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| `GETDEL` returns `nil` on first attempt. | Key was never created, expired, deleted, or claimed by another request. | Inspect creation path, TTL, concurrency, and safe business logs. |
| `GETDEL` returns `WRONGTYPE`. | Key does not hold a String. | Run `TYPE key` and align storage; do not call `GETDEL` on Hash/List. |
| `GETEX` keeps sessions alive too long. | Every read refreshes TTL with no absolute cap. | Refresh only on valid activity; enforce an absolute deadline if needed. |
| `GETEX ... EX 30` shrinks TTL from 120 to 30. | New duration replaces remaining TTL rather than adding to it. | Confirm policy before issuing the command. |
| `GETEX ... PERSIST` prevents key expiration. | TTL was explicitly removed. | Use only when retention is intended; verify `TTL = -1`. |
| `GETEX` returns `nil` after key expiration. | TTL elapsed; no value remains to extend. | Recreate/rewrite data when business logic allows. |
| Redis reports unknown command. | Server version is too old or service disables it. | Check `INFO server` and `COMMAND INFO`; upgrade or use an atomic alternative. |
| `NOPERM` or replica error. | Missing write permission or routed to a read-only replica. | Grant least-privilege write permission and route to primary. |
| After timeout, retrying `GETDEL` returns `nil`. | Initial command ran, but reply was lost. | Track state/idempotency; never treat retry `nil` as proof nothing ran. |
| After retrying `GETEX EX 60`, TTL is longer than expected. | Each successful execution resets the timer from its run time. | Avoid uncontrolled retries; use absolute deadlines when required. |

## 11. Step-by-Step Practice

Run these examples only on a test Redis instance with the `lab:` prefix to avoid touching live application keys.

### Exercise A — Read Once, Gone Forever

```redis
SET lab:redeem:7 "coupon-7" EX 120
GETDEL lab:redeem:7
GETDEL lab:redeem:7
EXISTS lab:redeem:7
```

**Explain:** What does the first `GETDEL` return? Why does the second return `nil`? If two clients run concurrently, what determines which client receives the value?

### Exercise B — Extending and Shortening TTL

```redis
SET lab:sliding:1 "active" EX 300
TTL lab:sliding:1
GETEX lab:sliding:1 EX 60
TTL lab:sliding:1
GETEX lab:sliding:1 EX 600
TTL lab:sliding:1
```

**Explain:** Why did TTL drop from ~300 to ~60 and then rise to ~600? Does `GETEX` add the new duration onto the remaining TTL?

### Exercise C — Removing Expiration and Testing Types

```redis
SET lab:draft:1 "draft" EX 90
GETEX lab:draft:1 PERSIST
TTL lab:draft:1
HSET lab:hash:1 field value
GETDEL lab:hash:1
GETEX lab:hash:1 EX 30
```

**Explain:** Why is `TTL lab:draft:1` equal to `-1`? Why could the last two commands not read the Hash? Did the type error delete the Hash?

### Exercise D — Checking a Session Renewal Policy

Design a session flow with a **30-minute idle timeout** and an **8-hour absolute timeout**. Specify which reads may call `GETEX`, what authentication checks precede renewal, and how to guarantee the absolute deadline is never exceeded. Explain what happens when a request arrives after the session has expired.

## 12. Self-Assessment Questions

1. How does `GETDEL` differ from `GET` followed by `DEL` under concurrency?
2. When two concurrent requests call `GETDEL` on a key with no intervening write, how many receive the old value?
3. How does `GETEX key` with no options differ from `GETEX key EX 60`?
4. How does `GETEX key EXAT 1893456000` differ from `GETEX key EX 1893456000`?
5. Why can `GETEX` be categorized as a write command even though it returns a value?
6. When `GETDEL` executes but its reply is lost, is retrying safe for an exactly-once business requirement?
7. Why can using `GETEX ... EX 60` on a fixed-window counter break the intended policy?
8. When should `PERSIST` be used, and what risk arises if it is applied to sessions or caches?
9. Why cannot `GETDEL` and `GETEX` be used directly on Hashes?
10. For a session with an absolute cap, what formula ensures TTL never exceeds the deadline?

## 13. Key Takeaways

**`GETDEL`** reads a String value and deletes the key in one command, fitting single-consumption data. **`GETEX`** reads a String value and optionally resets a relative TTL, an absolute TTL, or removes the TTL, fitting access-driven lifecycle updates. Both require Redis 6.2+, behave as write-classified commands, and require proper ACL permissions and primary routing.

When building Java services with Redis, explicitly choose among fixed write-time TTL, activity-refreshed sliding TTL, and absolute deadlines; guard concurrent access; handle `nil`/`null` and wrong-type errors; and design retry and business confirmation flows separately. An atomic command protects state **inside Redis**, without turning external multi-step workflows into atomic transactions.
