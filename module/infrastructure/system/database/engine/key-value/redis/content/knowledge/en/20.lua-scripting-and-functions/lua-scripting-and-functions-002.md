# EVAL, EVALSHA, and the Script Cache in Redis

Redis executes individual commands like `GET`, `SET`, `INCR`, or `SADD` atomically at the command level, but business logic often involves **conditional reads followed by updating multiple values**. If Java sends `GET`, evaluates the result itself, and then calls `SET` or `INCR`, two concurrent requests can observe the same stale state and overwrite each other. Lua scripting provides a way to perform multiple steps **on the Redis server in a single call**, without commands from other clients interleaving.

The three core concepts of this lesson are:

- **`EVAL`:** sends **the full Lua script content** to Redis and executes it immediately.
- **`EVALSHA`:** sends **the SHA1 of a script** already present in the Redis script cache, avoiding resending the full Lua code.
- **Script cache:** the Redis memory area used to identify and retain loaded scripts; the cache **can be lost or changed**, so applications must handle `NOSCRIPT`.

This lesson belongs to the **Lua and Functions** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its content connects to counters, Hashes/Sets, TTL, transactions, Redis Cluster, Java clients, persistence/replication, and performance diagnostics. After this lesson, you should be able to write a simple script, pass keys and arguments properly, use `SCRIPT LOAD`/`EVALSHA`, understand cache semantics, and design safe fallback/retry behavior.

## 1. Why Use Lua When Redis Already Has MULTI/EXEC?

Suppose a system tracks remaining seats for a course in key `edu:course:42:seats`. The business rule is **decrement seats only when the value is still greater than 0**:

```text
Client A                         Redis                         Client B
   |-- GET seats --------------->|<---------------- GET seats --|
   |<--------- 1 ---------------|---------------- 1 --------->|
   |-- DECR seats -------------->|<---------------- DECR seats -|
   |<--------- 0 ---------------|--------------- -1 --------->|
```

This illustrates a race condition in an **unprotected** command sequence: both clients read 1, then both decrement, driving the count negative. `MULTI/EXEC` lets you queue multiple commands to run consecutively, but it **does not allow Java to inspect the `GET` result and branch while commands are being queued**. `WATCH` can address this via optimistic locking and retries; a Lua script is another option when the logic is concise, operates on valid keys, and needs a decision made directly inside Redis.

Lua example:

```lua
local remaining = tonumber(redis.call('GET', KEYS[1]) or '0')
if remaining <= 0 then
    return 0
end
return redis.call('DECR', KEYS[1])
```

Redis executes this block as **one script**, without interleaving another client's `DECR` between the read–check–write steps. However, the code above only illustrates the idea: if the key holds a non-numeric string, `tonumber` returns nil and the comparison will fail. Later sections add input and type validation.

| Mechanism | Strengths | Limits to remember |
| --- | --- | --- |
| Individual Redis commands | Simple, usually optimal when a command matches the exact need | Does not protect multi-step client-side read–modify–write |
| `MULTI/EXEC` | Runs queued commands sequentially without interleaving | No auto-rollback on runtime errors; no branching on queued results |
| `WATCH` + `MULTI/EXEC` | Checks for changes before commit, retries on conflict | Extra round trips and retry logic; contention can be high |
| **Lua `EVAL`/`EVALSHA`** | Read, check, and write in one server-side execution | Must manage code, cache, runtime, errors, and Cluster slots |
| Redis Functions `FCALL` | Server-side logic managed as function libraries | Lifecycle/deployment differs from script cache; not an instant drop-in for every script |

Choose Lua when logic needs multiple steps yet remains **short, with predictable latency, and suitable data and keys**. Do not put external network queries, file I/O, or heavy CPU work into Lua just to reduce Java calls.

## 2. Syntax of EVAL, EVALSHA, and Argument Order

The two commands have the syntax:

```text
EVAL    script numkeys [key ...] [arg ...]
EVALSHA sha1   numkeys [key ...] [arg ...]
```

| Component | Meaning | Example |
| --- | --- | --- |
| `script` | Lua code body sent to server | `"return 1 + 2"` |
| `sha1` | SHA1 string identifying cached script content | Value Redis returns from `SCRIPT LOAD` |
| `numkeys` | Number of subsequent arguments placed into `KEYS` | `1`, `2`, or `0` |
| `key` | Redis key the script needs to access, passed separately | `lab:lua:counter` |
| `arg` | Business parameter, **not a Redis key** | `5`, `active` |

Example returning just a number without accessing keys:

```redis
EVAL "return 1 + 2" 0
```

Redis returns the integer **3**. The `0` indicates zero keys, not a database index or TTL.

Example taking one key and two arguments:

```redis
EVAL "return {KEYS[1],ARGV[1],ARGV[2]}" 1 lab:lua:counter 5 source-a
```

The result has three corresponding elements:

```text
KEYS[1] = "lab:lua:counter"
ARGV[1] = "5"
ARGV[2] = "source-a"
```

Redis Lua uses **1-based array indexing**. `ARGV[1]` is the **string** `"5"`, not the number 5 until Lua calls `tonumber(ARGV[1])`. This is a common bug in arithmetic or comparisons.

