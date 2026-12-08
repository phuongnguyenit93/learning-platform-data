# The Problem of Executing Logic Close to Data

## 1. Context: Why Is a Sequence of Redis Commands Sometimes Not Enough?

Redis excels at fast operations on Strings, Hashes, Sets, Sorted Sets, Streams, and specialized data structures. In a Java application, commands such as `GET`, `SET`, `INCR`, `HSET`, `ZADD`, and `EXPIRE` are often sufficient to handle simple operations. However, many business requirements take the form **read state → check condition → update one or more keys → return result**.

For example, an ordering service wants to sell the last remaining ticket in inventory:

~~~text
Read remaining tickets: GET event:42:stock
If tickets > 0:
    DECR event:42:stock
    return success
Otherwise:
    return sold out
~~~

If two Java processes execute the sequence above concurrently, both may read that one ticket remains. Then both decrement the counter, driving inventory to `-1`. Each individual Redis command executed atomically, but **the overall multi-command decision was not atomic**.

Some other problems:

- Incrementing a counter only if a quota has not been exceeded, and setting a TTL right when creating the window.
- Deleting a distributed lock key only if the ownership token still matches.
- Transferring one quota unit from a source key to a destination key if the balance is sufficient.
- Updating multiple Redis structures together so that no one observes an intermediate state.
- Performing a version check before writing data to prevent lost updates.

Redis provides **Lua scripting** and **Redis Functions** to place a short, bounded piece of logic **close to where the data resides**. This lesson focuses on the question of **when to do so, what benefits are gained, and where the limits lie**, rather than assuming all business processing should be moved into Redis.

### Learning Objectives

After this lesson, learners can:

1. Identify *check-then-act* operations that suffer from race conditions if split into multiple commands.
2. Distinguish between single-command atomicity, pipelining, transactions, and Lua/Functions.
3. Write short Lua scripts using `KEYS`, `ARGV`, `redis.call`, and `EVAL`.
4. Use stock, quota, and lock-release examples to decide when to execute logic close to data.
5. Understand why an atomic script does **not** automatically roll back and does not turn Redis into a transaction coordinator with external systems.
6. Know the roles of `EVALSHA`, `SCRIPT LOAD`, `FUNCTION LOAD`, and `FCALL`.
7. Design same-hash-slot keys, monitor execution time, configure ACLs, and handle retries with Java.

## 2. What Does Logic Close to Data Mean?

*Logic close to data* (*data-local logic*) means placing processing logic that interacts with Redis keys **on the Redis server side**, rather than sending multiple independent commands over the network and making decisions in the JVM.

Comparison:

~~~text
Approach A — Java orchestrates each command:

Java service                 Redis
     | ---- GET stock ------> |
     | <--- "1" ------------- |
     | [Java checks > 0]      |
     | ---- DECR stock -----> |
     | <--- 0 --------------- |

Approach B — Redis performs check-and-update:

Java service                 Redis
     | ---- EVAL ----------- >|
     |                        | GET stock
     |                        | check condition
     |                        | DECRBY stock
     | <--- result ----------- |
~~~

In Approach B, Java sends parameters and receives the final result; Redis executes the internal logic as an operation that cannot be interleaved by normal Redis commands from other clients.

### Two Main Benefits

**1. Atomicity with respect to the involved Redis state.** Decisions that depend on current state can be checked and updated in a single server-side execution.

**2. Fewer round trips.** A single call to Redis can replace multiple send-command–wait-for-reply cycles between the application and Redis.

### Things Not Automatically Improved

- Long-running scripts can **make Redis slower**, not faster.
- Logic that is hard to test/debug remains hard even when running inside Redis.
- Effects on HTTP, SQL, Kafka, or payment services **do not automatically become atomic**.
- A successful script call does not mean the data is already durable on every replica.
- Scripts do not replace key design, resource bounds, ACL checks, or idempotency handling.

## 3. Single-Command Atomicity vs. Multi-Command Atomicity

In Redis, a command such as:

~~~redis
INCR counter:requests
~~~

is executed by the server as an atomic command with respect to other Redis operations. Two clients calling `INCR` concurrently on the same key will not lose an increment due to a Java-side read–modify–write.

Conversely:

~~~text
GET counter:requests
if value < limit:
    INCR counter:requests
~~~

is not atomic because the two commands are two independent requests.

Two-client example:

| Time | Client A | Client B | Value in Redis |
|---|---|---|---:|
| T0 | `GET quota` → 9 | | 9 |
| T1 | | `GET quota` → 9 | 9 |
| T2 | Checks 9 < 10 | Checks 9 < 10 | 9 |
| T3 | `INCR quota` → 10 | | 10 |
| T4 | | `INCR quota` → 11 | 11 |

The quota was set to 10, yet both clients allowed the request. The bug occurred **not because `INCR` is non-atomic**, but because the condition check was performed **outside the same atomic region** as the increment action.

### Identifying an Operation That Needs Check-and-Act

If a requirement has the form:

~~~text
If [reading one or more keys] satisfies [business condition],
then [write one or more keys],
otherwise [return rejection status].
~~~

immediately ask: *Could another client modify these keys between the read and the write?* If yes, consider a dedicated atomic Redis command, a conditional transaction, or Lua/Functions.

## 4. Not Every Problem Needs Lua

Before writing a script, look for a **built-in Redis command** with the same intent:

| Requirement | Immediately usable | Needs Lua? |
|---|---|---|
| Increment a counter by 1 | `INCR` | Usually no |
| Add a member if absent | `SADD` | Usually no |
| Create a lock token if key does not exist, with TTL | `SET key token NX PX ttl` | Usually no |
| Update a String only when NX/XX condition holds | `SET ... NX/XX` | Usually no |
| Move a member between two Sets | `SMOVE` | Usually no |
| Increment a member's score | `ZINCRBY` | Usually no |
| Delete a key by token if the server has a suitable compare-and-delete command | Version-dependent native API | Consider native first |
| If stock is sufficient, decrement and write an idempotency marker | Multi-step check-and-update | Lua/Function may fit |
| Increment quota only when under limit, with TTL | Dependent multi-step logic | Lua/Function may fit |
| Deduct balance from A, credit B if A has enough | Multiple keys and condition | Lua/Function or dedicated solution |
| Call payment HTTP API then update Redis/SQL | Multiple independent systems | Cannot be solved entirely with Redis Lua |

**Rule:** the simpler a built-in command is, already optimized by Redis and with the right semantics, the more it should be preferred. Writing a script for a single `INCR` usually only increases maintenance cost.

## 5. Lua Scripting and Redis Functions Differ in Code Lifecycle

Redis has two primary approaches for running server-side Lua code:

### Lua Scripting

The application sends Lua source via `EVAL`, or invokes a script already loaded/cached by SHA1 using `EVALSHA`. Scripts usually belong to the application's deployment code.

~~~text
EVAL script numkeys [key ...] [arg ...]
EVALSHA sha1 numkeys [key ...] [arg ...]
~~~

### Redis Functions

The application/operations team loads a named **function library** using `FUNCTION LOAD`; clients invoke a registered function with `FCALL` or `FCALL_RO` where appropriate. Introduced in **Redis 7.0**, Redis Functions have a managed lifecycle, persistence, and deployment model distinct from the script cache.

