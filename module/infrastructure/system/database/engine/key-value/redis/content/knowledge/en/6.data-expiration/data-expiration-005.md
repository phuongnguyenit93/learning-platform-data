# NX, XX, GT, and LT Conditions When Setting Expiration

## 1. What Problem Does Conditional TTL Solve?

Redis is a key–value data store used for caches, login sessions, counters, queues, and many short-lived states. Across String, Hash, Set, Sorted Set, and Streams structures, Redis allows attaching an **expiration timestamp** to a key. Once that timestamp has passed, the key is no longer considered valid and Redis can remove it via passive or active expiration.

Setting a simple TTL with `EXPIRE key seconds` is easy to understand, but there are cases where an application **only wants to set a TTL if none exists**, **only wants to update an existing TTL**, **only wants to extend**, or **only wants to shorten**. Without conditions, a late-arriving command can accidentally override the key's lifecycle policy.

For example: two services process the same login session. Service A wants to extend active lifetime to 20 minutes; Service B receives a session-lock signal and wants to shorten the lifetime to 30 seconds. If both simply call unconditional `EXPIRE`, the outcome can depend on whichever command arrives last. Redis provides conditional options so applications can express exact expiration-update rules inside **one atomic command on the server**.

Core options:

| Option | Brief meaning | Question to answer |
|---|---|---|
| `NX` | Set expiration only if the key **has no expiration yet** | Does the key exist without a TTL? |
| `XX` | Set expiration only if the key **already has an expiration** | Does the key currently have an expiry? |
| `GT` | Set only if the new expiration is **later than** the current time | Does it genuinely extend the lifetime? |
| `LT` | Set only if the new expiration is **earlier than** the current time | Does it genuinely shorten the lifetime? |

**Common confusion:** `NX` on `EXPIRE` does **not** mean "only if the key does not exist". It means "only if the key **already exists and has no expiry**". This differs from `NX` on `SET`.

This lesson focuses on the semantics and usage of the four expiration conditions. Related topics such as atomicity, setting TTL at key creation, Java clients, replication, and Redis Cluster are covered where they directly affect condition choice.

## 2. TTL States You Need to Know Before Using NX, XX, GT, LT

In Redis, a key's expiration state falls into three cases:

~~~text
                 Key being looked up
                         |
                +--------+--------+
                |                 |
          Does not exist       Exists
                |                 |
             TTL = -2       +-----+-----+
                            |           |
                       Has expiry    No expiry
                            |           |
                        TTL >= 0     TTL = -1
~~~

Using commands:

~~~redis
EXISTS key
TTL key
PTTL key
~~~

- `EXISTS` indicates whether the key exists at check time.
- `TTL` returns remaining time in seconds.
- `PTTL` returns remaining time in milliseconds.
- `TTL`/`PTTL` returns `-1` if the key exists without an expiry.
- `TTL`/`PTTL` returns `-2` if the key does not exist.

When Redis stores a TTL, it fundamentally manages an **absolute expiration timestamp**, at millisecond resolution on modern versions. `EXPIRE key 60` means setting an expiration timestamp roughly 60 seconds after Redis executes the command, not running a separate timer in the application.

### Creating All Three States in redis-cli

The following examples are for a test Redis instance:

~~~redis
SET lab:expiry:persistent "A"
SET lab:expiry:volatile "B" EX 120

TTL lab:expiry:persistent
# (integer) -1

TTL lab:expiry:volatile
# Remaining seconds, close to 120

TTL lab:expiry:missing
# (integer) -2 if the key has not been created
~~~

Some TTL results change immediately as you run them because time passes. When millisecond-accurate comparisons are needed, use `PTTL` and avoid expecting the expiration to stay identical across two measurements.

## 3. Syntax and Version Support Scope

Starting in Redis **7.0**, common expiration commands support conditional options:

~~~text
EXPIRE key seconds [NX | XX | GT | LT]
PEXPIRE key milliseconds [NX | XX | GT | LT]
EXPIREAT key unix-time-seconds [NX | XX | GT | LT]
PEXPIREAT key unix-time-milliseconds [NX | XX | GT | LT]
~~~

Where:

- `EXPIRE` and `PEXPIRE` set a relative expiration from when the command is processed.
- `EXPIREAT` and `PEXPIREAT` set an absolute expiration timestamp as a Unix timestamp.
- `NX`, `XX`, `GT`, `LT` evaluate the condition against the **existing expiry state** before modifying it.
- The return value is typically `1` if the expiration was updated, or `0` if it was not applied because the key does not exist or did not meet the condition.