### Why Must KEYS and ARGV Be Separated?

Keys accessed by a script must be **declared as key arguments** and used through `KEYS`. Redis Cluster, key-inspection tools, and routing mechanisms rely on this list. Do not pass an arbitrary Redis key name inside `ARGV` and then call `redis.call('GET', ARGV[1])`; the server/client may fail to route or validate slots properly, and the script becomes hard to operate.

```text
EVAL <Lua> 2 edu:v1:{course42}:seats edu:v1:{course42}:members student:7
             └──────── KEYS[1] ─────┘ └────── KEYS[2] ──────┘ └─ ARGV[1] ┘
```

`<Lua>` in the illustration line is a placeholder, not a command to run literally. For Redis Cluster, the two example keys share the hash tag `{course42}` so they map to the same slot.

## 3. redis.call, redis.pcall, and Reply Types

Inside Redis Lua, use these functions to run Redis commands:

```lua
local value = redis.call('GET', KEYS[1])
local count = redis.call('INCR', KEYS[2])
return {value, count}
```

- **`redis.call`:** when the Redis command returns an error, Lua raises an error and the script stops at that point.
- **`redis.pcall`:** catches the error as an inspectable value, allowing the script to decide how to proceed.
- **`return`:** returns data to the client, following conversion rules between Lua and Redis RESP.

Example checking an error without crashing the script:

```lua
local result = redis.pcall('INCR', KEYS[1])
if type(result) == 'table' and result.err then
    return redis.error_reply('ERR counter must be an integer')
end
return result
```

If `KEYS[1]` holds `abc`, `INCR` cannot parse it as an integer; `redis.pcall` lets you detect this. **`pcall` does not make Redis roll back earlier write commands**; it only changes how Lua receives the error.

### nil/false Behavior When GET Hits a Missing Key

For bulk null replies in Redis Lua, `redis.call('GET', key)` typically converts to **`false`**, not an empty string. Example:

```lua
local raw = redis.call('GET', KEYS[1])
if not raw then
    return 0
end
return tonumber(raw) or redis.error_reply('ERR invalid integer')
```

Result types and conversion mechanics have subtle differences between RESP2/RESP3 and data types; when bridging to Java, test `nil`, integers, Strings, arrays, and error replies. Do not assume Lua `nil`, Lua `false`, and the string `"false"` all map to the same Java type.

## 4. EVAL: Sending Code and Running Immediately

`EVAL` is the simplest starting point for practice, since you do not need to know the SHA1 ahead of time:

```redis
DEL lab:lua:counter
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
GET lab:lua:counter
```

The two `EVAL` calls return **1** and **2** respectively, and `GET` returns the string `"2"`. The script actually calls `INCR` **on the server**; Java does not have to send separate read and write steps.

A script can accept an increment argument:

```redis
EVAL "return redis.call('INCRBY', KEYS[1], tonumber(ARGV[1]))" 1 lab:lua:counter 5
GET lab:lua:counter
```

Continuing from the state above, `INCRBY` returns **7**, and `GET` returns `"7"`. This shows when `ARGV[1]` must be converted to a number. Production code must validate inputs and handle out-of-range numbers; `tonumber` returning nil on invalid input can trigger runtime errors.

### Does EVAL Automatically Cache Scripts?

Redis identifies scripts by **the SHA1 of the code body itself**. In applicable Redis versions, a script run via `EVAL` can be saved in the script cache for re-invocation with `EVALSHA` without retransmitting the code. However, do not treat the cache as durable storage: Redis 7.4 and later also support **evicting scripts automatically loaded by EVAL/EVAL_RO** using an LRU policy as script count grows.

**Do not generate a brand-new Lua script per request** by embedding student IDs, amounts, or timestamps directly into the source:

```text
Avoid:
EVAL "return redis.call('INCRBY','course:42:views',1)" 0
EVAL "return redis.call('INCRBY','course:43:views',1)" 0

Prefer:
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 course:42:views 1
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 course:43:views 1
```

The two examples under "Avoid" illustrate **source changing per key**; they are not valid practice for hardcoding Redis keys into code. The "Prefer" approach keeps **a single immutable Lua body**, passing keys and values via `KEYS`/`ARGV`. That keeps the SHA stable, makes the cache manageable, and lets Redis Cluster route properly.

## 5. SCRIPT LOAD: Preloading and Obtaining SHA1

`SCRIPT LOAD` registers a script in Redis's cache **without executing it**, then returns its SHA1:

```redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
```

Redis returns a **40-character hexadecimal SHA1 string**, computed from **the exact bytes of the Lua code**. The SHA1 contains no information about `KEYS`/`ARGV`; parameters are passed at invocation time.

After `SCRIPT LOAD`, call:

```text
EVALSHA <actual-sha1> 1 lab:lua:counter
```

This is a **command template with a placeholder**: replace `<actual-sha1>` with the SHA1 string Redis just returned; do not include `<`/`>` in the real command. For example, if the server returns `aaaaaaaa...`, copy **all 40 characters** without truncating.

### SCRIPT EXISTS to Inspect the Cache

```text
SCRIPT EXISTS <actual-sha1>
```