~~~text
FUNCTION LOAD [REPLACE] <library-source>
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
~~~

| Criterion | Lua via EVAL/EVALSHA | Redis Functions |
|---|---|---|
| Code identifier | Script source or SHA1 | Function name in library |
| Code deployment | Application may send with request; script cache is not persistent | Managed library load/update |
| Calling from Java | `EVAL` or `EVALSHA` | `FCALL` |
| Persistence across restart | Do not rely on script cache as durable code storage | Function libraries are part of Redis state and participate in appropriate persistence/replication |
| Rollout concerns | Must manage script code and `NOSCRIPT` | Library version management and synchronized rollout |
| Call atomicity | Yes | Yes |

**Do not treat Functions as a way to move the entire Java backend onto Redis.** They are suited for relatively short, clear server-side operations focused on Redis data.

## 6. EVAL Syntax and the Role of KEYS/ARGV

Basic invocation:

~~~text
EVAL "<Lua script>" numkeys key1 ... keyN arg1 ... argM
~~~

Inside Lua:

- `KEYS[1]` ... `KEYS[N]` hold the **list of Redis key names** declared at the `key` positions.
- `ARGV[1]` ... `ARGV[M]` hold the **data arguments** of the call.
- Lua table indices **start at 1**, not 0.
- `numkeys` is **the number of keys passed**, not the total argument count and not the number of fields.

Example script returning its input information:

~~~redis
EVAL "return {KEYS[1], ARGV[1], ARGV[2]}" 1 lab:lua:demo "hello" "42"
~~~

The result has three elements in order: key name `lab:lua:demo`, String `hello`, and String `42`.

### Why Does Redis Separate KEYS and ARGV?

Redis needs to know **which keys a script will access**. This is especially important with Redis Cluster, where keys belong to hash slots and multi-key commands typically require the same slot.

Do not hide key names inside `ARGV` just for string-concatenation convenience:

~~~lua
-- Avoid: deriving key names from arbitrary data.
local key = "cart:" .. ARGV[1]
return redis.call("GET", key)
~~~

Replace with:

~~~lua
-- Better: key name is explicitly declared by the caller.
local key = KEYS[1]
return redis.call("GET", key)
~~~

The application determines the exact keys, access permissions, and same-hash-slot eligibility **before calling**. `ARGV` should only carry quantities, limits, tokens, or business parameters.

## 7. redis.call and redis.pcall

Lua scripts call Redis through the server-side API:

~~~lua
local value = redis.call("GET", KEYS[1])
return value
~~~

`redis.call` executes the command and **propagates Redis errors as script errors**, if unhandled. `redis.pcall` returns errors as a value that Lua can inspect:

~~~lua
local reply = redis.pcall("GET", KEYS[1])
if type(reply) == "table" and reply.err then
    return redis.error_reply(reply.err)
end
return reply
~~~

### When to Use Each API?

- `redis.call`: default when an error should fail the operation; shorter, clearer code.
- `redis.pcall`: when you have a policy to handle a specific Redis error and return a structured result.

**Do not use `pcall` to swallow all errors.** If a write command fails after the script has already written another key, returning a fake success hides an inconsistent state. Validate inputs and conditions before writing.

### Return Values Between Redis and Lua

Redis Lua has conversion rules between Redis replies and Lua types. For example, `GET` on a missing key returns `false` inside a script under common defaults; this differs from the String `"false"`. Numbers passed via `ARGV` are **Strings**, so you must call `tonumber` and validate them.

~~~lua
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply("ERR quantity must be a positive integer")
end
~~~

Do not assume `ARGV[1]` is a Lua number just because Java passed `"5"`.

## 8. Case Study 1: Safely Deducting Inventory Under Concurrent Purchases

Suppose Redis stores remaining tickets in a String:

~~~redis
SET lab:lua:event:42:stock 2
~~~

Business requirements:

1. If stock does not exist: return missing-configuration status.
2. If quantity is invalid: reject.
3. If stock is less than quantity: make no changes.
4. If stock is sufficient: deduct once and return the new stock.

A short script:

~~~lua
-- KEYS[1]: stock key.
-- ARGV[1]: quantity to deduct (positive integer string).
local quantity = tonumber(ARGV[1])
if not quantity or quantity ~= math.floor(quantity) or quantity <= 0 then
    return redis.error_reply("ERR invalid quantity")
end

local raw = redis.call("GET", KEYS[1])
if not raw then
    return {-1, -1} -- stock key does not exist yet
end

local stock = tonumber(raw)
if not stock or stock ~= math.floor(stock) or stock < 0 then
    return redis.error_reply("ERR invalid stock value")
end
if stock < quantity then
    return {0, stock} -- insufficient; do not write
end

local newStock = redis.call("DECRBY", KEYS[1], quantity)
return {1, newStock} -- deducted successfully
~~~

In Redis, you must pass the **entire script source** as a single `EVAL` argument (or load the script and call `EVALSHA`). Condensed CLI example using the same logic for one ticket:

~~~redis
EVAL "local n=tonumber(ARGV[1]); if not n or n<=0 or n~=math.floor(n) then return redis.error_reply('ERR bad quantity') end; local raw=redis.call('GET',KEYS[1]); if not raw then return {-1,-1} end; local stock=tonumber(raw); if not stock or stock<0 or stock~=math.floor(stock) then return redis.error_reply('ERR bad stock') end; if stock<n then return {0,stock} end; return {1,redis.call('DECRBY',KEYS[1],n)}" 1 lab:lua:event:42:stock 1
~~~

Script response codes:

| First element code | Meaning | Second element |
|---:|---|---|
| `1` | Deducted successfully | New stock |
| `0` | Insufficient stock | Current stock |
| `-1` | Stock key missing | `-1` |

### Why Is This Example Safer Than GET Followed by DECRBY from Java?

Within a single `EVAL`, Redis performs **reading, checking, and decrementing stock** without interleaving commands from other clients. If two concurrent clients attempt to buy when one ticket remains, only one decrement can satisfy the condition; the other sees the updated stock and is rejected.

**Limitations:** the source/script must be reliably deployed, the key must have the right type, and values must stay within a suitable integer range. Redis uses 64-bit signed integers for commands like `DECRBY`, whereas Lua uses numbers according to Lua runtime rules; for very large numbers, enforce strict bounds to avoid rounding/precision loss and write overflow errors.

## 9. Atomicity Does Not Include Payments or External Databases

Successfully deducting Redis inventory does not mean the customer has paid successfully:

~~~text
Redis: decrement stock from 2 to 1
       |
       v
Payment API: timeout, unclear whether payment was charged
       |
       v
Java: cannot "roll back" the entire system with EVAL
~~~

A Redis script can be atomic with respect to the Redis state it accesses, but it is **not a distributed transaction** across Redis, SQL, Kafka, and payment providers.

When inventory is authoritative data, consider patterns such as:

- Database transactions with inventory constraints.
- Reservations with TTL and compensating state (*compensating action*).
- Outbox/inbox for messages and idempotent retries.
- Using Redis as an accelerator, pre-check, or cache rather than the sole source of truth when high durability/auditability is required.