Examples:

~~~redis
EXPIRE lab:expiry:persistent 300 NX
PEXPIRE lab:expiry:volatile 120000 GT
~~~

On Redis versions prior to 7.0, these options are unavailable under this syntax. Verify the server version; if business logic truly requires conditional TTL updates on an older version, a Lua script can check and update on the server in a single execution.

### Valid Option Combinations

In Redis versions supporting these options, `NX` cannot be combined with `GT` or `LT`; `GT` and `LT` also oppose each other and cannot be used together. `XX` can be combined with `GT` or `LT` when you want to require that the key **already has an expiry** before comparing timestamps, for example:

~~~redis
EXPIRE key 300 XX GT
EXPIRE key 30 XX LT
~~~

Do not pass conflicting conditions simultaneously and expect Redis to pick one interpretation. Your Java library's syntax and support must also match the running Redis version.

## 4. NX: Set Expiration Only for Keys Without an Expiry

**`EXPIRE key seconds NX`** succeeds when the key **already exists and has no expiration time**. If the key already has a TTL, it preserves the old expiry. If the key does not exist, Redis does not create a new key.

~~~redis
SET lab:nx:profile "user-42"
TTL lab:nx:profile
# (integer) -1

EXPIRE lab:nx:profile 600 NX
# (integer) 1

TTL lab:nx:profile
# Close to 600

EXPIRE lab:nx:profile 60 NX
# (integer) 0

TTL lab:nx:profile
# Still near the previous expiration; not reset to 60
~~~

Testing with a non-existent key:

~~~redis
EXPIRE lab:nx:missing 600 NX
# (integer) 0

EXISTS lab:nx:missing
# (integer) 0
~~~

Use case: a key was initially created by another command, and the application wants to **attach a TTL once** without accidentally extending lifetime on subsequent operations.

### EXPIRE NX Differs from SET NX

| Command | What does "NX" check? | When to use? |
|---|---|---|
| `SET key value NX EX 60` | **Key does not exist yet** | Create a new key and set TTL atomically together |
| `EXPIRE key 60 NX` | **Key exists but has no expiry** | Attach a TTL to an existing key that has no expiration |

Example:

~~~redis
SET lab:nx:job "pending" NX EX 60
~~~

If the key does not exist yet, creating the value **and** setting the TTL is a single atomic command. For "create only if absent", a single `SET ... NX EX` command is better than a sequence of `EXISTS`, `SET`, `EXPIRE NX`.

**Do not use `EXPIRE NX` to guard key creation**: it does not make a prior value-creation command atomic with the TTL operation.

## 5. XX: Change Expiration Only If the Key Already Has an Expiry

**`EXPIRE key seconds XX`** succeeds when the key exists and **already has an expiration time**. This condition does not check whether the new expiration is longer or shorter; as long as the key has an expiry, the new expiration can extend or shorten it.

~~~redis
SET lab:xx:session "active" EX 300

EXPIRE lab:xx:session 600 XX
# (integer) 1
# Session now expires roughly 600 seconds from this call

EXPIRE lab:xx:session 30 XX
# (integer) 1
# Session shortened to roughly 30 seconds
~~~

With an existing key that has no TTL:

~~~redis
SET lab:xx:persistent "data"
TTL lab:xx:persistent
# (integer) -1

EXPIRE lab:xx:persistent 60 XX
# (integer) 0

TTL lab:xx:persistent
# (integer) -1
~~~

`XX` fits when an application only wants to update keys already in "expiring" mode, avoiding accidentally adding a TTL to data designed to exist indefinitely.

However, `XX` **does not guarantee extension-only updates**. Two processes both calling `EXPIRE ... XX` with different durations can still overwrite each other's expiration. If policy requires "extend only", combine with `GT` as appropriate.

## 6. GT: Accept Only a Later Expiration Timestamp

**`EXPIRE key seconds GT`** updates the expiry when the new expiration timestamp is **greater than** the current one. The goal is to prevent a command with a short duration from shortening a longer expiration that was already set.

~~~redis
SET lab:gt:cache "value" EX 60

EXPIRE lab:gt:cache 180 GT
# (integer) 1
# New expiration is later than the previous ~60-second expiration

EXPIRE lab:gt:cache 30 GT
# (integer) 0
# Not shortened to 30 seconds
~~~

### Special Case: Key Without an Expiry