The command returns integer **1** if the SHA is currently in the cache on the queried Redis server, and **0** otherwise. `SCRIPT EXISTS` supports checking multiple SHAs at once; results are returned in the exact order of the SHA list.

**An important point:** `SCRIPT LOAD` only proves Redis stored/compiled the Lua code; it does not prove the script will succeed on all data. For instance, `SCRIPT LOAD "return redis.call('INCR', KEYS[1])"` succeeds, yet `EVALSHA` will still error if the key holds a non-integer value.

## 6. EVALSHA: Calling a Script by SHA1

Command:

```text
EVALSHA sha1 numkeys [key ...] [arg ...]
```

When Redis already has the corresponding script in cache, `EVALSHA` runs **that exact Lua code** just like `EVAL`, without resending the Lua source in the request. That is the main benefit: fewer bytes over the network and avoiding re-parsing/recompiling source on cache hits.

An application flow:

```mermaid
flowchart TD
    A["Java holds Lua source + SHA1"] --> B["EVALSHA sha keys args"]
    B --> C{"Script in Redis cache?"}
    C -->|"Yes"| D["Execute script"]
    C -->|"No: NOSCRIPT"| E["SCRIPT LOAD source"]
    E --> F["Retrieve SHA1 / verify"]
    F --> G["Retry EVALSHA sha keys args"]
    G --> D
    D --> H["Check result and side effects"]
```

You can preload at application startup or perform **lazy loading on `NOSCRIPT`**. Keep several factors in mind:

1. **SHA1 is determined byte-for-byte from source.** Adding a space, newline, changing quotes, or editing a comment produces a different SHA even if business intent is unchanged.
2. **A SHA1 does not guarantee the script is present on every Redis node.**
3. **`SCRIPT LOAD` has no business side effects** from the script body itself; it only loads code, so it is generally safe to retry on `NOSCRIPT`.
4. **`EVALSHA` does not change error-handling semantics**: Lua runtime errors can still occur; shrinking the payload does not turn a script into a rollback transaction.
5. **`EVALSHA` cannot be used with a fabricated SHA or source never seen by the server**; when missing, Redis returns a `NOSCRIPT` error.

### Why Skip SCRIPT EXISTS Before Every EVALSHA?

Writing:

```text
SCRIPT EXISTS sha
If present then EVALSHA sha ...
```

adds an extra round trip and still has a **cache-lifecycle race condition**: after the check, the script could be cleared by `SCRIPT FLUSH`, failover, or routing to another node. Therefore, in most cases, **calling `EVALSHA` first, catching `NOSCRIPT`, and reloading** is simpler and more efficient than checking cache before every request.

## 7. NOSCRIPT: Cache Misses and Safe Recovery

`NOSCRIPT No matching script. Please use EVAL.` reports that **the script SHA is not in the serving server's cache**. By itself, it does not mean the Lua source is wrong; it is simply a **cache miss**.

Real-world causes:

- The application just deployed new Lua source, and Redis has not yet loaded the new SHA.
- Redis restarted or switched to another node after failover.
- An administrator ran `SCRIPT FLUSH`.
- In Cluster, the request hit a node that had never loaded that script.
- Newer Redis versions evict scripts loaded via `EVAL`.
- The Java client is using a SHA from a different source version than what was loaded.

### Recommended Fallback Flow

```text
1. Java sends EVALSHA for a script registered in source control.
2. If successful -> use the result.
3. If the error is specifically NOSCRIPT:
     a. SCRIPT LOAD the exact script source matching that SHA.
     b. Receive SHA1 from Redis.
     c. Resend EVALSHA with the original KEYS/ARGV.
4. If the script returns an error other than NOSCRIPT:
     do not blindly load/retry; classify runtime/ACL/cluster errors.
```

**Do not blindly fall back `EVALSHA` → `EVAL` on every exception.** If Redis already received and executed the script and the network dropped the reply, the client may not know whether side effects occurred. Retrying with `EVAL` could **increment a counter again** or perform the work twice.

`NOSCRIPT` from the server indicates the `EVALSHA` call was rejected because the cache lacked the script, so **the script body did not run on this call**. This is the specific case that allows reloading and re-executing; do not apply the same logic to timeouts.

### Preload vs. Lazy Load?

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| Preload with `SCRIPT LOAD` at deployment | Reduces cache misses on first requests; SHA known upfront | Must load onto the right nodes/instances; can still be missing after failover |
| Lazy load on `NOSCRIPT` | No manual upfront loading across every node | First request after cache miss pays an extra round trip; must handle concurrent reloads |
| Combined preload and `NOSCRIPT` fallback | Warm startup on hot paths while tolerating node/cache changes | Slightly more code/observability complexity |

In a multi-instance Java application, concurrent requests hitting a cache miss may **all run `SCRIPT LOAD`** on the same source. Since loading identical source is repeatable and normally has no business side effects, it is usually harmless; however, redundant requests can be reduced with a local per-node/per-script single-flight mechanism if needed.

## 8. How Long Does the Script Cache Last?

**The script cache is not durable storage**, and there is no SLA guaranteeing a SHA remains available forever. Its lifecycle must be understood per **server** and **load mode**:

| Event | Impact to prepare for |
| --- | --- |
| `EVAL` runs uncached source | Redis may place source in cache for `EVALSHA` reuse |
| `SCRIPT LOAD` with same source | Places source in cache and returns corresponding SHA |
| `SCRIPT EXISTS sha` | Reports **current state**, not a future guarantee |
| `SCRIPT FLUSH` | Clears server script cache; `EVALSHA` may start returning `NOSCRIPT` |
| Restart/replacement/failover | Application must tolerate the new node lacking loaded scripts |
| Redis 7.4+ eviction of scripts auto-loaded via `EVAL`/`EVAL_RO` | Less-used scripts may be evicted; inspect `evicted_scripts` where supported |

In older versions, scripts loaded via `EVAL` could accumulate if an app generated dynamic source per request. Starting in Redis 7.4, some of these scripts can be evicted by LRU as count grows, but **that is no excuse to generate infinite distinct scripts**: each varying source still causes parsing, memory use, cache churn, and harder diagnostics.

**Do not misunderstand one key point:** Redis can record the **data write effects** of a script via persistence/replication, yet **that does not make Lua source in the script cache a durable deployment artifact**. Applications must keep scripts in source control, packages, or a dedicated deployment mechanism.

When Redis has multiple nodes, the script cache is state local to where it was loaded. In Redis Cluster, checking `SCRIPT EXISTS` or running `SCRIPT LOAD` on one node **does not prove** every other node already holds that SHA. Java client designs must handle cache misses at the actual routed target.

## 9. Using a Script to Check and Modify in One Call

Consider the problem "increment a counter if it has not exceeded a limit." To prevent wrong types and runtime errors after side effects, **check before writing**:

```lua
-- KEYS[1]: String counter, may not exist yet.
-- ARGV[1]: positive integer step.
-- ARGV[2]: non-negative integer limit.

local step = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not step or not limit
   or step <= 0 or limit < 0
   or step ~= math.floor(step) or limit ~= math.floor(limit)
   or step > 1000000 or limit > 1000000000 then
    return redis.error_reply('ERR invalid step or limit')
end

local key_type = redis.call('TYPE', KEYS[1]).ok
if key_type ~= 'none' and key_type ~= 'string' then
    return redis.error_reply('ERR expected String counter')
end

local raw = redis.call('GET', KEYS[1])
local current = 0
if raw then
    current = tonumber(raw)
end
if not current or current < 0 or current ~= math.floor(current)
   or current > 1000000000 then
    return redis.error_reply('ERR invalid counter')
end

if current + step > limit then
    return 0 -- do not increment because limit would be exceeded
end

return redis.call('INCRBY', KEYS[1], step)
```

These sample bounds (1,000,000 for step, 1,000,000,000 for counter/limit) are intentionally well within easy arithmetic range for illustration. In real systems, choose numeric bounds matching `INCRBY` (64-bit signed integers), Lua's numeric precision, and business rules; do not copy example numbers blindly as defaults.

### Practicing with One-Line EVAL

With `redis-cli`, a short script can be written on a single line:

```redis
DEL lab:lua:bounded
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
EVAL "local x=tonumber(redis.call('GET',KEYS[1]) or '0'); local delta=tonumber(ARGV[1]); local max=tonumber(ARGV[2]); if not x or not delta or not max or delta<1 or x<0 or max<0 then return redis.error_reply('ERR invalid input') end; if x+delta>max then return 0 end; return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:bounded 2 5
GET lab:lua:bounded
```

Results in order: **2**, **4**, **0**; `GET` returns `"4"`. Here, `0` is used by the script as a status meaning **not updated because the limit was exceeded**, not a Redis error.

The one-liner is only for quick hands-on practice; it does not fully handle decimals, wrong Redis types, overflows, or pre-checking all possible errors. In real usage, package **a stable source** (like the longer Lua version above), write tests, and use `EVALSHA` so the source is not repeated per request.

### Distinguishing Command Errors from Business Status

- Redis error reply: execution/configuration failure; must not be treated as "quota exhausted."
- Script returns `0`: business status "unchanged" per the defined contract.
- Script returns a positive number: new counter value.
- Timeout: **uncertain** whether Redis ran the script; idempotency is needed if retrying.

## 10. Scripts Run Atomically, But Do NOT Auto-Rollback on Error

Redis processes a Lua script as a unit **without commands from other clients interleaving** during execution. However, if a script writes one key and then encounters an error in a later command, Redis **does not automatically undo the earlier writes**.

Lab experiment:

```redis
DEL lab:lua:partial:a lab:lua:partial:b
SET lab:lua:partial:b "hello"
EVAL "redis.call('SET',KEYS[1],'written'); redis.call('LPUSH',KEYS[2],'x'); return 1" 2 lab:lua:partial:a lab:lua:partial:b
GET lab:lua:partial:a
GET lab:lua:partial:b
```

`LPUSH` on the String `"hello"` fails with `WRONGTYPE`. Yet the earlier `SET` already ran, so `GET lab:lua:partial:a` returns **"written"** and `GET lab:lua:partial:b` remains **"hello"**.