Moving check-and-update logic into Lua resolves **a race condition in Redis**, not end-to-end correctness of the entire ordering flow.

## 10. Case Study 2: Rate Limiting Requests Within a Window

Suppose an API allows at most 10 requests/minute per user. Naive Java logic:

~~~text
count = GET rate:user:42:minute:123
if count < 10:
    INCR key
    if count == 0: EXPIRE key 60
    allow
else:
    deny
~~~

Two problems:

1. Multiple clients reading count before `INCR` can all allow requests beyond the quota.
2. `INCR` succeeds, but the application crashes before `EXPIRE`, leaving a key that may **never expire**.

A script can combine the logic:

~~~lua
-- KEYS[1] = quota key for the specific user/window.
-- ARGV[1] = positive limit.
-- ARGV[2] = positive TTL (seconds).
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not limit or limit < 1 or limit ~= math.floor(limit)
   or not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply("ERR invalid limit or ttl")
end

local usedRaw = redis.call("GET", KEYS[1])
local used = tonumber(usedRaw or "0")
if not used or used < 0 or used ~= math.floor(used) then
    return redis.error_reply("ERR invalid counter")
end

if used >= limit then
    return {0, used, redis.call("TTL", KEYS[1])}
end

local newUsed = redis.call("INCR", KEYS[1])
local remainingTtl = redis.call("TTL", KEYS[1])
if remainingTtl == -1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end

return {1, newUsed, redis.call("TTL", KEYS[1])}
~~~

Response representation:

~~~text
{allowFlag, counter, remainingTTL}
~~~

The benefit is that a single execution can **check the limit, update the counter, and ensure the key has a TTL**. This is a fixed-window example, not a true sliding window; the window must be clearly encoded in the key name (e.g., by UTC minute) with an appropriate expiration time.

### Remaining Limitations

- If a request is allowed but the client times out and retries, the script may **count the request twice**. Separate idempotency is required if each logical request may only be counted once.
- Fixed windows can exhibit bursts at the boundary between two windows; a token bucket or sliding window may be needed depending on the SLA.
- Lua cannot stop all types of DDoS attacks; rate limiting should also live at gateways and infrastructure protection layers.
- If application clocks are inconsistent, window keys may differ; standardize time sources and time zones.
- If the counter is authoritative data, losing keys due to eviction or failover affects enforcement capability.

**Do not use a complex script if a chosen Redis/native rate limiter or dedicated gateway already meets the requirement.**

## 11. Case Study 3: Releasing a Distributed Lock Only When the Token Matches

To acquire a temporary lock:

~~~redis
SET lab:lua:lock:resource-a "token-abc" NX PX 30000
~~~

`SET ... NX PX` is already atomic for creating the lock and assigning a TTL—no Lua is needed.

However, when releasing the lock, you should not write:

~~~text
GET lockKey
if value == myToken:
    DEL lockKey
~~~

Between `GET` and `DEL`, the lock could expire, another client could acquire it with a new token, and `DEL` from the old client would **accidentally delete the new lock**.

Compare-and-delete script:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Example via `EVAL`:

~~~redis
EVAL "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:resource-a token-abc
~~~

A result of `1` means the script deleted a key holding the matching token; `0` means nothing was deleted.

### Important: Compare-and-Delete Alone Does Not Make a Distributed Lock Perfect

Even when releasing correctly:

- The lock can expire while the worker is still processing work.
- The stale worker may continue writing to the database after a new worker has acquired the lock.
- Some problems require a **monotonically increasing fencing token** validated by the side-effect receiver.
- Under failover/asynchronous replication, the lock model requires further evaluation when safety requirements are very high.

Newer Redis versions provide native commands supporting compare-and-delete, so prefer the target server's native API if it matches the exact semantics needed. The purpose of this example is to understand **why compare-and-delete must be atomic**.

## 12. Race Patterns That Scripts Can Address

| Race pattern | Error-prone sequence | Data-local approach |
|---|---|---|
| Check-then-decrement | `GET stock` then `DECRBY` | Check and deduct in the same script |
| Check-then-increment | `GET used` then `INCR` | Check quota and increment in the same script |
| Compare-and-delete | `GET lock` then `DEL` | Compare token and delete in the same script |
| Conditional multi-field set | `HGET status` then multi-field `HSET` | Check state/version then update |
| Dependent multi-key read/write | `GET A`, `GET B` then `SET A/B` | Script or `WATCH` + transaction |
| Set TTL with update | `INCR` then `EXPIRE` | Combine in script or use command with built-in TTL |

**Do not treat scripts as the only solution.** For optimistic updates or conditional transactions, `WATCH` + `MULTI/EXEC` can be suitable and keeps computation in Java; the choice depends on key count, data volume, contention frequency, and logic simplicity.

## 13. MULTI/EXEC and Pipelining Do Not Automatically Replace Scripts

### Pipelining

Pipelining allows a client to send multiple commands without waiting for each individual response:

~~~text
client -> SET A ... ; INCR B ; EXPIRE C ...
~~~

It reduces round trips, but it does **not** allow the value of a `GET` mid-pipeline to decide server-side whether a third command should execute. A pipeline also does not establish a conditional transaction.

### MULTI/EXEC

~~~redis
MULTI
INCR lab:lua:counter
EXPIRE lab:lua:counter 60
EXEC
~~~

Commands inside a transaction execute sequentially without commands from other clients interleaved. However, commands are queued **before their replies are known**; `MULTI/EXEC` itself does not let you write `if GET stock >= qty then DECRBY stock` as arbitrary server-side logic.

### WATCH + MULTI/EXEC

`WATCH` enables optimistic concurrency control:

~~~text
WATCH stock
GET stock
check on Java side
MULTI
DECRBY stock qty
EXEC
~~~

If a watched key is modified before `EXEC`, the transaction is aborted and the application must **retry**. This can be the right choice when data-dependent logic is complex and conflicts are rare.

| Property | Pipeline | MULTI/EXEC | WATCH + MULTI/EXEC | Lua/Function |
|---|---|---|---|---|
| Reduces round trips | Yes | Partially | Not the primary goal | Yes |
| Group of writes un-interleaved | Not guaranteed for whole group | Yes on EXEC | Yes when EXEC succeeds | Yes |
| Decision based on just-read server value | No | Not directly | Java decides, checks conflict | Yes |
| Conflict handling | Application-dependent | Not resolved automatically | Retry when EXEC aborts | No interleaving inside script |
| Automatic rollback on runtime error | No | No | No | **No** |

## 14. An Atomic Script Does Not Mean Automatic Rollback

A dangerous misconception is "Lua runs atomically, so any error will roll back earlier commands."

In Redis, script atomicity mainly means **no normal Redis command from another client can interleave while the script is running**. Redis does not provide relational-database-style transaction rollback when an operation inside a script fails.

Example:

~~~lua
redis.call("INCR", KEYS[1])
redis.call("LPUSH", KEYS[2], "x") -- may return WRONGTYPE
return 1
~~~

If `KEYS[2]` holds a String, `LPUSH` returns a `WRONGTYPE` error, yet the earlier `INCR KEYS[1]` **is not automatically undone**.

### Design Practices to Reduce Partial-Write Risk