Redis treats a key **without an expiration time** as having an **infinite** expiration when evaluating `GT` and `LT`:

~~~redis
SET lab:gt:persistent "value"
TTL lab:gt:persistent
# (integer) -1

EXPIRE lab:gt:persistent 600 GT
# (integer) 0

TTL lab:gt:persistent
# (integer) -1
~~~

Because a finite expiration cannot be **later than infinity**, `GT` cannot set a TTL for the first time on a key with no expiry. This is a common design mistake when code assumes "`GT` will set a TTL if the key has none yet".

If the intent is "extend only when the key already has an expiration", you can state it explicitly with `EXPIRE key seconds XX GT` on supported versions. `GT` alone already fails to update keys with infinite expiry; adding `XX` makes the policy clearer to readers.

### Comparing Absolute Timestamps, Not Just the Seconds Arguments

Example of two commands executed at different times:

~~~text
10:00:00   EXPIRE key 120  -> expires around 10:02:00
10:01:00   EXPIRE key 90 GT -> expires around 10:02:30; accepted
~~~

Even though `90` is smaller than `120`, the **new expiration timestamp** is still later because the second command ran one minute later. Therefore, never describe `GT` simply as "the new seconds value must be larger than the previous seconds value".

If business rules have an absolute deadline, using `EXPIREAT`/`PEXPIREAT` can make comparison rules clearer and avoid having each client compute remaining durations using its own clock.

## 7. LT: Accept Only an Earlier Expiration Timestamp

**`EXPIRE key seconds LT`** updates the expiry if the new expiration timestamp is **less than** the existing one. It is useful when reducing data retention, such as lowering the lifetime of a session showing signs of risk.

~~~redis
SET lab:lt:session "active" EX 600

EXPIRE lab:lt:session 60 LT
# (integer) 1
# Expiration shortened

EXPIRE lab:lt:session 300 LT
# (integer) 0
# Not extended back to 300 seconds
~~~

### LT on a Key Without an Expiry

Because a key with no expiry is treated as having **infinite** expiration, any finite expiration is **earlier**:

~~~redis
SET lab:lt:persistent "value"
TTL lab:lt:persistent
# (integer) -1

EXPIRE lab:lt:persistent 90 LT
# (integer) 1

TTL lab:lt:persistent
# Close to 90
~~~

This is an important difference from `XX`. If the business rule is **"only shorten the TTL of keys that already have an expiry; never turn long-lived data into expiring data"**, use:

~~~redis
EXPIRE lab:lt:persistent 30 XX LT
~~~

This command is only eligible when the key already has an expiry; thus after recreating the key via `SET` without a TTL, it will return `0`.

`LT` must also be evaluated by **expiration timestamp**, not simply "whether the new seconds argument is smaller than the previously passed seconds".

## 8. Outcome Matrix: Which Option Affects Which State?

Assume we want to set a valid **new finite expiration**. Typical cases:

| Key state before command | NX | XX | GT | LT |
|---|---:|---:|---:|---:|
| Does not exist | 0 | 0 | 0 | 0 |
| Exists, **no expiry** | 1 | 0 | 0 | 1 |
| Has expiry, new deadline **later** | 0 | 1 | 1 | 0 |
| Has expiry, new deadline **earlier** | 0 | 1 | 0 | 1 |
| Has expiry, new deadline **equal** to old | 0 | 1 | 0 | 0 |

`1` means Redis applies the expiry; `0` means it does not. The "equal" row mainly illustrates the strict comparison semantics of `GT` and `LT`. With relative `EXPIRE`, two commands called at different times cannot easily produce the exact same timestamp; `EXPIREAT` is better suited for testing this case.

Three rules to remember:

1. **NX/XX** check **whether an expiry exists**.
2. **GT/LT** compare the **new expiry timestamp against the old expiry timestamp**.
3. **No expiry is treated as infinite** for GT/LT; hence GT fails while LT can succeed on persistent keys.

### Short Decision Tree

~~~mermaid
flowchart TD
    A["Key exists?"] -->|No| X["No update: 0"]
    A -->|Yes| B{"Currently has expiry?"}
    B -->|No| C["NX: 1 • XX: 0 • GT: 0 • LT: 1"]
    B -->|Yes| D{"Compare new deadline vs old"}
    D -->|Later| E["GT: 1 • LT: 0"]
    D -->|Earlier| F["GT: 0 • LT: 1"]
    D -->|Equal| G["GT: 0 • LT: 0"]
    D --> H["XX: 1 • NX: 0"]