| Property | Redis Lua script |
| --- | --- |
| Un-interleaved with other clients | **Yes**, while Redis executes the script |
| Read–check–write in one execution | **Yes**, if the script is designed properly |
| Auto-rollback all changes on runtime error | **No** |
| Distributed transaction with external databases | **No** |
| Unbounded execution time without impacting Redis | **No** |

**Mitigation:** validate input data and key types before write commands; minimize error-prone operations after side effects; distinguish script errors from `NOSCRIPT`; provide reconciliation if a script performs multiple mutations. Calling `redis.pcall` lets a script catch an error to return clearer info, **not create rollback**.

Lua/Redis Functions do not replace business transaction design when SQL, Kafka, HTTP callbacks, or payments are also involved.

## 11. SCRIPT EXISTS, SCRIPT FLUSH, and SCRIPT KILL: Administrative Operations

Script cache administration commands:

| Command | Purpose | Warning |
| --- | --- | --- |
| `SCRIPT LOAD source` | Loads source and returns SHA1, **does not execute** | Does not prove script succeeds on real data |
| `SCRIPT EXISTS sha [sha ...]` | Checks whether SHAs currently exist on the queried server | Result can change on flush/restart |
| `SCRIPT FLUSH` | Clears server script cache; may support `ASYNC`/`SYNC` depending on version | Can cause `NOSCRIPT` in other services |
| `SCRIPT KILL` | Attempts to stop a long-running script under Redis-permitted conditions | Not a rollback mechanism |
| `INFO stats` | Reads server metrics, potentially including `evicted_scripts` where supported | Not a per-request script error log |

`SCRIPT FLUSH` is a **server-wide administrative operation**, not scoped to a single client or key. Do not run it in production to test cache misses. In a private lab container, you can use it to simulate `NOSCRIPT`:

```redis
SCRIPT FLUSH
```

Afterward, any SHA previously loaded on that server must be reloaded when calling `EVALSHA`. Redis Functions managed via `FUNCTION` are a separate mechanism; do not treat `SCRIPT FLUSH` as a command to deploy or delete Redis Functions.

### Long-Running Scripts and SCRIPT KILL

A long-running script can slow down or block other requests because Redis must preserve atomicity. Redis provides script duration thresholds and admin commands for investigation. `SCRIPT KILL` can stop a script only when safe under Redis rules, typically when the script **has not executed any write operations**; once it has written, stopping it arbitrarily could corrupt state. Never use `SHUTDOWN NOSAVE` or destructive actions as a "fix" in a normal lab.

Write scripts that are **short, data-bounded, and never scan millions of keys/members in a loop**. Scripts run atomically, but **they do not have permission to monopolize Redis CPU indefinitely**.

## 12. Redis Cluster: Key Declaration and Per-Node Caching

Redis Cluster assigns every key to a **hash slot**. A multi-key script must obey Cluster routing constraints; when keys reside in different slots, Redis may return `CROSSSLOT` or related errors. Therefore:

1. Pass key names through **`KEYS`**, setting `numkeys` accurately.
2. In a multi-key script, group keys that must be operated on together into **the same hash slot**.
3. Do not construct arbitrary keys from `ARGV` strings/field names and access undeclared keys.
4. Send only business parameters such as quantities or record IDs **as `ARGV`**.
5. Handle `NOSCRIPT` on **the node routed to by the Redis Cluster client**, not only on the node where the app preloaded at startup.

Example of same-slot key names:

```text
edu:v1:tenant:acme:course:{42}:seats
edu:v1:tenant:acme:course:{42}:enrolled
edu:v1:tenant:acme:course:{42}:reservation
```

The hash tag `{42}` places all three keys in the same slot. In a multi-tenant system, however, you may want the tag to include both tenant and course, e.g., `{acme:course42}`, so two tenants do not share a single logical partition unit. **Do not lump all keys across all courses/tenants into one tag** just to make Lua convenient: a hot slot can become a bottleneck.

The script cache **is not automatically synchronized like user data keys** across every node; on resharding or failover, scripts must be handled again on the new node. Clients should check Cluster capabilities of their library version before choosing preload vs. lazy fallback strategies.

## 13. Script Cache, Persistence, Replicas, and Failover

Distinguish **the script code** from **the data effects of the code**:

| Component | Target | Recovery implication |
| --- | --- | --- |
| Lua source in repo/app | Versioned code | Reliable source to reload via `SCRIPT LOAD` |
| SHA1 in Java | Source code identifier | Precomputable, but **does not guarantee a server cache hit** |
| Redis script cache | Lua code held by server | Subject to flush, eviction, restart, node changes |
| Redis writes from script | Standard Redis data | Protected according to **configured** persistence/replication |
| Redis Functions | Libraries deployed via `FUNCTION LOAD` and called via `FCALL` | Lifecycle differs from script cache; fits structured server-side logic management |

In modern Redis, script write effects are propagated/recorded through replication and persistence mechanisms rather than relying on an assumption that every replica always keeps the same source in cache. Thus **do not equate data being replicated with `EVALSHA` succeeding on every node**.

When Redis fails over, two independent issues can occur:

- **Code miss:** the new server lacks the script SHA → `NOSCRIPT` → source can be reloaded.
- **Data freshness/durability:** writes just performed on the old primary may not have reached the new replica or been persisted per configuration → requires **separate** consistency, failover, and retry policies.

Reloading a script only resolves **code misses**; it does not resolve data loss, read-after-write guarantees, or business exactly-once semantics.

## 14. How Do Lua Scripts and Redis Functions Differ?

This lesson's direct topic is **EVAL/EVALSHA and the script cache**. Redis Functions provide a way to package server-side logic into **libraries** with their own lifecycle:

| Criterion | `EVAL` / `EVALSHA` | Redis Functions |
| --- | --- | --- |
| Declaration style | Lua code as a String | Functions registered inside a library |
| Invocation | `EVAL script...` or `EVALSHA sha...` | `FCALL name numkeys ...` |
| Code storage | Script cache, not durable by default | Functions are managed as server-side data/logic that can be persisted by the feature |
| Deployment | App keeps source, preloads or falls back on `NOSCRIPT` | Deploy library using `FUNCTION LOAD` |
| Common failures | `NOSCRIPT`, SHA mismatch, cache miss | Function/library not deployed or version mismatch |
| Execution rules | Atomic without auto-rollback on runtime errors | Still must design side effects, runtime bounds, and key slots |

Functions arrived in Redis 7.0 and fit applications wanting to manage server-side function sets with an explicit deployment process. That does not mean "Functions are always better than Lua scripts" in every situation: an application with small, stable scripts and solid fallback handling can reasonably continue using `EVALSHA`.

**Do not call `EVALSHA` with a Function name**, and do not call `FCALL` with a script SHA1: they are **two distinct identification mechanisms**.

## 15. Java Integration: Load, EVALSHA, and NOSCRIPT Fallback

Jedis, Lettuce, and Spring Data Redis all offer scripting APIs, though **method names, reply types, SHA management, and exceptions** vary by version. The snippet below is **pseudocode** illustrating the architecture, not verbatim compilable Java.

```java
// Pseudocode: Script source lives in resources/version control,
// NEVER built by concatenating request input into Lua code.
String source = scriptRegistry.read("bounded-counter-v1.lua");
String sha = sha1OfExactUtf8Source(source);

String counterKey = "edu:v1:tenant:acme:course:{42}:views";
List<String> keys = List.of(counterKey);
List<String> args = List.of("1", "100");

Object reply;
try {
    reply = redis.evalsha(sha, keys, args);
} catch (NoScriptException missing) {
    String serverSha = redis.scriptLoad(source);
    if (!serverSha.equalsIgnoreCase(sha)) {
        throw new IllegalStateException("script SHA mismatch");
    }
    reply = redis.evalsha(serverSha, keys, args);
}

long valueOrStatus = decodeRedisInteger(reply);
// 0 is the business rejection status per script contract;
// positive numbers are the new counter value.
```

`NoScriptException`, `scriptRegistry`, `decodeRedisInteger`, and `evalsha`/`scriptLoad` are **architectural placeholders**. With real Jedis, depending on version you may use `JedisPooled` or Cluster connections and different script APIs; Lettuce/Spring Data Redis have their own contracts. Do not copy pseudocode into a project without checking your SDK dependencies and behavior.

### Classifying Errors by Retryability

| Situation | Has the script run? | How to retry? |
| --- | --- | --- |
| `NOSCRIPT` returned directly by Redis | **Lua body did not execute on this call** | Load via `SCRIPT LOAD`, call again once |
| Lua parse error during `SCRIPT LOAD` | **Did not run** | Fix source; do not retry the same broken code forever |
| Script returns `ERR invalid input` before writing | **No writes if script is designed properly** | Fix input; do not treat as cache miss |
| Script hits runtime error after a write command | **May have partially written** | Do not retry blindly; reconcile/investigate |
| Timeout/disconnect during `EVALSHA` | **Unknown** whether script completed | Verify state and ensure idempotency before retrying |
| `CROSSSLOT`/ACL error | Routing/permission error | Fix key slots/permissions; reloading script will not help |

A well-written script must have a **clear return contract**, separating normal business statuses from infrastructure errors. In multi-instance Java apps, emit dedicated metrics for `NOSCRIPT`, `SCRIPT LOAD` counts, Lua runtime errors, timeouts, and p95/p99 latency.

## 16. How Should a Reliable Script Be Tested?

At a minimum, test:

1. **Present/missing keys:** `GET` nil/false values handled properly.
2. **Wrong types:** String/List/Hash/Set keys are not treated as another type after side effects have started.
3. **Invalid ARGV:** empty strings, negative numbers, decimals, overflows, Unicode, and untrusted values.
4. **Concurrency bounds:** multiple clients calling the script concurrently preserve business invariants.
5. **Cache miss:** after `SCRIPT FLUSH` in a lab, `EVALSHA` receives `NOSCRIPT` and reloads the right source.
6. **Failover/Cluster:** another node lacks the SHA; keys in the script share a slot.
7. **Errors after side effects:** detectable and reconcilable without assuming rollback.
8. **Performance:** running on very large keys does not block the server.
9. **TTL:** does the script use `SET`, `EXPIRE`, or write commands following the right TTL policy? For example, `SET` can strip an existing key's TTL if appropriate options are omitted.
10. **Idempotency:** retrying after a timeout does not double-increment counters or duplicate events.