1. Validate arguments and value bounds **before write operations**.
2. Check the types of all involved keys, if possible, before mutating state.
3. Account for whether keys may be missing, expired, or of an unexpected type.
4. Choose an update order whose failure impact is clear.
5. Use `redis.call` so errors surface; do not "swallow" unresolved errors.
6. When complex rollback is required, consider a data store with real transactions or a different state model.

You cannot guarantee that every error (out of memory, wrong type, internal limits, script bugs) is fully prevented just by a few `TYPE` checks beforehand. Error testing and monitoring are required.

## 15. Scripts Run on the Server, So They Must Be Very Short and Bounded

Redis processes a script as an atomic operation relative to other commands, so a long-running script can **block processing of many other tasks** on Redis. This is both the benefit of atomicity and a latency risk.

### What Should Not Be Put in a Script

- Looping over millions of keys just to "clean up all of Redis."
- Heavy cryptographic calculations or algorithms whose complexity grows unboundedly with input.
- Processing huge JSON payloads where Redis lacks a suitable data primitive.
- Scanning `KEYS *` or traversing many undeclared keys.
- Interacting with HTTP services, SQL, the filesystem, or external networks.
- Infinite loops, sleeping, or waiting on locks like a background worker.

The Lua sandbox in Redis only allows supported APIs; it is **not** a general-purpose Lua runtime with arbitrary access to the OS or network.

### Time Limits and SCRIPT KILL

Redis has a warning threshold configuration for long-running scripts (commonly related to `lua-time-limit`), but **do not treat it as a timeout that automatically rolls back any script**. A long script can force other clients to wait. `SCRIPT KILL` can stop a script only under certain conditions, especially when it **has not executed write operations**; if the script has already mutated the dataset, forcing it to stop is not as simple as a rollback.

Therefore, the proper protection is **code review beforehand, input bounds, benchmarking, and tracking p95/p99 latency**. Do not rely on a watchdog to "rescue" scripts with unbounded algorithms.

## 16. Redis Cluster: Keys in One Script Must Share a Hash Slot

In Redis Cluster, a script that accesses multiple keys must respect the **same hash slot** constraint, unless specialized server capabilities allow otherwise. The safe practical design is to declare every key via `KEYS` and place them in the same slot.

Example:

~~~text
stock:event42
reservation:user17
~~~

are not guaranteed to share a slot, even if the business domain says they are related.

Use a **hash tag** when appropriate:

~~~text
stock:{event42}
reservation:{event42}:request-abc
~~~

Two keys with the same substring inside `{...}` are mapped by Redis Cluster to the same hash slot.

~~~text
EVAL <script> 2 stock:{event42} reservation:{event42}:request-abc <args...>
~~~

### Slot Design Notes

- Do not lump all products/tenants into a single tag; this can create a **hot shard**.
- Do not derive key names in Lua from `ARGV` and access undeclared keys.
- Redis Cluster does not create cross-shard transactions simply because a script runs server-side.
- If transferring resources between two entities on different shards is required, use orchestration architecture or revise the key schema.

These rules also apply to `FCALL` when a function uses multiple keys.

## 17. Keep KEYS Strictly for Key Names and ARGV Strictly for Data

Example of an operation with two keys and three arguments:

~~~text
KEYS[1] = stock:{event42}
KEYS[2] = reservation:{event42}:request-abc

ARGV[1] = "2"          -- quantity
ARGV[2] = "1800"       -- marker TTL, seconds
ARGV[3] = "request-abc"
~~~

A key in Redis Cluster is subject to key-pattern ACLs; passing keys in `KEYS` helps both the server and reviewers understand the access scope. Do not embed unvalidated tokens/IDs containing control characters into key names. If a request ID is used to build a key, Java must normalize and bound its length beforehand.

### Do Not Confuse Key Count with Argument Count

~~~redis
EVAL "return {#KEYS,#ARGV}" 2 key:A key:B 12 34 56
~~~

The logical result is `2` and `3`. If you write `numkeys=3`, Redis treats `12` as **the third key name**, altering key/slot constraints and how Lua reads `ARGV`.

## 18. Idempotency: A Script Succeeding Followed by a Client Timeout Is Still a Problem

Suppose Java invokes a stock-decrement script:

~~~text
T0: Java sends EVAL stock-decrement
T1: Redis executes decrement from 3 to 2
T2: Network drops the response
T3: Java receives timeout
T4: Java retries the same request
T5: Redis decrements from 2 to 1
~~~

The script ran atomically **twice**, yet the business only had **one** order. This is why atomicity does not automatically mean **exactly-once** or **idempotency**.

One design approach is using a marker with a request ID:

~~~text
stock:{event42}
reserve:{event42}:req-123
~~~

Within a single script:

1. Check whether the request marker has already been processed.
2. If already processed, return the previously recorded result.
3. Otherwise, check stock and deduct if sufficient.
4. Write the marker with an appropriate TTL in the same execution.

All keys must obey slot constraints; the marker TTL must be long enough for the retry window. Once the marker expires, **the same request ID can be processed again**, so the TTL/dedup store must align with the business contract and primary data source.

### Do Not Build Idempotency from Untrusted Client Tokens

A request ID should be bound to tenant/user/operation, authenticated, and collision-resistant; otherwise callers could reuse someone else's marker or cause confusion between two operation types.

## 19. Check-and-Decrement Example with an Idempotency Marker

This is a **conceptual pattern** for lab use, not a complete payment workflow:

~~~lua
-- KEYS[1]: stock:{event42}
-- KEYS[2]: reserve:{event42}:req-123
-- ARGV[1]: qty (positive integer)
-- ARGV[2]: marker TTL (seconds)
local qty = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not qty or qty <= 0 or qty ~= math.floor(qty) or
   not ttl or ttl <= 0 or ttl ~= math.floor(ttl) then
    return redis.error_reply("ERR invalid qty or ttl")
end

local marker = redis.call("GET", KEYS[2])
if marker then
    return {2, tonumber(marker)} -- replay: recorded result
end

local raw = redis.call("GET", KEYS[1])
if not raw then
    return {-1, -1}
end

local stock = tonumber(raw)
if not stock or stock < 0 or stock ~= math.floor(stock) then
    return redis.error_reply("ERR invalid stock")
end
if stock < qty then
    return {0, stock}
end

local newStock = redis.call("DECRBY", KEYS[1], qty)
redis.call("SET", KEYS[2], tostring(newStock), "EX", ttl)
return {1, newStock}
~~~

It returns `2` when receiving a request whose marker exists, `1` on first stock deduction, `0` when stock is insufficient, and `-1` when stock is uninitialized. The marker stores **stock after deduction** for replay demonstration.

### Production Hardening Points

- Validate and bound `qty`, `ttl`, and `stock` to **Redis's integer range**; simple Lua examples do not replace strict overflow checks at 64-bit boundaries.
- Ensure the marker key has a valid type before writing, so schema errors are not masked.
- Persist request ID/ownership and outcomes durably in an authoritative system when reservations affect money or assets.
- Define mechanisms for reservation cancellation, inventory release, marker expiration, and retries.
- Do not make the marker TTL shorter than the window in which the same logical request may be retried.
- Do not treat a Redis marker as an auditable transaction ledger if Redis is not configured with corresponding durability.