~~~

All outcomes in the diagram assume valid arguments, a Redis version supporting the options, and no interfering commands **within the single expiry command itself**. Between two independent checks, state can still change.

## 9. Repeatable Practice Testing Each Condition

Use separate keys and reset state at the beginning of each case so execution order does not unintentionally alter results.

### A. NX Sets TTL Only the First Time

~~~redis
DEL lab:rule:nx
SET lab:rule:nx "v"
EXPIRE lab:rule:nx 300 NX
# (integer) 1
EXPIRE lab:rule:nx 30 NX
# (integer) 0
TTL lab:rule:nx
# Remaining seconds near 300, not near 30
~~~

### B. XX Applies Only When an Expiry Already Exists

~~~redis
DEL lab:rule:xx
SET lab:rule:xx "v"
EXPIRE lab:rule:xx 300 XX
# (integer) 0
EXPIRE lab:rule:xx 120
# (integer) 1
EXPIRE lab:rule:xx 300 XX
# (integer) 1
~~~

### C. GT Only Extends

~~~redis
DEL lab:rule:gt
SET lab:rule:gt "v" EX 60
EXPIRE lab:rule:gt 300 GT
# (integer) 1
EXPIRE lab:rule:gt 10 GT
# (integer) 0
~~~

### D. LT Only Shortens

~~~redis
DEL lab:rule:lt
SET lab:rule:lt "v" EX 300
EXPIRE lab:rule:lt 60 LT
# (integer) 1
EXPIRE lab:rule:lt 180 LT
# (integer) 0
~~~

### E. Comparing Against Absolute Timestamps

A **future** Unix timestamp passed to `EXPIREAT`:

~~~text
EXPIREAT lab:rule:deadline <deadline-A>
EXPIREAT lab:rule:deadline <deadline-B> GT
EXPIREAT lab:rule:deadline <deadline-C> LT
~~~

Where:

- `deadline-B` must be later than `deadline-A` for `GT` to accept.
- `deadline-C` must be earlier than the current expiration at call time for `LT` to accept.
- Do not use sample timestamps that are already in the past, as Redis can delete the key immediately.

In automated tests, read time from a reliable source or use the server's `TIME` command as reference, then compute future deadlines. To verify two **equal** deadlines, pass the exact same future timestamp to `EXPIREAT`; both `GT` and `LT` must reject it.

## 10. Real-World Application: Session Extension Policy

A user session may be stored as a JSON String or Hash in Redis:

~~~redis
SET session:user:42 "active" EX 900
~~~

Suppose valid user activity is allowed to extend lifetime, but must never make the lifetime **shorter** due to a request using an older configuration. Once a TTL exists, you can use:

~~~redis
EXPIRE session:user:42 900 XX GT
~~~

If the current expiration is earlier than "900 seconds from now", Redis extends it; if the current expiration is later, Redis refuses to shorten it. The return value can be `0` when the existing expiration is preserved; **`0` is not necessarily an error**.

However, this policy **does not cap the session's absolute lifetime**. Each activity can keep extending it. For rules requiring "at most 24 hours from login", store an **absolute deadline** and refuse extensions beyond that deadline. You can compute the capped deadline server-side or implement atomic check-and-update logic in Lua/Redis Functions.

Additionally, an `EXPIRE ... GT` command does not verify user identity or session tokens. If a session has been locked for security reasons, renewal policy must not rely on TTL alone; the application must validate business conditions at the same time as updating.

### Revocation or Session Restriction Case

Suppose the security team wants to cut a session's lifetime from 15 minutes down to at most 30 seconds:

~~~redis
EXPIRE session:user:42 30 XX LT
~~~

`XX LT` only shortens when the key already has an expiry. Yet another request could still use `GT` and extend it again afterward. If the goal is **guaranteed revocation**, set a revoked state or delete the key via an appropriate business mechanism while preventing other requests from recreating or extending the session. Using `LT` alone is not a complete revocation mechanism.

## 11. Real-World Application: Caches, Fixed TTL, and Sliding TTL

Choose TTL rules based on the cache's objective:

| Pattern | Lifecycle expectation | How to set expiration |
|---|---|---|
| Fixed cache from creation | TTL does not extend on new reads | `SET key value EX seconds` on creation; avoid overwriting TTL |
| Activity-extended cache | Valid access/updates may extend | `EXPIRE ... GT`, or `XX GT` if key already has an expiry |
| Cache with maximum lifetime | Never exceed an absolute timestamp | Store deadline and cap updates, not just `GT` |
| Cache needing early refresh | New deadline must be earlier | `EXPIRE ... LT` or `XX LT` |
| Data needing TTL removal | Survives until actively deleted | `PERSIST key`, after checking permissions and business intent |