### Do Not Let One Script Perform Unbounded Mutations

A script can loop over `SADD`, `HSET`, `ZADD`, or `XADD` in a single call. Each iteration adds CPU cost, memory overhead, and side effects. Bound input sizes and iteration counts; if processing millions of elements, batch at the application layer with progress checkpoints.

If you need to call HTTP services, read files, spawn threads, or sleep waiting on external events inside a script, **that is not a suitable workload for Redis Lua**. Redis scripts run in a restricted sandbox mainly for Redis data manipulation and brief computations.

## 17. Redis CLI Lab: EVAL → LOAD → EVALSHA → NOSCRIPT

This exercise is **for a dedicated private Redis instance only**. You can use a Redis 7.4 container:

```bash
docker pull redis:7.4
docker run --name redis-lua-cache-lab --rm -d redis:7.4
docker exec redis-lua-cache-lab redis-cli PING
docker exec -it redis-lua-cache-lab redis-cli
```

Do not publish Redis ports to the host; using the 7.4 image lets you observe script eviction where supported. If a container with the same name already exists, verify it is a lab you own before stopping or modifying it. After `docker exec -it... redis-cli`, the `redis` blocks below run inside the interactive CLI session.

### Exercise A — Direct EVAL

```redis
DEL lab:lua:exercise:counter
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 lab:lua:exercise:counter 3
EVAL "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))" 1 lab:lua:exercise:counter 2
GET lab:lua:exercise:counter
```

Results: **3**, **5**, and `"5"` respectively. The script text does not change between calls; only `ARGV[1]` changes.

### Exercise B — SCRIPT LOAD and Using the Real SHA

```redis
SCRIPT LOAD "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))"
```

**Copy the exact** 40-character SHA1 string from the output. Then substitute the placeholder:

```text
SCRIPT EXISTS <SHA1-received>
EVALSHA <SHA1-received> 1 lab:lua:exercise:counter 4
GET lab:lua:exercise:counter
```

Expect `SCRIPT EXISTS` to return **1**, `EVALSHA` to return **9**, and `GET` to return `"9"`. These three lines contain placeholders, so **replace them with the real SHA** before running.

### Exercise C — Simulating a Cache Miss with SCRIPT FLUSH (LAB ONLY)

On your private lab Redis, note the SHA from Exercise B and run:

```redis
SCRIPT FLUSH
```

Then:

```text
SCRIPT EXISTS <SHA1-received>
EVALSHA <SHA1-received> 1 lab:lua:exercise:counter 1
```

Expect `SCRIPT EXISTS` to return **0** and `EVALSHA` to report **`NOSCRIPT`**. Because this `EVALSHA` call never executed the Lua body, the counter remains **9**. Continue:

```redis
SCRIPT LOAD "return redis.call('INCRBY',KEYS[1],tonumber(ARGV[1]))"
```

This returns **the exact same SHA1** because the source is unchanged. Run:

```text
EVALSHA <SHA1-received> 1 lab:lua:exercise:counter 1
GET lab:lua:exercise:counter
```

Expect **10** and `"10"`. `SCRIPT FLUSH` does not delete the value of `lab:lua:exercise:counter`; it only clears the script cache. **Never run `SCRIPT FLUSH` on production or shared Redis.**

### Exercise D — Script Error After a Write

```redis
DEL lab:lua:exercise:partial-a lab:lua:exercise:partial-b
SET lab:lua:exercise:partial-b string-value
EVAL "redis.call('SET',KEYS[1],'written'); redis.call('LPUSH',KEYS[2],'item'); return 1" 2 lab:lua:exercise:partial-a lab:lua:exercise:partial-b
GET lab:lua:exercise:partial-a
GET lab:lua:exercise:partial-b
```

Expect `EVAL` to return `WRONGTYPE` on `LPUSH`; `partial-a` stays `"written"` and `partial-b` stays `"string-value"`. This demonstrates that **scripts do not roll back earlier writes**, even though they execute atomically without interleaving.

### Exercise E — Cache and Metrics

```redis
INFO stats
SCRIPT LOAD "return 123"
SCRIPT LOAD "return 123"
```

Two `SCRIPT LOAD` calls with identical bodies return **the same SHA1**. `INFO stats` on supported Redis versions can report evicted script counts (such as `evicted_scripts`), though that metric will not necessarily increment in this small lab; do not take `0` as proof that "the cache keeps scripts forever."

### Cleaning Up Practice Keys

```redis
UNLINK lab:lua:counter lab:lua:bounded lab:lua:partial:a lab:lua:partial:b lab:lua:exercise:counter lab:lua:exercise:partial-a lab:lua:exercise:partial-b
```

Only remove the specified lab keys. Do not run `FLUSHALL`/`FLUSHDB`; do not reuse `SCRIPT FLUSH` on other servers where caches may be shared with other apps. Exit the CLI with `exit`, then stop the lab container you created with `docker stop redis-lua-cache-lab` from your host terminal.