This is a step from **single-operation atomicity** toward **duplicate suppression**, though it does not by itself guarantee end-to-end exactly-once across the whole workflow.

## 20. EVAL and EVALSHA: Optimizing Script Transmission Without Treating Cache as Durable Code Storage

Every `EVAL` call can send the full Lua source:

~~~redis
EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
~~~

Redis supports caching scripts by SHA1. Callers can run:

~~~redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
# Returns the SHA1 of the script body
~~~

Then:

~~~text
EVALSHA <sha1-of-script> 1 lab:lua:counter
~~~

### When Is EVALSHA Useful?

- Scripts are long or called very frequently.
- You want to reduce the source bytes transmitted per call.
- The application already keeps the source and handles reloading when needed.

**Important:** the script cache is not guaranteed permanent code storage. Scripts can disappear from cache after restart/failover, `SCRIPT FLUSH`, or eviction policies in newer Redis versions. Applications must handle `NOSCRIPT` errors by reloading/re-invoking the appropriate source. Redis 7.4 also added LRU eviction for scripts loaded via `EVAL`/`EVAL_RO` in applicable cases; do not rely on a SHA staying present forever on every node.

### Do Not Generate New Script Source Per Request

Wrong:

~~~text
EVAL "return redis.call('INCR', 'counter:user-42') ..." 0
EVAL "return redis.call('INCR', 'counter:user-43') ..." 0
~~~

Changing the source string per user fills the cache with nearly identical scripts and hides key names from `KEYS`. Better:

~~~lua
return redis.call("INCR", KEYS[1])
~~~

Then pass the key in `KEYS[1]`. Script source must be **stable**, separated from per-request data.

## 21. Redis Functions: Organizing Server-Side Logic as Named Libraries

Redis Functions allow defining a library:

~~~lua
#!lua name=counterlib

redis.register_function('incr_checked', function(keys, args)
    local amount = tonumber(args[1])
    if not amount or amount <= 0 or amount ~= math.floor(amount) then
        return redis.error_reply('ERR invalid amount')
    end
    return redis.call('INCRBY', keys[1], amount)
end)
~~~

The source includes the shebang line `#!lua name=counterlib` and `redis.register_function` calls. When loaded with `FUNCTION LOAD`, Redis registers the function named `incr_checked` in library `counterlib`.

### Calling a Function

~~~text
FCALL incr_checked 1 lab:lua:counter 2
~~~

`1` is the key count; `2` after the key name is the amount argument. After a successful library load, eligible clients can invoke the function by name without sending Lua source every time.

### Loading a Library Properly

`FUNCTION LOAD` takes **the entire library source as a single argument**. With a CLI/shell, you can pipe a file via stdin or use a client API to send a multiline string. Do not let the shell turn `#!lua` into a comment or split the source into multiple arguments.

### Library Lifecycle

- Libraries are managed by Redis as part of server state, capable of persistence/recovery via appropriate Redis mechanisms.
- When deploying fixes, manage versions and service dependencies that call the functions.
- `FUNCTION LOAD REPLACE` can replace an existing library; **do not** use it casually in production without verifying cross-version contracts.
- Inspect `FUNCTION LIST`/`FUNCTION STATS` when authorized to check libraries and execution status.
- Redis Functions do not automatically turn every business workflow into a multi-system transaction.

## 22. Read Functions vs. Write Functions

Read-only functions can be declared with an appropriate flag (such as `no-writes`) to allow invocation in read-only contexts with `FCALL_RO` where supported by Redis.

~~~lua
#!lua name=readlib

redis.register_function{
    function_name = 'read_counter',
    callback = function(keys, args)
        return redis.call('GET', keys[1])
    end,
    flags = {'no-writes'}
}
~~~

Call:

~~~text
FCALL_RO read_counter 1 lab:lua:counter
~~~

**Do not** declare `no-writes` on a function that still calls `SET`/`INCR`; the server enforces execution restrictions matching that flag. `FCALL_RO` is not a way to "bypass" ACLs or replication constraints; it denotes pure reads.

If the logic needs to write, call `FCALL` in an allowed context. A function invoked read-only will not be able to execute arbitrary write commands.

## 23. Choosing EVAL vs. Functions in a Java Project

| Application characteristic | EVAL/EVALSHA | Redis Functions |
|---|---|---|
| A few small scripts owned by one service | Easy to integrate | Deployment process may feel heavyweight |
| Multiple services sharing a Redis business operation | Easy for script versions to drift across services | Named libraries aid centralized management |
| Want to deploy logic alongside the Java artifact | Fits well if source is managed in repo | Requires a library deployment step |
| Need stability after failover without depending on script cache | Must implement reload mechanism | Libraries are part of Redis state, though persistence/replication still need verification |
| Need clear review and version management | Can manage SHA/source | Should use library versioning and rollout/canary |
| Want to change logic without changing client call | Can manage SHA in an app registry | Function name stays stable if contract is preserved |
| Redis server prior to 7.0 | Lua scripting generally available | Functions unavailable |

There is no one-size-fits-all choice. **Logic scope, ownership, deployment workflow, version compatibility, and operational requirements** matter more than which API is shorter.

## 24. Lua in Redis Is Not a Multithreaded App or Background Service

Lua/Functions execute per call inside Redis, not as an independent background daemon pulling jobs like a Java worker.

- Redis scripts do not listen on HTTP or open sockets to external APIs.
- Scripts do not have separate worker threads to run long CPU-heavy computations without affecting the server.
- You do not need a "lock inside Lua" to prevent other Redis clients from interleaving in the same run; script atomicity handles that.
- Do not make a script wait for new events like a continuous consumer; use Redis Streams, consumer groups, and Java workers when appropriate.
- Do not expect scripts to directly access the filesystem or application runtime state.

### Drawing the Right Processing Boundary

~~~text
Java / application:
    authenticate user
    validate business request
    choose keys and argument values
    handle payment / SQL / external APIs
    retry with idempotency and audit

Redis Lua / Function:
    read relevant Redis keys
    check short deterministic conditions
    atomically update bounded Redis state
    return compact result
~~~

This split leverages each system's strengths: Java orchestrates long business flows and integrations; Redis keeps short conditions tightly coupled to its own state.

## 25. Consistency, Replication, and Durability

Within a single `EVAL`/`FCALL`, Redis mutations execute in script order. However, **atomicity, consistency, isolation, and durability** must not be conflated:

| Aspect | What a Redis Script/Function provides | What it does not automatically guarantee |
|---|---|---|
| Atomicity with client commands | No other client command interleaves during execution | Rollback if the script errors after writing |
| Isolation for Redis state | External commands do not observe intermediate states of a normal run | Transactions with systems outside Redis |
| Durability | Executes writes according to Redis mechanisms | AOF fsync/backup on all nodes immediately upon returning OK |
| Replication | Write effects are fed into Redis replication | Every replica always synchronized instantaneously |
| Exactly-once | Idempotency can be built with markers and designed keys | Infinite replay protection if markers expire or are lost |

Modern Redis versions replicate the **write effects** of scripts/functions in applicable configurations; this is an implementation detail to verify per version, not a reason to rely on non-deterministic state or call restricted operations.