### Do Not Use GT/LT to Fix TTL Loss Caused by SET

~~~redis
SET cache:product:42 "{\"price\":15000}" EX 300
SET cache:product:42 "{\"price\":16000}"
TTL cache:product:42
# (integer) -1
EXPIRE cache:product:42 300 GT
# (integer) 0 because key with no expiry is treated as infinite
~~~

By default, an overwriting `SET` drops the previous expiry. To keep the old TTL on supported Redis versions, consider:

~~~redis
SET cache:product:42 "{\"price\":16000}" KEEPTTL
~~~

Or set a new expiration directly with `SET ... EX/PX` if that matches cache policy. `HSET`, `HINCRBY`, and in-place data-structure edits usually keep the existing expiry, whereas value-replacing commands have different semantics. Understand the write command in use before relying on `GT`/`LT`.

### One TTL for the Whole Key, Not Each Field

With a Hash storing a shopping cart:

~~~redis
HSET cart:user:42 sku:1 2 sku:2 3
EXPIRE cart:user:42 1800 NX
~~~

In this example, the expiry applies to the **entire Hash key**, not as separate TTLs on `sku:1` and `sku:2`. Set, Sorted Set, and Streams also share key-level lifecycles; retention policies inside a Stream (trim/delete entries) are separate from the TTL of the entire Stream.

## 12. Real-World Application: Rate Limiting and Setting TTL Only on Window Creation

A simple request counter using Redis:

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60 NX
~~~

The goal is to preserve the first expiration timestamp within a fixed window: subsequent requests increment the counter, while `EXPIRE ... NX` will not extend the existing expiration.

**Important boundary:** the two commands above are still **two separate commands**. If the process crashes after `INCR` but before `EXPIRE ... NX`, the key can be left without a TTL. `NX` makes **only the expiration command conditional**; it does not make the pair atomic.

When business logic requires updating the counter and expiry in one operation, you can run Lua on a Redis server:

~~~redis
EVAL "
local count = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), 'NX')
return count
" 1 rate:user:42 60
~~~

This script illustrates **Redis 7+**. Redis executes commands inside a Lua script consecutively without allowing other clients to interleave. On older versions, replace the conditional expiry step with logic compatible with your server version.

This script only demonstrates incrementing a counter and setting TTL once. A complete rate limiter also needs threshold checks, returning status to requests, burst handling, clock handling, and proper retry logic. With Redis Cluster, operations inside a script must obey slot constraints across accessed keys.

## 13. Atomicity: What Does Conditional EXPIRE Guarantee?

Each `EXPIRE key seconds NX/XX/GT/LT` command is evaluated and applied by Redis on the server as an **atomic unit**. If two clients concurrently update a key's expiry, Redis processes each command in actual server execution order; each command sees the state left by commands that ran before it.

Example:

~~~text
Initially: key has a TTL of ~30 seconds

Client A: EXPIRE key 120 GT
Client B: EXPIRE key 60 GT

If A runs first: A extends to 120; B cannot shorten it to 60.
If B runs first: B extends to 60; A extends further to 120.
~~~

Pure `GT` commands move the deadline only **later**, assuming no other actor overwrites/deletes the key. Likewise, `LT` moves the deadline only **earlier**. This helps when multiple Java instances update the same key concurrently.

However, TTL conditions **do not create multi-command transactions**. For example:

~~~text
Client A: GET session:user:42  -> "active"
Client B: DEL session:user:42
Client C: SET session:user:42 "revoked" EX 60
Client A: EXPIRE session:user:42 900 GT
~~~

Client A can end up updating the TTL of **a recreated key** after reading stale state. `GT` does not verify the value or owner of the key. If you need "extend only when the value is still a valid session with token X", place the value comparison and TTL update inside **one script or appropriate atomic operation**.

### Token-Checked Extension with Lua

~~~redis
EVAL "
local token = redis.call('GET', KEYS[1])
if token ~= ARGV[1] then
    return 0
end
return redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]), 'GT')
" 1 session:token:abc "expected-token" 900
~~~

This snippet assumes the key is a String and Redis 7+; in production, the token must come from reliable authentication logic. The script should also cap business deadlines and handle cases where the key expired or changed type. Lua does not automatically roll back changes executed before a runtime error; validate inputs before operations that could fail.