## 18. Common Errors and Troubleshooting

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `ERR unknown command 'EVAL'` | Redis server/account does not support or allow the command | Check version, `COMMAND INFO EVAL`, and ACLs |
| `NOSCRIPT No matching script` | SHA not present on current node | Reload exact source via `SCRIPT LOAD` |
| Different SHAs despite seemingly identical logic | Differing whitespace/newlines/comments/encoding in source | Compare **source bytes**, normalize Lua resource |
| `EVAL` reports missing key error | `numkeys` does not match key arguments passed | Check `KEYS`/`ARGV` positions and syntax |
| `ARGV[1]` miscalculates | `ARGV` values are strings; input not converted/validated | Use `tonumber`, check nil and bounds |
| `WRONGTYPE` in Lua | Key holds a different type | Check `TYPE` before writing; verify schema and namespace |
| Key written even though script errored | Scripts have no runtime rollback | Reconcile; reorder validation before side effects |
| Script fails with `CROSSSLOT` | Reading/writing keys in different Cluster hash slots | Choose same tag/slot keys, declare in `KEYS` |
| Repeated `NOSCRIPT` after failover | New server lacks cache or source/SHA mismatch | Handle per-node fallback and controlled preload |
| `EVALSHA` timeout followed by retry increments counter twice | First call may have succeeded | Idempotency and business state lookup |
| Redis slow while running script | Long script, large loops, huge keys | Shorten script, bound inputs, measure p95/p99 |
| Cache grows due to distinct source per request | Embedding data into Lua text | Keep script immutable, pass `KEYS`/`ARGV` |
| `SCRIPT EXISTS` returns 1 yet `EVALSHA` fails with `NOSCRIPT` | Cache cleared or routed to another node after check | Catch `NOSCRIPT` directly on `EVALSHA`; skip precheck |
| Code missing after restart | Script cache is not persistent deployment | Keep source in repo and reload |

## 19. Self-Check Questions and Exercises

1. How does `EVAL` differ from `EVALSHA` in its first argument? Do the two commands differ in what Redis operations the script can perform?
2. In `EVAL script 2 key1 key2 5`, what values do `KEYS[1]`, `KEYS[2]`, and `ARGV[1]` receive?
3. Why should you use `KEYS` instead of putting Redis key names in `ARGV` or hardcoding them in Lua source?
4. Does `SCRIPT LOAD` execute `INCR` commands inside the source? What does it return?
5. Why can changing a comment character or a newline in a script produce a different SHA?
6. If `SCRIPT EXISTS` returns 1, is `EVALSHA` guaranteed to succeed afterward? Why or why not?
7. When `EVALSHA` returns `NOSCRIPT`, how should the application reload? When must you not fall back the same way?
8. After a Java timeout waiting on `EVALSHA` with `INCRBY`, why might an immediate retry increment the counter twice?
9. A script runs `SET key1 value` then hits `WRONGTYPE` on `LPUSH key2 item`. Does Redis roll back `SET`?
10. How do `redis.call` and `redis.pcall` handle errors differently? Does `pcall` auto-rollback?
11. If a script needs to write two keys in Redis Cluster, what do you check regarding hash slots and `numkeys`?
12. Why should Lua source never be constructed by concatenating request values into code instead of using `KEYS`/`ARGV`?
13. How do the script cache and Redis Functions differ in invocation, lifecycle, and deployment?
14. How can a 500 ms script on a hot key affect the latency of other Redis requests?
15. Propose a return contract for a "reserve if available" script distinguishing success, sold out, wrong-type error, timeout, and retry.
16. Why does Redis 7.4's eviction of `EVAL`-loaded scripts not mean Java can omit `NOSCRIPT` handling?

**Key takeaway:** `EVAL` sends **Lua source and executes it**, whereas `EVALSHA` invokes **by SHA1** when the source is already in the **Redis script cache**. `SCRIPT LOAD` preloads and returns the SHA; `SCRIPT EXISTS` checks current cache presence; `NOSCRIPT` means the cache lacks the code and it can be reloaded. Lua code must be **immutable**, using `KEYS` for keys and `ARGV` for values, respecting same-slot rules in Redis Cluster. Scripts process multiple steps **without other commands interleaving**, yet **do not auto-rollback if an error occurs after writing**. Java applications must separate cache misses from runtime errors and timeouts, validate inputs before writing, use idempotency on retries, and treat Lua source in version control—not the script cache—as the long-term source of truth.

### Official References

- [Redis programmability — introduction to Lua and Functions](https://redis.io/docs/latest/develop/programmability/).
- [EVAL — syntax, KEYS, and ARGV](https://redis.io/docs/latest/commands/eval/).
- [EVALSHA — calling a cached script](https://redis.io/docs/latest/commands/evalsha/).
- [SCRIPT LOAD — loading a script and computing SHA1](https://redis.io/docs/latest/commands/script-load/).
- [SCRIPT EXISTS — checking the script cache](https://redis.io/docs/latest/commands/script-exists/).
- [SCRIPT FLUSH — clearing the script cache](https://redis.io/docs/latest/commands/script-flush/).
- [Scripting with Lua — server-side logic and operational considerations](https://redis.io/docs/latest/develop/programmability/eval-intro/).