If the application uses read replicas, it may observe **stale data** after a script runs on the primary. When strict read-after-write is required, choose the appropriate read path and consistency mechanism; do not expect an asynchronous replica to immediately return new data.

## 26. Common Data Errors with Scripts

| Error | Cause | Mitigation |
|---|---|---|
| `NOSCRIPT` | SHA no longer in script cache on the receiving node | Reload script/`EVAL`, handle cache per node |
| `WRONGTYPE` | Key holds an incompatible data type | Check schema/`TYPE` before writing, handle bad data |
| `CROSSSLOT` | Script/function accesses keys in different hash slots | Use proper hash tags or redesign |
| `NOAUTH` / `NOPERM` | Unauthenticated/ACL lacks script, command, or key permissions | Fix least-privilege permissions appropriately |
| Script timeout in Java | Slow script, network issue, or client timeout | Treat outcome as unknown; retry with idempotency |
| Negative counter | Check and write split across commands or invalid input | Combine check-and-update, validate numbers |
| Stock deducted twice | Request retried after timeout | Durable marker/idempotency per contract |
| Script finishes but key lacks TTL | Logic forgot `EXPIRE` or took wrong branch | Put TTL into controlled operation and test |
| One key changed while script reported error | Runtime error after a write operation | Do not assume rollback; review order/types and reconcile |
| Sudden Redis latency spike | Script iterates over huge data volume | Bound inputs, optimize/offload compute from Redis |
| Function unavailable after restart | Not deployed/persisted/failed over properly | Check `FUNCTION LIST` and deployment/backup flow |

Do not delete production data to "fix" `WRONGTYPE`; identify the key owner, why the wrong type was written, migration, and recovery steps.

## 27. Java Lettuce: Calling EVAL with a Fixed Script

Lettuce lets you invoke Lua scripts directly. The example below only illustrates **atomic check-and-decrement** on a test key, without payment handling:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisAtomicStockDemo {
    // Do not concatenate request ID or user input into script source.
    private static final String DECREMENT_IF_ENOUGH =
        "local qty=tonumber(ARGV[1]); " +
        "if not qty or qty<=0 or qty~=math.floor(qty) then " +
        "  return redis.error_reply('ERR invalid qty') end; " +
        "local raw=redis.call('GET',KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local stock=tonumber(raw); " +
        "if not stock or stock<0 or stock~=math.floor(stock) then " +
        "  return redis.error_reply('ERR invalid stock') end; " +
        "if stock<qty then return 0 end; " +
        "redis.call('DECRBY',KEYS[1],qty); return 1;";

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String stockKey = "lab:lua:java:event42:stock";

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Use only on the lab key owned by this example.
            redis.set(stockKey, "2");

            Long first = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );
            Long second = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );
            Long third = redis.eval(
                DECREMENT_IF_ENOUGH,
                ScriptOutputType.INTEGER,
                new String[] {stockKey},
                "1"
            );

            System.out.println("first=" + first);   // 1
            System.out.println("second=" + second); // 1
            System.out.println("third=" + third);   // 0, insufficient
            System.out.println("stock=" + redis.get(stockKey)); // "0"
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Reading the Example

- `ScriptOutputType.INTEGER` tells Lettuce to decode the Lua result as an integer.
- `new String[]{stockKey}` is `KEYS`; `"1"` after it is `ARGV[1]`.
- The script source is constant and contains no per-request data.
- `redis.eval` is **one call** to Redis even though the script performs multiple internal operations.
- Upper bounds on `qty`/`stock` are needed in production to avoid Lua precision loss/Redis integer overflow at extremes.

In practice, you also need ACL/TLS connections, timeouts, idempotent retries, failover handling, and separation of Redis errors from business rejections.

## 28. Java Lettuce: Distinguishing Business Outcomes from Redis Call Errors

In a real system, the method calling the script should return a clear result type:

~~~java
enum StockStatus {
    OK,
    OUT_OF_STOCK,
    NOT_INITIALIZED
}

record StockResult(StockStatus status) {}

static StockResult fromLuaCode(long code) {
    return switch ((int) code) {
        case 1  -> new StockResult(StockStatus.OK);
        case 0  -> new StockResult(StockStatus.OUT_OF_STOCK);
        case -1 -> new StockResult(StockStatus.NOT_INITIALIZED);
        default -> throw new IllegalStateException("Unknown Lua result: " + code);
    };
}
~~~

This is a modern Java example (requires Java support for `record` and switch expressions). Do not collapse error categories:

- `0` from the script can mean a **valid business rejection**.
- A Redis exception from `NOPERM`, `WRONGTYPE`, timeout, broken network, or script bug means **the call did not complete as expected**.
- After a timeout, the execution outcome may be **unknown** because the server might have finished writing while the reply was lost.

When an API returns HTTP responses, do not turn every Redis error into HTTP 400 "out of stock." Have an error-mapping policy, safe logging, and state reconciliation.

## 29. Where Should Lua Source Live in the Deployment Pipeline?

Although this lesson only writes Markdown documentation, real projects typically keep Lua sources in the **application source repository** with:

- Clear script/library names and versions.
- Tests for success, error, missing key, wrong type, boundary, and retry cases.
- Fixed contracts for `KEYS`, `ARGV`, and result codes.
- ACL/keyspace/Cluster reviews.
- Script benchmarks on representative data distributions.
- Upgrade/migration plans.

Do not let a script exist only inside a production terminal session. With Redis Functions, have a controlled `FUNCTION LOAD` deployment step, version tracking, and rollback support.

### Sample Script Contract

~~~text
Operation: reserveTicketV1
KEYS[1]: event stock key
ARGV[1]: quantity (positive integer; 1..100)
Reply:
  1  -> reserved
  0  -> insufficient stock
 -1  -> stock key missing
Errors:
  invalid args, wrong type, numeric overflow, ACL/connection
Atomic boundary:
  only Redis state for declared keys on same node/slot
Idempotency:
  NOT PROVIDED by V1; caller must avoid blind retry
~~~

Such a contract allows the Java caller and Redis code to be tested independently, avoiding situations where "returning `0` means different things to different service versions."

## 30. Concurrency Testing Is Mandatory for Check-and-Act

A single-threaded test:

~~~text
stock=1
call reserve -> success
call reserve -> reject
~~~

does not prove a script prevents race conditions. Include concurrent tests:

~~~text
stock = 100
N = 500 concurrent attempts, each requesting 1 ticket

Expected:
  exactly 100 successes
  400 valid rejections
  final stock = 0
~~~

Without infrastructure failures, a correct script satisfies those invariants. Similarly for quota, test that accepted requests never exceed the window limit; for compare-and-delete, test that an old token cannot delete a newer lock.

### Additional Error Cases to Test

1. Missing key, wrong key type.
2. `qty = 0`, negative, non-numeric, out-of-range values.
3. Client timeout **after** Redis may already have processed the request.
4. Redis failover/restart and script cache loss (`NOSCRIPT`).
5. Two keys in the same slot vs. different slots in Redis Cluster.
6. An external Redis command trying to read while the script is updating; it must not see mid-script state.
7. A write command inside the script failing after an earlier write: do not assume rollback.
8. Large key/entry counts: does the script exceed the latency budget?

Do not run heavy load tests against a Redis instance serving real users.