## 14. Distinguishing from EXISTS, SET NX, and PERSIST

Similar option names are a frequent source of confusion:

| Tool | Question / Action | Modifies value? |
|---|---|---|
| `EXISTS key` | Does the key exist right now? | No |
| `TTL key` / `PTTL key` | How much time remains, or does it have an expiry? | No |
| `EXPIRE key 60 NX` | Does the key exist **and lack an expiry** so we can set it initially? | Value unchanged; may set expiry |
| `EXPIRE key 60 XX` | Does the key already have an expiry to replace? | Value unchanged; may set expiry |
| `EXPIRE key 60 GT` | Is the new deadline later than the existing expiry? | Value unchanged; may set expiry |
| `EXPIRE key 60 LT` | Is the new deadline earlier than the existing expiry? | Value unchanged; may set expiry |
| `SET key value NX EX 60` | Can we create a **new key** with a TTL? | Yes, if absent |
| `PERSIST key` | Can we remove the expiry from a key that has one? | Keeps value, removes expiry |

Example using `PERSIST`:

~~~redis
SET lab:persist "v" EX 120
PERSIST lab:persist
# (integer) 1
TTL lab:persist
# (integer) -1

PERSIST lab:persist
# (integer) 0 because no expiry remains to remove
~~~

`PERSIST` is also a key lifecycle change. On important data, removing expiry can cause data to live longer than policy permits; do not put it into automatic TTL-recovery flows without understanding the business intent.

## 15. Returning 0 Is Not Enough to Know the Exact Reason

A command like:

~~~redis
EXPIRE cache:item:42 300 GT
# (integer) 0
~~~

has several valid causes:

- The key does not exist.
- The key exists without an expiry; Redis treats the current expiration as infinite.
- The key already has a deadline later than or equal to the new deadline.
- Another operation changed the key's state before this command was processed.

For `XX`, `0` can mean either the key does not exist **or** the key is persistent. For `NX`, `0` can mean the key already has an expiry **or** the key does not exist. `EXPIRE` does not return a detailed reason code.

To diagnose:

~~~redis
TYPE cache:item:42
EXISTS cache:item:42
PTTL cache:item:42
~~~

Note that these three inspection commands execute at **three different points in time**, so state can change between them when multiple clients modify the key. Do not use diagnostic readouts as a substitute for an atomic conditional step in critical update flows.

## 16. Absolute Deadlines with EXPIREAT and PEXPIREAT

When business rules say "session expires at exactly 23:59:59 UTC" or "never exceed campaign closing time", an absolute timestamp is often clearer than a relative TTL.

~~~redis
EXPIREAT key <unix-seconds> GT
PEXPIREAT key <unix-milliseconds> LT
~~~

Example:

~~~text
Campaign closes at deadline D.
  - Service recording new event wants to extend to E:
      EXPIREAT campaign:42 E GT
  - Admin wants to pull deadline back to D if earlier:
      EXPIREAT campaign:42 D LT
~~~

Like `EXPIRE`, `GT`/`LT` here compare **absolute expiration timestamps**. With absolute times, control Unix timestamps and time zones in the application layer: Redis accepts Unix time numbers, not local date-time strings, in command arguments.

### Watch Out for Timestamps in the Past

Setting an expiry to a past timestamp or a non-positive duration can cause Redis to delete the key immediately. This differs from letting a TTL count down to 0.

Therefore, before sending commands:

1. Verify the deadline is computed in the correct unit (**seconds or milliseconds**).
2. Verify the deadline is in the future if the goal is to keep the key until then.
3. Do not copy fixed sample timestamps from old documentation straight into live environments.
4. When business conditions are critical, bundle checks and updates in an atomic mechanism.

**GT/LT do not validate whether a deadline makes business sense.** Redis strictly compares timestamps according to the requested rule.

## 17. Java Clients: Expressing TTL Policy Clearly

A Java application can use Lettuce to interact with Redis. On Redis 7+, if your client library supports expiry options, prefer the library's native API to express `NX`/`XX`/`GT`/`LT`. Exact class/method names depend on the Lettuce version; check your project's actual dependency.