## 31. Performance Observability and Script Blocking Issues

Key operational metrics:

| Metric | Purpose |
|---|---|
| p50/p95/p99 latency per script/function | Detect performance regressions |
| Invocation count, business rejection rate | Understand load and invariants |
| Error rate by `NOSCRIPT`/`WRONGTYPE`/`CROSSSLOT`/`NOPERM` | Classify deployment and schema errors |
| Number of involved keys, data sizes | Estimate script work |
| CPU/Redis latency spikes | Detect overly heavy scripts |
| Client timeouts and reconnects | Detect unknown execution states |
| Failover, replication lag, persistence | Assess data after incidents |
| Library/function load frequency | Track rollouts and versions |

In an authorized environment:

~~~redis
INFO stats
INFO commandstats
SLOWLOG GET 10
LATENCY LATEST
FUNCTION STATS
~~~

Some observability commands may be unavailable or ACL-restricted depending on version; do not alter production configuration solely to gain extra debug info. `SLOWLOG` typically measures server-side execution time exceeding a threshold and does not include full network round trips or Java pool wait time.

### Do Not Use SCRIPT KILL as a Normal Operational Tool

If a script regularly runs longer than desired, fix the logic or bound the inputs. `SCRIPT KILL` is an emergency incident action with strict limits, not a standard cancellation mechanism for any script that has already started writing.

## 32. ACL and Security for Scripts/Functions

When using Lua or Functions, executed commands can access **real Redis data** according to the keys and permissions of the calling context. An overly open script invocation path can become an avenue for operations an application should normally never perform.

Principles:

1. Apply **least-privilege ACLs** on commands and key patterns.
2. Only allow authorized callers to run managed scripts/functions.
3. Never automatically accept Lua source submitted by HTTP users.
4. Never let user input arbitrarily choose key names or tenants.
5. Validate quantities, timeouts, string sizes, and operation types.
6. Do not print lock tokens, sensitive IDs, or full user data into logs.
7. Protect transport with TLS/secrets appropriate to the deployment.
8. Gate `FUNCTION LOAD REPLACE` deployments because they replace code potentially shared across multiple services.

### Script Injection Differs from Query Injection

If Java builds Lua source directly from user-supplied values:

~~~text
lua = "return redis.call('SET','" + userKey + "', '" + value + "')"
~~~

users can influence **the Lua code itself** rather than just data. The right approach is keeping source constant:

~~~lua
return redis.call("SET", KEYS[1], ARGV[1])
~~~

and passing keys/values via `KEYS`/`ARGV` after validation. This also improves script caching and simplifies access review.

## 33. When Should Logic NOT Be Placed Close to Data?

Lua/Functions are usually **unsuitable** when:

- Multiple external APIs must be called or multi-minute workflows orchestrated.
- Heavy CPU processing such as machine learning inference or image processing is needed.
- Millions of keys must be scanned, especially across a multi-shard Redis Cluster.
- Business logic requires exact transactional rollback across SQL and Redis as a single unit.
- Long error handling, email sending, payment calls, or object-storage writes are involved.
- A built-in command is already atomic and simple enough.
- Code must run continuously like a daemon/event consumer.
- The write path involves huge key counts that block Redis for too long in one call.
- Step-by-step audit/replay and complex rollback beyond Redis's capabilities are needed.

In these cases, choose a Java service, message consumer, database transaction, Redis Streams, job worker, or suitable analytics system.

### Example That Should Not Go into Lua

~~~text
1. Read 100,000 orders from Redis.
2. Call the payment API for each order.
3. Update SQL after each payment.
4. On failure, sleep 30 seconds and retry.
~~~

This is an **application/worker** workflow, not a Redis script. You may use a small script inside the workflow (e.g., check-and-reserve), but do not put the whole workflow into Redis.

## 34. Practice Exercise A — Identifying a Race Condition

Suppose two clients simultaneously execute:

~~~text
GET lab:lua:stock
if stock > 0:
    DECR lab:lua:stock
~~~

Initially:

~~~redis
SET lab:lua:stock 1
~~~

**Question:** Can both clients allow the purchase and drive stock negative?

**Answer:** Yes, because both can read `1` before either client decrements. Express the logic with `EVAL` taking one `KEYS[1]` and the quantity from `ARGV[1]`. Checking and decrementing must live in **the same script**.

## 35. Practice Exercise B — When Only Native Commands Are Needed

For three requirements:

1. Increment a product's view count.
2. Create a lock token if the key does not exist, expiring after 30 seconds.
3. Delete the lock only if the current token matches the worker's token.

**Suggested Answer:**

1. Use `INCR`; no Lua needed.
2. Use `SET key token NX PX 30000`; no Lua needed.
3. Use atomic compare-and-delete: a Lua script, or a native command with equivalent semantics if the running Redis version supports it.

Explain why doing everything in scripts can add complexity with no benefit.

## 36. Practice Exercise C — KEYS, ARGV, and Key Count

Run in a lab:

~~~redis
EVAL "return {KEYS[1],ARGV[1],ARGV[2]}" 1 lab:lua:sample hello 42
~~~

**Expected:** a three-element reply array: the key name, `hello`, `42`.

**Question:** If `1` is changed to `2` without changing the remaining arguments, how will Redis interpret them?

**Answer:** `hello` becomes the second key, and `42` becomes `ARGV[1]`. Thus a wrong `numkeys` count skews the key/arg contract and causes errors on Redis Cluster.

## 37. Practice Exercise D — Atomic Script Without Rollback

On a lab Redis instance:

~~~redis
SET lab:lua:rollback:count 0
SET lab:lua:rollback:wrongtype text
~~~

Then:

~~~redis
EVAL "redis.call('INCR',KEYS[1]); redis.call('LPUSH',KEYS[2],'x'); return 1" 2 lab:lua:rollback:count lab:lua:rollback:wrongtype
~~~

**Expected:** the script returns a `WRONGTYPE` error on `LPUSH`, yet the earlier counter **was incremented**. Run:

~~~redis
GET lab:lua:rollback:count
~~~

to verify. Do not run this exercise on production data.

**Takeaway:** atomicity does not equal rollback. Check data types and arguments before modifying multiple keys.

## 38. Practice Exercise E — Fixed-Window Rate Limiter

Design a script with:

~~~text
KEYS[1] = lab:lua:rate:user42:minute-001
ARGV[1] = "3"   -- maximum three requests
ARGV[2] = "60"  -- 60-second TTL
~~~

Call the script four times in one window:

~~~text
Call 1: allow=1, counter=1
Call 2: allow=1, counter=2
Call 3: allow=1, counter=3
Call 4: allow=0, counter=3
~~~

**Question:** If using two independent commands `INCR` then `EXPIRE`, what is the risk if Java crashes between them?

**Answer:** The key could end up with no TTL. With a script, quota checking, writing, and setting the TTL can be combined into one execution.

## 39. Practice Exercise F — Redis Cluster and Hash Tags

Suppose a script wants to update:

~~~text
stock:event42
reservation:req123
~~~

Are the two keys guaranteed to be in the same slot?

**Answer:** No. Proposed keys:

~~~text
stock:{event42}
reservation:{event42}:req123
~~~

Then pass **both keys** through `KEYS`. Explain why all events should not be grouped under `{all-events}`: it can create a hot shard.

## 40. Practice Exercise G — Retries and Idempotency

Scenario:

~~~text
Stock = 5
Java sends decrement-1 script
Redis decrements to 4
Network drops response, Java times out
Java retries the exact same script
Stock becomes 3
~~~

**Question:** Was the script atomic? Did it guarantee an order deducts only once?

**Answer:** Each execution was atomic, but **the logical request ran twice**. Design a request-ID marker and check both the marker and stock in a single script. Specify the marker TTL, same-slot key condition, and limitations if the marker expires.

## 41. Practice Exercise H — Functions and Deployment Contract

Define a function:

~~~lua
#!lua name=labmath
redis.register_function('read_plus_one', function(keys, args)
    local n = tonumber(redis.call('GET', keys[1]) or '0')
    if not n then return redis.error_reply('ERR not numeric') end
    return n + 1
end)
~~~

**Tasks:**

1. Show how to pass the entire source as one argument to `FUNCTION LOAD`.
2. Show the call `FCALL read_plus_one 1 lab:lua:number`.
3. Explain why a read-only function can be designed with the `no-writes` flag and `FCALL_RO` on supported versions.
4. Describe how to deploy the library to a new environment and track versions.

Do not let function source exist only in a terminal session without a versioning/rollback process.

## 42. Practice Exercise I — Designing a Multi-System Transaction

Requirement:

~~~text
Reserve 1 ticket in Redis
Call payment gateway
Write order to PostgreSQL
Emit order-confirmed event
~~~

**Question:** Can all steps be placed inside Redis Lua?

**Answer:** No. Lua is not a mechanism for invoking or coordinating HTTP, SQL, or Kafka from Redis as a guaranteed multi-system transaction. Separate a short check-and-reserve step in Redis, orchestrate in Java/services, and use idempotency, reservation states, DB transactions/outbox, and compensating actions as required.

## 43. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Every Redis command is atomic, so any GET then SET sequence is atomic." | Only each individual command is atomic; check-then-write has a race between commands. |
| "A pipeline is like a transaction." | Pipelining optimizes command transport; it does not provide atomic check-and-act. |
| "MULTI/EXEC lets you write if/else based on GET within the same transaction." | Commands are queued upfront; for conditions, use WATCH/retry or a script. |
| "If a script errors, Redis rolls back earlier commands." | There is no automatic rollback for writes executed before an error. |
| "Lua runs close to data so it is always fast." | Long scripts can block Redis and increase system-wide latency. |
| "SCRIPT KILL always stops and rolls back any script." | It has limitations, especially once the script has written data. |
| "ARGV is understood by Redis as a number if Java sends numbers." | Arguments arrive as strings; Lua must parse and validate them. |
| "Key names can be hidden in ARGV to avoid CROSSSLOT." | Violates the key contract and does not solve slot constraints. |
| "Any keys used in Lua automatically work across shards." | Redis Cluster requires same hash slot for multi-key operations. |
| "EVALSHA means the script always survives restarts." | The script cache can be lost or evicted; handle NOSCRIPT. |
| "Functions are just SHA script cache with friendlier names." | Function libraries have a dedicated management and persistence lifecycle. |
| "A successful script means data is fsynced to all replicas." | Atomicity differs from durability and replication. |
| "Retrying an atomic script is always safe." | One logical request can apply twice; idempotency is required. |
| "SET NX PX needs Lua to be atomic." | Redis already provides native conditional creation with TTL. |
| "Compare-and-delete lock means a worker always owns the resource." | Locks can expire; fencing tokens or side-effect checks may be needed. |
| "Redis Lua can call a payment API and roll back SQL." | It is not a runtime, network client, or transaction coordinator for external systems. |
| "The script cache is the only place Lua source needs to live." | Source must be managed and versioned in the application deployment process. |
| "With Functions, all Java business logic should live in Redis." | Only short logic tightly bound to Redis state belongs on the server. |

## 44. Pre-Production Checklist for Lua/Functions

- [ ] Is there already a **built-in Redis command** that performs the required atomic operation?
- [ ] Is the operation truly a read–check–write on Redis, rather than a multi-system workflow?
- [ ] Are invariants and success/rejection/error branches clearly defined?
- [ ] Is every Redis key passed via `KEYS` and every argument via `ARGV`?
- [ ] Are types, counts, value ranges, and overflows checked before writing?
- [ ] Does the script bound CPU, key/entry counts, and data sizes?
- [ ] Have you accounted for the fact that errors after a write do not auto-rollback?
- [ ] In Redis Cluster, are all related keys guaranteed to share the same hash slot?
- [ ] Have concurrency tests been run with multiple parallel clients?
- [ ] Are unknown-outcome timeouts and idempotent retries handled?
- [ ] Are double-counting and double-decrementing prevented on callbacks/replays?
- [ ] Is `NOSCRIPT` handled after failover/restart/eviction if using `EVALSHA`?
- [ ] For Functions, are library name/version, deploy, rollback, and existence checks in place?
- [ ] Are ACL/TLS policies configured and raw Lua source from HTTP users disallowed?
- [ ] Are outcome codes logged without logging sensitive secrets/tokens?
- [ ] Are p95/p99 latency, `SLOWLOG`, CPU, and shard load measured?
- [ ] Do TTL, retention, eviction, and persistence match the updated data?
- [ ] If SQL/Kafka/payment is involved, are transactions/idempotency/outbox/saga or compensation in place?
- [ ] Is read replica lag distinguished from primary values?
- [ ] Is the contract documented for `KEYS`, `ARGV`, reply codes, and error states?

## 45. Summary

Data-local logic in Redis solves an important class of problems: **multiple conditional commands depending on current state that must execute as one unit**. If a Java application reads stock/quota/locks and decides to write in a separate command, concurrent clients can cause race conditions. Lua via `EVAL`/`EVALSHA` or Redis Functions via `FCALL` lets you place **short checks and Redis state updates** inside one server-side execution.

The main benefits are **atomicity over Redis state** and fewer round trips; the limits are **no rollback when a script errors after writing**, potential blocking of Redis if long-running, no transactions across SQL/HTTP/Kafka, and no automatic retry/exactly-once guarantees. Redis Cluster imposes hash-slot requirements; TTL, ACL, replication, persistence, and `NOSCRIPT` errors must also be designed for.

The selection principle is: **use built-in commands when sufficient; use WATCH/MULTI when optimistic concurrency fits; use Lua/Functions for short, bounded, well-tested check-and-act logic; let Java and dedicated transactional systems orchestrate long workflows.** This boundary keeps correctness where data is protected without turning Redis into a home for all business logic.

## References

- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) — EVAL, KEYS/ARGV, atomicity, and scripting.
- [Redis — Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/) — function libraries, FCALL, and code lifecycle.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/) — syntax and key requirements.
- [Redis — EVALSHA](https://redis.io/docs/latest/commands/evalsha/) — script cache and NOSCRIPT.
- [Redis — FCALL](https://redis.io/docs/latest/commands/fcall/) — invoking registered functions.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — MULTI/EXEC and WATCH.
- [Redis — Distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — ownership tokens, atomic release, and lock limitations.