To illustrate sending a conditional TTL check without depending on version-specific builder names, you can execute a server-side Lua script:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class ConditionalExpiryDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:session";

            // Initialize a key with TTL for Redis 7+ testing.
            redis.setex(key, 60, "active");

            String script =
                "return redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), ARGV[2])";

            Long extended = redis.eval(
                script,
                ScriptOutputType.INTEGER,
                new String[] {key},
                "300", "GT"
            );

            System.out.println("Extended? " + (extended == 1L));
            System.out.println("Remaining seconds: " + redis.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example assumes a local lab Redis without authentication. In production, configure ACLs, TLS, standalone vs. Cluster mode, and client lifecycle management. With Redis Cluster, scripts may only touch keys satisfying cluster slot constraints.

**Important point:** Java code must not implement "read TTL, compare, then set TTL" as independent calls when multiple instances update the key:

~~~text
PTTL key
if requestedTtl > oldTtl:
    PEXPIRE key requestedTtl
~~~

Another client can change the TTL in between. Use `PEXPIRE key requestedTtl GT` (Redis 7+) or compatible Lua so Redis evaluates the condition and updates in a single step.

## 18. Configuration, System Behavior, and TTL Limits

### TTL Differs from Eviction

TTL expires keys based on time. **Eviction** can remove keys due to memory pressure according to `maxmemory-policy`, even before TTL expires. When a key vanishes, you cannot look only at `TTL -2` and conclude "it expired naturally".

### Deletion Timing and Keyspace Notifications

Redis can emit events about expired keys if keyspace notifications are enabled. However, `expired` events are emitted when Redis **deletes the expired key**, with no guarantee of firing at the exact millisecond the deadline arrives. Keyspace notifications rely on Pub/Sub, so offline subscribers miss events. Never rely on expiration events as the sole trigger for work that must not be lost.

### Persistence, Replication, and Failover

Expiry metadata is attached to Redis data and handled according to the configured persistence/replication mechanisms. However, `EXPIRE` returning `1` only confirms the server processed the command; it **does not** guarantee every replica has received the change or that data is fsynced to disk. After a crash/failover, state depends on replication lag and persistence settings.

### Redis Cluster and Single-Key Commands

Setting an expiry on a single key does not require grouping multiple slots; a Cluster client simply routes to the node owning the key's slot. If a Lua script coordinates expiry across multiple keys, it must respect multi-key/slot constraints. Using multiple logical databases to isolate TTLs per application is also incompatible with Redis Cluster, as Cluster only supports DB `0`.

### Business Policy Cannot Be Inferred from TTL Alone

TTL is useful for caches and time-bounded resources, but must not serve as the entire mechanism for authentication, token revocation, distributed locking, or reliable job scheduling. Those problems require permission checks, business state, idempotency, retries, synchronization with a primary data store, or dedicated schedulers.

## 19. Common Mistakes and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| `EXPIRE ... NX` returns `0` even though key exists | Key **already has an expiry** | Check `TTL`; to update an existing expiration, pick `XX`/`GT`/`LT` appropriately |
| `EXPIRE ... NX` fails to create the key | `EXPIRE`'s `NX` does not create keys | Use `SET ... NX EX` when creating a new key with a TTL |
| `EXPIRE ... GT` returns `0` on a persistent key | Lack of expiry is treated as infinite | Use `NX` or unconditional `EXPIRE` to set initial TTL if business rules allow |
| `EXPIRE ... LT` unexpectedly attaches TTL to long-lived data | Under `GT`/`LT`, infinite is greater than any finite limit | Use `XX LT` to shorten only keys that already have an expiry |
| `EXPIRE ... XX` can shorten an expiration | `XX` checks **presence of expiry**, not direction | Choose `XX GT` to allow extensions only |
| `EXPIRE ... GT` rejected even though new seconds > old seconds | Commands ran at different times; existing deadline may already be later | Compare expiration timestamps and call times; use `EXPIREAT` for absolute deadlines |
| Commands with NX/XX/GT/LT raise syntax error | Redis server older than 7.0 or incompatible client | Check `INFO server`, upgrade or use Lua |
| Cache key loses TTL after update | Plain `SET` clears old expiry by default | Use `SET ... EX` or `KEEPTTL` as appropriate |
| TTL set successfully yet key disappears early | Deleted by `DEL`, evicted, overwritten, restart/failover, or shortened by another client | Check app logs, `INFO stats`, persistence config, write/delete paths |
| Session key still extended after "revocation" | Another client can still run `GT` or recreate session | Use revoke status/tokens and atomic checks, not just shortening TTL |
| Reading TTL then resetting in Java still races | Two commands are not atomic together | Use `EXPIRE ... GT/LT` or a server-side script |

## 20. Applied Exercises and Self-Check Questions

### Exercise 1 — Fill in the Output

Assume Redis 7+, with no other clients modifying the test keys:

~~~redis
SET lab:quiz:a "a"
EXPIRE lab:quiz:a 100 GT
EXPIRE lab:quiz:a 100 LT
TTL lab:quiz:a
~~~

**Question:** What do the two `EXPIRE` commands return, and what is the final TTL?

**Answer:** `GT` returns `0` because the key has no expiry and is treated as infinite; `LT` returns `1` because a finite expiration is earlier than infinity. Final TTL is close to 100 seconds.

### Exercise 2 — Extend Only, Never Shorten

~~~redis
SET lab:quiz:b "b" EX 180
EXPIRE lab:quiz:b 60 GT
EXPIRE lab:quiz:b 300 GT
~~~

**Answer:** The 60-second command returns `0`; the 300-second command returns `1`. Outcomes follow deadlines at execution time; when run immediately as above, a 300-second deadline is certainly later than ~180 seconds.

### Exercise 3 — Avoid Turning Persistent Keys into Volatile Keys

Requirement: "Only reduce the TTL of keys that already have an expiry. Leave keys without an expiry unchanged."

**Choose the command:**

~~~redis
EXPIRE lab:quiz:c 30 XX LT
~~~

Why is `LT` alone insufficient? Because a persistent key is treated as having an infinite deadline and could get assigned a 30-second TTL.

### Exercise 4 — Handling Two Services Extending a Session

Service A wants 300 seconds, Service B wants 600 seconds; valid operations must **never decrease** the existing expiration.

**Hint:** Use `EXPIRE key 300 GT` and `EXPIRE key 600 GT`, or combine with `XX GT` when policy requires the key to already have an expiry. Explain why server-side conditions are safer than reading `TTL` and then sending `EXPIRE` from Java.

### Exercise 5 — Spotting a Rate-Limiting Bug

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60 NX
~~~

**Question:** Why can a key still end up without a TTL if the client crashes? What is the fix?

**Answer:** `INCR` and `EXPIRE` are two independent commands. The client can crash before setting the expiry. Use a Lua script/Redis Function to combine the update and TTL assignment in a single server execution.

### Exercise 6 — Distinguishing EXPIRE from SET

~~~redis
SET lab:quiz:f "A" EX 60
SET lab:quiz:f "B"
EXPIRE lab:quiz:f 300 GT
TTL lab:quiz:f
~~~

**Expected:** The second `SET` strips the TTL; `GT` returns `0`; `TTL` returns `-1`. Fix how the String update is written or how expiry is initialized, rather than changing the `GT` seconds argument.

## 21. Design Checklist Before Using Conditional Expiry

- [ ] Verified whether both Redis server and client support the Redis 7.0+ options?
- [ ] Is the key **non-existent**, **persistent**, or **volatile**? Does your logic handle all three cases?
- [ ] Is the goal setting TTL for the first time (`NX`), updating only existing TTL (`XX`), extending only (`GT`), or shortening only (`LT`)?
- [ ] For `GT`/`LT`, did you account for the rule **no expiry = infinite**?
- [ ] Do you need `XX LT` to avoid accidentally adding TTL to long-lived data?
- [ ] Do all services modifying the key follow the same policy?
- [ ] Could `SET`/`RENAME`/`DEL`, other TTL updates, or eviction alter the key's lifecycle outside the current flow?
- [ ] If there are value-based conditions (token, version, owner), are the condition and update placed in a single atomic unit?
- [ ] If the client crashes between two commands, does the key remain in a valid state? Is a Lua script/Redis Function needed?
- [ ] Across Redis restart/failover, have TTL durability and data retention requirements been defined?

## 22. Summary

The **`NX`, `XX`, `GT`, and `LT`** options let Redis evaluate conditions atomically when setting a key's expiration: `NX` adds an expiry only initially, `XX` updates only when an expiry already exists, `GT` moves the expiration only later, and `LT` moves it only earlier. The subtlest rule is that **a key without an expiry is treated as having an infinite expiration in GT/LT comparisons**.

When designing TTLs for caches, login sessions, counters, rate limiters, or state used in Java, clearly define when data is created, in which direction expirations may move, who may modify them, and how the system reacts if a key is lost or recreated. Conditional expiry in a **single command** reduces race conditions when multiple clients update expirations concurrently, though it does not replace multi-command transactions, authorization checks, persistence, replication, or complex business constraints.
