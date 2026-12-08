# Ensuring Atomicity and Avoiding Server-Blocking Costs in Redis Lua and Functions

## 1. From an Atomic Command to an Atomic Business Workflow

Redis is a high-speed key–value data system supporting Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, replication, clustering, and Java integration. In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, when a system merely needs to increment a counter, a single `INCR` command usually suffices. However, a real workflow may need to:

- Check quota balance and deduct it only if sufficient.
- Verify the lock owner before deleting a distributed lock.
- Set a new value **and** configure its TTL in one unit of work.
- Conditionally update several fields in the same Hash.
- Ensure an already-processed event does not increment a counter a second time.

If a Java application sends separate commands, Redis can execute commands from other clients in between, creating a race condition. Lua scripting and Redis Functions let you pack multiple check–update steps into **a single execution on Redis**.

However, because a script or function holds continuous execution over the involved Redis commands, a long loop, scanning millions of keys, or processing too many items can **slow down every other client served by the same Redis server/shard**.

> Core lesson: **Redis Lua guarantees that commands inside one script are not interleaved by other commands; it does not guarantee writes roll back when the script errors, and it is not free in terms of CPU/latency.**

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish atomicity, isolation, rollback, durability, and idempotency.
2. Explain why `GET` then `SET` from Java has a race, whereas a single `INCR` or appropriate script avoids it.
3. Use `EVAL`, `EVALSHA`, `SCRIPT LOAD`, `FCALL`, and `FUNCTION LOAD` following their contracts.
4. Structure `KEYS`, `ARGV`, `redis.call`, and `redis.pcall`, validating errors before writing.
5. Understand that a failing script **does not auto-rollback** earlier writes.
6. Recognize server-blocking costs, `lua-time-limit`, `BUSY`, `SCRIPT KILL`, and `FUNCTION KILL`.
7. Design scripts with bounded work, input limits, and minimal internal Redis commands.
8. Apply these concepts with Java, retries/idempotency, Redis Cluster, TTL, and failover.

## 2. Commonly Confused Terms

| Term | Question it answers | How Redis Lua/Functions support it |
|---|---|---|
| **Atomic execution** | Can other clients see intermediate states? | No; the script runs seamlessly on the executing server |
| **Isolation between commands** | Can another command interleave inside the script? | No, within a single script invocation |
| **Rollback** | On a mid-script error, are prior writes restored? | **Not automatically** |
| **Durability** | Are writes guaranteed to survive power loss/failover? | Depends on AOF/RDB/replication and deployment |
| **Idempotency** | Does retrying the same request repeat the effect? | Must be designed separately |
| **Liveness/latency** | Can the server serve other clients promptly? | Long scripts **can block** |
| **Distributed atomicity** | Do updates across shards/DBs form one transaction? | One script alone does not solve this |

Thus, the promise "Lua is a transaction" holds only if understood as **no command interleaving and atomic Redis read/write within one execution**. It does **not** carry full relational-database ACID properties, especially regarding rollback.

### 2.1. A Single Redis Command Is Already Atomic

```bash
redis-cli SET lab:lua:views 0
redis-cli INCR lab:lua:views
redis-cli INCRBY lab:lua:views 5
redis-cli GET lab:lua:views
```

`INCR` is already an atomic increment command. Do not write a script merely to wrap an `INCR` when there is no additional logic. Likewise, `SET key value NX PX milliseconds` solves most "set only if absent, with TTL" needs in **one command**, without Lua.

### 2.2. Race Condition with Application-Side GET/SET

Suppose `lab:lua:stock=1` and two workers both want to place an order:

```text
Worker A                         Redis                           Worker B
   |                              |                               |
   |-------- GET stock ---------->|                               |
   |<------------- 1 -------------|                               |
   |                              |<---------- GET stock ---------|
   |                              |------------- 1 -------------->|
   |   A decides stock available  |        B decides stock ok     |
   |-------- SET stock 0 -------->|                               |
   |                              |<--------- SET stock 0 --------|
   |                              |                               |

Both workers believe the order was confirmed, yet final stock is 0.
```

A non-negative stock value **does not prove correctness**: two orders were accepted when only one item existed. Checking and deducting must be placed inside one atomic operation, such as a check-and-deduct Lua script or a transaction/constraint in the primary data store.

## 3. Comparing Single Commands, MULTI/EXEC, WATCH, Lua, and Functions

| Mechanism | Read then check condition inside same logic? | Can another client interleave between steps? | Auto-rollback on runtime error? | Notes |
|---|---|---|---|---|
| Single command `INCR`, `SET NX PX` | Per built-in command conditions | No | N/A for multi-step | Simple and usually fastest |
| `MULTI` / `EXEC` | Cannot put client branching between queued commands | Queued commands run back-to-back | **No** | Runtime errors do not undo successful commands |
| `WATCH` + `MULTI/EXEC` | Yes, client-side logic with optimistic concurrency | Yes before EXEC, though WATCH detects changes to watched keys | **No** | Requires bounded retries on transaction abort |
| `EVAL` / `EVALSHA` | Yes, conditions inside Lua | **No** while script runs | **No** | Overly long scripts block the server |
| Redis Functions `FCALL` | Yes, server-side logic | **No** while function runs | **No** | Function libraries are managed/persisted; still block if long |

### 3.1. MULTI/EXEC Is Not Server-Side If-Else

```redis
MULTI
INCR lab:lua:counter
EXPIRE lab:lua:counter 60
EXEC
```

Commands are queued and executed as one transaction on `EXEC`. Other clients cannot interleave between commands inside `EXEC`. However, the client cannot read the `INCR` result **between two queued commands** and decide whether to enqueue `EXPIRE` based on it; reply-dependent logic needs a different mechanism.

Redis does not roll back successful writes if a command inside `EXEC` hits a runtime error (e.g., `WRONGTYPE`). Do not confuse queuing/`EXEC` grouping with an undo feature.

### 3.2. WATCH Is an Optimistic Check

With `WATCH lab:lua:stock`, a client can read stock, compute, and run `MULTI`/`EXEC`. If another client modifies the watched key before `EXEC`, the transaction aborts and the application retries per policy.

Drawback: multiple round trips and heavy retries under high contention. Lua consolidates logic on the server and avoids client read–compare–write loops; in return, scripts must stay very short.

### 3.3. Redis Functions Do Not Increase Atomicity

Redis Functions (supported since Redis 7.0) package logic into Lua libraries loaded and invoked by name. `FCALL` executes atomically in the exact same sense as scripts—it is **not "more atomic" than `EVAL`**. Choose Functions when you need better code management, rollout, and versioning, not to make a server-blocking loop safe.

## 4. EVAL and the Structure of a Redis Lua Script

Syntax:

```text
EVAL script numkeys [key ...] [arg ...]
EVALSHA sha1 numkeys [key ...] [arg ...]
```

- `script`: Lua source sent to the server.
- `numkeys`: count of keys listed immediately after it.
- `KEYS[1]`, `KEYS[2]`…: declared Redis keys.
- `ARGV[1]`, `ARGV[2]`…: non-key data such as quantities, request IDs, timestamps…
- `redis.call(command, ...)`: executes a Redis command and raises a Lua error if it fails.
- `redis.pcall(command, ...)`: executes a command and returns any error as a value for the script to handle.

Simple example:

```bash
redis-cli EVAL "return redis.call('INCR', KEYS[1])" 1 lab:lua:counter
```

Equivalent Lua snippet:

```lua
-- KEYS[1] = counter key name
return redis.call('INCR', KEYS[1])
```

### 4.1. Do Not Hide Keys in ARGV

**Avoid:**

```lua
-- ARGV[1] is a Redis key name: violates the script key management contract.
return redis.call('GET', ARGV[1])
```

**Prefer:**

```lua
-- KEYS[1] was listed in EVAL's numkeys.
return redis.call('GET', KEYS[1])
```

Redis needs to know which keys a script touches to check slots, route requests, and enforce scripting contracts. In Redis Cluster, declaring `KEYS` properly is **still insufficient** if the keys sit in different hash slots unsupported by a single-node script; design them to share a slot.

### 4.2. Lua Indices Start at 1

Lua tables use 1-based indexing for lists:

```lua
local key = KEYS[1]
local quantityText = ARGV[1]
```

Do not use `KEYS[0]` or `ARGV[0]` out of habit from Java arrays. Key/argument order is part of the API contract and should be unit tested.

### 4.3. How Subcommands Return Errors

```lua
local a = redis.call('GET', KEYS[1]) -- errors throw a Lua error
local b = redis.pcall('GET', KEYS[2]) -- errors return a Lua error object
if type(b) == 'table' and b.err then
    return redis.error_reply('second GET failed: ' .. b.err)
end
return a
```

`redis.pcall` **does not enable rollback**; it merely lets you detect and handle a Redis error without immediately aborting the Lua script. When an earlier command already wrote data and a later one fails, continuing vs. returning an error must be explicitly designed.

## 5. Canonical Example: Atomic Conditional Quota Deduction

Problem: Each user has remaining usage credits. A request consuming `amount` is accepted only if the quota balance is greater than or equal to `amount`.

**Contract:**

- `KEYS[1]`: Redis String holding remaining quota as a non-negative integer.
- `ARGV[1]`: `amount`, a bounded positive integer.
- Returns `-1` if quota is insufficient.
- Returns **remaining** quota on success.
- If the key is missing, wrong type, or `amount` is invalid, returns an error **without writing**.

Script:

```lua
-- consume_quota.lua (illustrative contents; no separate file required)
local key = KEYS[1]
local amount = tonumber(ARGV[1])

-- Bound amount to keep arithmetic safely within Lua's numeric range for demonstration.
if not amount or amount < 1 or amount > 1000000
   or amount % 1 ~= 0 then
    return redis.error_reply('ERR invalid amount')
end

-- Check type and data before write operations.
local keyType = redis.call('TYPE', key).ok
if keyType ~= 'string' then
    return redis.error_reply('ERR quota key must be string')
end

local raw = redis.call('GET', key)
local current = tonumber(raw)
if not current or current < 0 or current % 1 ~= 0
   or current > 1000000000 then
    return redis.error_reply('ERR invalid quota state')
end

if current < amount then
    return -1
end

local remaining = current - amount
redis.call('SET', key, tostring(remaining), 'KEEPTTL')
return remaining
```

**Note:** the script requires the key to exist with `TYPE` string; this is a **fail-closed** policy, never assuming a missing key has 0 quota. `SET ... KEEPTTL` preserves an existing TTL if present; if a key must live forever or have a specific TTL, define that in the domain instead of accidentally stripping TTLs.

### 5.1. Execution Path

```text
quota:alice = "2"
request A amount=2
request B amount=1

A starts script:
  read 2 -> 2 >= 2 -> set 0 -> return 0
B runs afterward:
  read 0 -> 0 < 1 -> return -1

In no case can both read 2 during A's script execution.
```

If B runs first, B consumes 1, and A subsequently lacks 2 and fails. **Execution order** decides which request succeeds, yet total quota is never overused as long as all writes go through the same contract.

### 5.2. Running a Direct Demo

To avoid creating an extra file, you can run a shorter Lua script on a lab key:

```bash
redis-cli SET lab:lua:quota:alice 2
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local a=tonumber(ARGV[1]);if not n or not a or a<1 or n<a then return -1 end;return redis.call('DECRBY',KEYS[1],a)" 1 lab:lua:quota:alice 2
redis-cli GET lab:lua:quota:alice
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local a=tonumber(ARGV[1]);if not n or not a or a<1 or n<a then return -1 end;return redis.call('DECRBY',KEYS[1],a)" 1 lab:lua:quota:alice 1
```

Logical outcomes: deducting 2 returns `0`, `GET` is `"0"`, and deducting 1 returns `-1`. This is a **condensed demo**: it lacks full type/range validation and TTL handling; production code should enforce an explicit contract like Section 5's script and manage idempotency.

### 5.3. Note on Lua Numeric Range

Redis's Lua runtime has version-dependent numeric semantics. In standard Lua setups, `tonumber` and large arithmetic can hit floating-point precision or integer limits. For 64-bit counters exceeding exact floating-point representation, **do not convert everything to Lua numbers and compute arbitrarily**. Prefer Redis integer commands like `INCRBY`/`DECRBY` with proper validation or enforce checks in a specialized data store; if preserving huge integers, verify the entire conversion path.

## 6. Example: Preventing Races When Releasing a Distributed Lock

`DEL key` does not check who owns the lock. If worker A's lock expires and worker B acquires a new lock, a delayed `DEL` from A can delete B's lock.

Lock acquisition usually starts with:

```redis
SET lab:lua:lock:job-42 token-A NX PX 30000
```

`SET NX PX` is atomic: it sets the lock only if absent and attaches a 30-second TTL in one command. Each lock lease must use an **unpredictable, unique token**.

### 6.1. Deleting Only When the Token Matches

```lua
-- KEYS[1]: lock key
-- ARGV[1]: current owner's token
local current = redis.call('GET', KEYS[1])
if current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Demo:

```bash
redis-cli SET lab:lua:lock:job-42 token-B PX 30000
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:job-42 token-A
redis-cli GET lab:lua:lock:job-42
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:lock:job-42 token-B
```

Result: `token-A` cannot delete `token-B`'s lock; `token-B` deletes it if the lock still exists. This is the classic atomic compare-and-delete pattern.

**Important limitation:** a TTL lock is only a lease. If a worker stalls too long, the lock expires and another worker acquires a new lease. A token-matching delete script **does not prevent stale worker A from writing to an external database** after its lease expired. Risky operations need fencing tokens, versioned/conditional updates, and systems with suitable guarantees. Also, newer Redis versions may add conditional core commands that avoid Lua altogether; prefer core commands when they satisfy the requirement.

## 7. Script Errors After Writing: Atomicity Without Rollback

This is the most critical misconception when learning Redis Lua: a multi-step script **runs without interleaving**, yet if a later step fails, earlier successful writes **remain applied to the data**.

### 7.1. Safe Experiment on a Lab Key

```bash
redis-cli DEL lab:lua:partial
redis-cli EVAL "redis.call('SET',KEYS[1],'updated');return redis.call('LPUSH',KEYS[1],'oops')" 1 lab:lua:partial
redis-cli TYPE lab:lua:partial
redis-cli GET lab:lua:partial
```

Expected results:

1. The first `SET` creates a String holding `updated`.
2. `LPUSH` on **that same String key** fails with `WRONGTYPE`.
3. The script returns an error to the client; **it does not undo the earlier `SET`**.
4. `TYPE` is still `string` and `GET` is still `updated`.

**Do not infer from an `ERROR` reply that "no writes occurred."** This has major consequences if clients retry the whole script after network or runtime errors.

### 7.2. Why Validate Before Writing?

**Unsafe order:**

```lua
redis.call('INCR', KEYS[1])      -- Already wrote
local x = tonumber(ARGV[1])
if not x then
    return redis.error_reply('invalid input')
end
-- Client sees an error, yet the counter was incremented.
```

**Better order:**

```lua
local increment = tonumber(ARGV[1])
if not increment or increment < 1 or increment % 1 ~= 0 then
    return redis.error_reply('invalid increment')
end
local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'string' then
    return redis.error_reply('invalid counter type')
end
return redis.call('INCRBY', KEYS[1], increment)
```

For failures that can happen even after validation (out-of-memory, overflow, external schema races, runtime errors in later commands), still structure code so **all predictable errors are caught before the first write**, then issue only commands over verified value ranges.

### 7.3. A Multi-Operation Script Is Not Necessarily "All-or-Nothing"

```text
Script:
  validate A
  WRITE A
  validate B -> ERROR

Outcome:
  A may have been written; B was not written.
  Client receives an error.

True: no other client command interleaved in between.
False: assuming Redis auto-rolled back A.
```

When business rules truly require all fields to succeed together, **prepare and validate all inputs/schemas/invariants upfront**, then perform writes. If complex rollback/constraints across multiple systems are needed, use a transactional database or a compensating workflow with a source of truth.

### 7.4. redis.pcall Does Not Make Transactions "Safer" for Rollback

```lua
redis.call('SET', KEYS[1], 'ok')
local response = redis.pcall('LPUSH', KEYS[1], 'x')
if type(response) == 'table' and response.err then
    -- Returning an error does not undo the earlier SET.
    return redis.error_reply('WRONGTYPE after first write')
end
return response
```

`redis.pcall` is useful for handling expected errors, but it does not change atomic execution semantics and does not restore prior state. When you need to abort, abort **before writing** rather than trusting `pcall` to undo.

## 8. Scripts Block the Server: Why Atomicity Has a Cost

Redis serves commands on a primary in a sequential execution schedule over the data managed by that primary. While a script/function runs, external Redis commands **do not interleave**.

This gives atomicity, but if a script takes 500 ms to scan/iterate, other requests on the same server must **wait**. Redis may use I/O threads for network reads/writes depending on version and configuration, yet Lua does not run concurrently per key to avoid blocking.

```text
Timeline on the same Redis primary:
     0 ms           30 ms                            530 ms
       |             |                                 |
       v             v                                 v
  Very fast GET     EVAL runs 500 ms loop            EVAL completes
                        |                              |
                        +--- Client B INCR queued -----+
                        +--- Client C PING waits ------+
                        +--- Client D GET waits -------+

EVAL atomicity => nobody observes mid-step state.
Trade-off => independent commands must also wait until the script yields.
```

### 8.1. Blocking a *Server/Shard*, Not Automatically the Entire Cluster

When a long script runs on the primary owning the accessed keys, that server/primary is impacted. Other primaries in the Cluster can still serve their own requests. However, an application may still experience cluster-wide symptoms due to:

- Clients queuing behind a hot key on the busy primary.
- Retries/timeouts triggering sudden QPS spikes.
- Distributed/admin commands depending on the slow node.
- Replication lag or failovers elongating request times.

Do not state absolutely that "EVAL locks the entire Redis Cluster." The primary blast radius is **the Redis server executing the script**.

### 8.2. Patterns That Easily Block

| Lua pattern | Risk | Alternative |
|---|---|---|
| `for i=1,100000000 do ... end` | Long CPU loop | Bound N; process in batches outside the script |
| `KEYS *` inside script | Scans keyspace, consuming heavy CPU/memory | Pass explicit key lists, maintain indexes, or `SCAN` outside |
| `SMEMBERS` on a huge Set | Materializes all members into Lua and holds memory | `SCARD`, `SISMEMBER`, or cursor batches outside the script |
| `HGETALL` on a huge Hash | Iterates over every field | `HGET`/`HMGET` needed fields |
| `ZRANGE 0 -1` on a huge ZSet | Reads entire ZSet | Bound range/count to small windows |
| Looping over members with many `redis.call`s | Total cost O(N) or worse | Use built-in Redis commands or split workload |
| Generating/concatenating giant result strings | High CPU/GC/network memory | Return compact status/results only |
| Processing huge JSON or binary payloads | Payload copying/parsing CPU cost | Move heavy processing to workers/app |

**Using `SCAN` inside Lua does NOT make it "non-blocking."** `SCAN` only chunks work per call; if a script loops calling `SCAN` until the cursor finishes, **the entire script still runs continuously** and other clients wait.

### 8.3. Algorithmic Cost Must Be Measured on Worst-Case Data

If a script does:

```text
for each of K users:
    HGET profile:user
    ZADD leaderboard
```

cost scales with K and even logarithmically with ZSet size. At K=3 it looks instant; at K=100,000 it can cause an outage. Any parameter K accepted from an API must be bounded **at the gateway/app and inside the script**, not merely in the UI.

A script fit for online requests touches a small number of keys and commands with predictable cost and compact replies. Heavy jobs like backfills, deleting millions of members, rebuilding indexes, or report computation belong in batched workers outside Redis Lua.

## 9. lua-time-limit and the BUSY State

Redis has a `lua-time-limit` setting measured in **milliseconds**; the default is typically **5,000 ms** (5 seconds) in common Redis versions.

**Crucial fact:** exceeding this threshold **does not automatically terminate the script** and does not roll back writes. Redis logs a slow-script warning and starts replying with `BUSY` to normal commands while allowing certain recovery commands.

```text
EVAL starts
   |
   |  0..lua-time-limit ms: script runs, other commands wait
   v
Threshold exceeded
   |
   +--> Redis enters limited administrative command handling
   |       so clients can run SCRIPT KILL / FUNCTION KILL
   |
   +--> Other commands may receive BUSY
   |
   +--> Script keeps running until killed or finished on its own
```

### 9.1. Why Increasing lua-time-limit Is Not Optimization

Raising the limit from 5 seconds to 30 seconds only makes the server **wait longer before permitting intervention** on a hung script. It makes nothing faster and adds zero concurrency. Change this setting only after understanding its effects and monitoring—never as a way to hide unbounded loops.

A service with a 1-second HTTP timeout is not saved by letting Redis Lua run for 30 seconds. Clients give up while the server keeps running the script; when clients retry, the impact worsens.

### 9.2. SCRIPT KILL and FUNCTION KILL

Commands commonly used for intervention:

```text
SCRIPT KILL
FUNCTION KILL
```

They can stop a **running** script/function if it **has not executed any write yet**. This prevents leaving half-written state from arbitrary termination.

If the script **has already written data**, Redis normally **refuses to kill it via standard commands**; an emergency administrative option is `SHUTDOWN NOSAVE` to stop Redis without creating a new snapshot, which is extremely dangerous: it can lose writes, disrupt service, affect replication/failover, and must never be treated as routine.

**Do not run** `SHUTDOWN NOSAVE` in shared labs or production without proper incident procedures and administrative authority. Never design a script thinking "if it fails, we'll kill it to roll back."

### 9.3. SCRIPT KILL Does Not Cancel Completed Transactions

Once a script finishes and returns a reply, `SCRIPT KILL` has nothing to cancel. If it is still running and has written data, killing is restricted. If it has not written and gets killed, it had no writes of its own to roll back; this is the crucial difference between **read-only/pre-write scripts** and **scripts that have written**.

### 9.4. Avoiding Dangerous Experiments

Never run an infinite loop:

```lua
-- DO NOT RUN:
while true do
end
```

on a shared Redis just to observe `BUSY`. Such a script disrupts APIs and requires admin intervention. Practice exercises should **model timelines with diagrams** or test strictly bounded small loops on a private, supervised lab server.

## 10. Designing "Bounded Work": Finite, Controlled Execution

A safe online script has:

- A bounded number of keys in `KEYS`.
- A bounded number of elements read/written.
- No loop proportional to unbounded key cardinality.
- No input allowed to multiply into unbounded CPU/RAM.
- No oversized reply payloads.
- Proper error branches before any writes.
- Recovery options if a client times out after server execution.

### 10.1. Bounding Batches Inside a Script

Example for a small fixed batch of Hash fields:

```lua
-- KEYS[1] = Hash holding counters for one entity
-- ARGV[1] = number of fields to update
-- Followed by: [field1, increment1, field2, increment2, ...]
local n = tonumber(ARGV[1])
if not n or n % 1 ~= 0 or n < 1 or n > 20 then
    return redis.error_reply('ERR batch size must be 1..20')
end
if #ARGV ~= 1 + 2 * n then
    return redis.error_reply('ERR argument count mismatch')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'hash' then
    return redis.error_reply('ERR expected hash')
end

local fields = {}
local increments = {}
for i = 1, n do
    local field = ARGV[2 * i]
    local amount = tonumber(ARGV[2 * i + 1])
    if not field or field == '' or not amount
       or amount % 1 ~= 0 or amount < 0 or amount > 100 then
        return redis.error_reply('ERR invalid batch item')
    end
    fields[i] = field
    increments[i] = amount
end

-- Check bounds before writing: simple example accepting small values only.
for i = 1, n do
    local old = tonumber(redis.call('HGET', KEYS[1], fields[i]) or '0')
    if not old or old < 0 or old > 1000000 then
        return redis.error_reply('ERR invalid counter state')
    end
end

local results = {}
for i = 1, n do
    results[i] = redis.call('HINCRBY', KEYS[1], fields[i], increments[i])
end
return results
```

**This example illustrates bounded work, not complete production code.** If the same field appears twice in one batch, it can be incremented multiple times; if per-field total bounds matter, sum increments per field before writing. You must also control 64-bit upper bounds, integer precision, and retries. The strength of the example is `n ≤ 20` and loops with **explicit upper bounds**.

### 10.2. Use Single Redis Commands When They Solve the Problem

| Need | Single command replacing Lua |
|---|---|
| Increment an integer | `INCR`, `INCRBY`, `HINCRBY` |
| Write if absent with TTL | `SET key val NX EX seconds` or `PX millis` |
| Add member if absent | `SADD` returns count of actually added members |
| Change a member's score | `ZINCRBY` |
| Read multiple Hash fields | `HMGET` |
| Write multiple Hash fields | `HSET key field value ...` |
| Set TTL on a key | `EXPIRE` or `PEXPIRE` |

Lua fits when **combining conditions and updates** cannot be expressed accurately by one core command. Unnecessary scripts only add deployment cost and operational complexity.

## 11. CPU Time, Network Round Trips, and Total Latency

A script typically saves round trips compared to a client sending separate commands:

```text
Without Lua (app):
  RTT GET + app logic + RTT HSET + RTT EXPIRE ...

With Lua:
  RTT EVAL + multiple server-side redis.call + return result
```

However:

\[
\text{endToEndLatency}
\approx\text{networkRTT}
+\text{queueWait}
+\text{scriptCPU}
+\text{serialization}
+\text{clientProcessing}
\]

A long script can reduce RTT for **the current request** while increasing `queueWait` for hundreds of other requests. Optimization must therefore look at **service-wide p95/p99**, not just a single `EVAL`'s runtime.

### 11.1. Trade-Off Examples

| Approach | RTT | Server CPU/work | Consequence |
|---|---:|---|---|
| 3 separate commands | 3 if sequential | Small per command | Race condition if cross-command conditions are needed |
| 3 commands via pipeline | Potentially 1 RTT send/receive | Small per command | **Not automatically a transaction** |
| `MULTI/EXEC` | Often multiple client steps | Sequential EXEC commands | Cannot branch on results mid-EXEC |
| Short `EVAL` | 1 RTT | Minor added Lua logic | Atomic and reduces races |
| 500 ms `EVAL` | 1 RTT | Keeps server busy 500 ms | Can multiply `queueWait` for others |

**Do not equate pipelining with atomicity.** Pipelining sends commands more efficiently over the network, yet between commands the server can still process other clients' commands unless a proper transaction or script is used.

### 11.2. Costs Beyond the Redis Server

The Java client also has to:

- Encode/decode `KEYS`/`ARGV` and UTF-8/binary payloads.
- Parse Lua results into properly typed `Long`/`String`/`List`/null.
- Manage timeouts, connection pooling, and cancellation.
- Detect `NOSCRIPT`, `BUSY`, error replies, and `WRONGTYPE`.
- Avoid unconditional retries when it is unknown whether writes occurred.

Scripts are very fast on a few keys, but transmitting a huge reply or serializing tens of thousands of items remains expensive. Restrict returned data to essential fields only.

## 12. EVALSHA and SCRIPT LOAD: Reducing Source Transmission, Not Increasing Atomicity

You can load scripts into the script cache:

```text
SCRIPT LOAD <script-source>  -> sha1 hex
EVALSHA <sha1> numkeys key... arg...
```

CLI demo:

```bash
redis-cli SCRIPT LOAD "return redis.call('INCR',KEYS[1])"
```

Returns the SHA1 of the source. Use that SHA for:

```text
EVALSHA <sha-received> 1 lab:lua:counter
```

**Condition:** the SHA must match the source, and the script must be cached on the node handling the request. `EVALSHA` merely avoids resending source repeatedly; it does not guarantee faster execution across all workloads and does not make scripts non-blocking.

### 12.1. NOSCRIPT When Cache Is Empty

After a restart, `SCRIPT FLUSH`, failover, or when the script is missing from the node's cache, `EVALSHA` can return `NOSCRIPT`. In Redis 7.4+, scripts created via `EVAL`/`EVAL_RO` may be evicted by LRU as many scripts accumulate.

Java client strategy:

1. Know the source per application version.
2. Try `EVALSHA`.
3. Only upon receiving **`NOSCRIPT`**, send `EVAL` with the controlled source (or `SCRIPT LOAD` then retry `EVALSHA`).
4. Do not apply this fallback to every error category.
5. For non-idempotent operations, **never retry blindly** after a timeout; `NOSCRIPT` confirms the script did not run on that call, whereas timeout leaves state unknown.

### 12.2. Do Not Build New Lua Source Per Request

**Avoid:**

```text
EVAL "return redis.call('INCRBY', 'counter', 1)" 0
EVAL "return redis.call('INCRBY', 'counter', 2)" 0
EVAL "return redis.call('INCRBY', 'counter', 3)" 0
```

Every source variant produces a distinct SHA, bloating the script cache and violating key-declaration rules.

**Prefer:** one fixed source, passing keys in `KEYS` and quantities in `ARGV`:

```lua
return redis.call('INCRBY', KEYS[1], ARGV[1])
```

Each request sends different args while **the source/SHA remains constant**.

## 13. Redis Functions: Storing Logic Server-Side with FCALL

Redis Functions let you package functions into named **libraries** managed on the server. Rather than sending Lua source on every `EVAL`, applications call loaded functions via `FCALL`.

Main commands:

```text
FUNCTION LOAD [REPLACE] <library-source>
FUNCTION LIST [WITHCODE]
FUNCTION STATS
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
FUNCTION DELETE library
```

Lua libraries use a declaration header:

```lua
#!lua name=quota_lib

redis.register_function('quota_take', function(keys, args)
    local quotaKey = keys[1]
    local amount = tonumber(args[1])
    if not quotaKey or not amount or amount < 1
       or amount > 1000000 or amount % 1 ~= 0 then
        return redis.error_reply('ERR invalid quota request')
    end
    local keyType = redis.call('TYPE', quotaKey).ok
    if keyType ~= 'string' then
        return redis.error_reply('ERR quota not initialized')
    end
    local raw = redis.call('GET', quotaKey)
    local available = tonumber(raw)
    if not available or available < 0 or available > 1000000000
       or available % 1 ~= 0 then
        return redis.error_reply('ERR invalid quota')
    end
    if available < amount then
        return -1
    end
    return redis.call('DECRBY', quotaKey, amount)
end)
```

This is the complete **library source**, passed to `FUNCTION LOAD`. Once the library is loaded, applications invoke:

```text
FCALL quota_take 1 quota:{user42} 1
```

In Redis Functions, callbacks receive `keys` and `args`, rather than `EVAL`'s global `KEYS`/`ARGV`. Command argument order remains: **function name → numkeys → keys → args**.

### 13.1. Loading, Using, and Verifying

Deployment workflow:

1. Keep library source in **application/infra source control**, versioned and reviewed.
2. Use a controlled deployment step to run `FUNCTION LOAD` on the Redis deployment.
3. Verify `FUNCTION LIST`, `FUNCTION STATS`, and smoke tests with lab keys.
4. Only after loading and verification should apps call `FCALL quota_take...`.
5. When rolling out a new library version, evaluate API compatibility, rollback, and replacement timing.

Do not run `FUNCTION LOAD REPLACE` casually under production traffic. A new version might change names, signatures, or logic while older Java services are still calling it, causing errors or altered business outcomes. Follow a rollout plan and versioned contracts.

### 13.2. Function Lifecycle vs. EVALSHA Script Cache

| Property | EVAL/EVALSHA | Redis Functions |
|---|---|---|
| How code is sent | `EVAL` sends source; `EVALSHA` uses SHA cache | Load library, then call function name |
| Deployment | Can travel with application | Code managed on server |
| Survival across restart | Script cache must not be assumed durable | Functions are stored via Redis persistence/replication |
| When code is missing | `EVALSHA` returns `NOSCRIPT` | `FCALL` reports missing function |
| Updating code | New source/SHA | `FUNCTION LOAD REPLACE` or new library/version |
| Atomicity at runtime | Yes | Yes |
| Server-blocking cost on long loops | Yes | **Also yes** |

Functions are treated as part of database state and persisted/replicated accordingly, which **does not mean** every update is synchronously fsynced or immune to failover loss. RPO/RTO, backups, and recovery plans are still required.

### 13.3. FCALL_RO for Read-Only Functions

You can register a callback with the `no-writes` flag and invoke `FCALL_RO`:

```lua
#!lua name=quota_read_lib

redis.register_function{
    function_name = 'quota_get',
    callback = function(keys, args)
        return redis.call('GET', keys[1])
    end,
    flags = {'no-writes'}
}
```

After loading:

```text
FCALL_RO quota_get 1 quota:{user42}
```

**Do not try calling a writing function with `FCALL_RO`.** Functions flagged `no-writes` are restricted from executing write commands. Redis has additional flags and rules for replicas, OOM, and scripts; consult your version's docs before registering specialized flags.

### 13.4. Do Not Turn Functions into a Job Scheduler

Function libraries make code reuse across services convenient, but they are unsuitable for looping over 1 million users. Loading a function into Redis **does not create a concurrent background worker** that yields automatically to other commands.

For large batch processing, process batches outside Redis via a Java worker using Streams/queues, checkpoints, and idempotent retries, calling a short function per business unit.

## 14. Idempotency: Atomic Does Not Mean "Executed Only Once"

Suppose an application sends:

```text
EVAL consume_quota 1 quota:{alice} 1
```

Redis succeeds and deducts 1, but the connection drops before the response reaches Java. Java only sees a **timeout**. If it retries blindly, quota can be deducted again.

```text
Java                           Redis
  |--- request id=R1 ---------->|
  |                             | consumes quota: 3 -> 2
  X (connection lost)           | sends response, but response is lost
  |                             |
  |--- retry id=R1 ------------>|
  |                             | consumes quota: 2 -> 1
  |<------- success ------------|

A single business request R1 applied twice.
```

### 14.1. Combining Request-ID Check and Update in the Same Script

Design:

- `KEYS[1]`: quota key.
- `KEYS[2]`: dedup key for the request ID.
- `ARGV[1]`: amount.
- `ARGV[2]`: marker TTL (milliseconds).

```lua
-- For learning only; production needs tailored data bounds and error policies.
local quotaKey = KEYS[1]
local requestKey = KEYS[2]
local amount = tonumber(ARGV[1])
local markerTtlMs = tonumber(ARGV[2])

if not amount or amount < 1 or amount > 1000
   or amount % 1 ~= 0 then
    return redis.error_reply('ERR invalid amount')
end
if not markerTtlMs or markerTtlMs < 1000
   or markerTtlMs > 86400000 or markerTtlMs % 1 ~= 0 then
    return redis.error_reply('ERR invalid marker TTL')
end

local markerType = redis.call('TYPE', requestKey).ok
if markerType ~= 'none' and markerType ~= 'string' then
    return redis.error_reply('ERR invalid marker type')
end
if markerType == 'string' then
    -- Convention: marker stores the quota result from the first run.
    return {0, tonumber(redis.call('GET', requestKey))}
end

if redis.call('TYPE', quotaKey).ok ~= 'string' then
    return redis.error_reply('ERR quota not initialized')
end
local available = tonumber(redis.call('GET', quotaKey))
if not available or available < 0 or available > 1000000
   or available % 1 ~= 0 then
    return redis.error_reply('ERR invalid quota state')
end
if available < amount then
    -- Depending on domain, you could store a rejection marker so retries
    -- return the same result, or allow re-evaluation later.
    return {-1, available}
end

local remaining = redis.call('DECRBY', quotaKey, amount)
redis.call('SET', requestKey, tostring(remaining), 'PX', markerTtlMs)
return {1, remaining}
```

Response convention:

| Code | Meaning |
|---|---|
| `1` | New request consumed quota; second element is the new balance |
| `0` | Request already processed; returns the result recorded in the marker |
| `-1` | Insufficient quota; rejected without deducting |

**Warnings to read carefully:**

1. This illustrates checking dedup and quota **without other clients interleaving**.
2. If `DECRBY` succeeds but the subsequent `SET requestKey` fails (e.g., OOM), the script **does not roll back the quota**. High-reliability designs must ensure resources, error checks, and a trustworthy authoritative transaction/idempotency store.
3. A 24-hour marker TTL means retries after that window **are no longer recognized as duplicates**. TTL must exceed the retry window and align with SLAs.
4. The sample script does not store a request fingerprint/payload to catch the same ID reused with a different amount. Production must validate payload matching and ID-reuse policies.
5. Insufficient-quota cases **do not write a marker** here; retrying after quota top-up can succeed. That is a domain policy to define explicitly.
6. In Redis Cluster, `quotaKey` and `requestKey` must share **the same hash slot**.

### 14.2. Same-Slot Naming Example

```text
quota:{alice}
quota-request:{alice}:R1
quota-request:{alice}:R2
```

All three keys share hash tag `{alice}`, placing them in the same slot. However, if a single user has massive QPS, all activity for that user concentrates in one slot; evaluate contention, request rate limits, and dedup data structures.

### 14.3. When Redis Is Not the Source of Truth

When quota or money lives in a primary database, do not assume a Redis script can guarantee **end-to-end exactly-once** with the database. State can diverge:

```text
Redis updated, database failed to commit
or
Database committed, Redis not yet updated
```

More durable approaches use an idempotency key/unique constraint in the database, an outbox to update Redis, and controlled reconciliation/replay. Redis scripts remain useful as an atomic single-shard accelerator, not a cross-system transaction replacement.

## 15. Redis Cluster: Key Routing and Bounded Atomicity

A Redis script/function executes on **one server**. In Redis Cluster:

- Keys passed through `KEYS` must obey routing/slot rules.
- Keys accessed by internal commands must obey the operation's **same hash slot** constraint.
- Never hide key names in `ARGV` to bypass routing constraints.
- A single script cannot lock or atomically transact across multiple primaries.

### 15.1. When Two Keys Belong to Different Slots

```text
quota:user:alice
request:operation:R1
```

These two keys **can** land in different slots. Running a script updating both may return `CROSSSLOT` or an invalid access error on Redis Cluster. Never "fix" this by catching the error and writing only one key: that breaks domain consistency.

### 15.2. Using Hash Tags

```text
quota:{alice}
request:{alice}:R1
```

Tag `{alice}` aligns their slots. Still:

- If a worker must update Alice's and Bob's quotas simultaneously, two distinct tags cannot transact atomically inside one Cluster script.
- Never use `{global}` for all keys, as it creates a hot shard.
- Scope atomicity boundaries per entity/account/order so keys that must change together share a slot without overloading one shard.

### 15.3. Managing Functions/Scripts Across Cluster

Script caches and function libraries must be ready on whichever nodes can handle routed keys. In a multi-primary deployment, **do not infer** from loading successfully on one node that every other primary already has the matching source/function version.

Deployment solutions must account for orchestration, failover, resharding, client routing, replication, and script/function distribution matching the Redis topology. Verify in practice with smoke tests across representative slots.

## 16. Replication, Persistence, and Atomicity Viewed Through Failover

Suppose the quota-consumption script returned success to Java. Remaining questions:

1. Was the write appended to AOF and fsynced?
2. Did the replica receive the writes?
3. If the primary crashes right after replying, will clients connecting to the new primary see the write?
4. If the request timed out without a reply, is there a way to know whether the script executed partially or completely?

**Script atomicity cannot answer these questions.**

### 16.1. Replication of Effects and Redis Versions

Modern Redis (especially Redis 7.0+) replicates **script effects**: the write operations actually performed are emitted cleanly for replication/AOF, rather than relying on replicas re-running scripts whose inputs might be non-deterministic. Regardless of internal implementation details across versions, the business takeaway remains:

- The script executes seamlessly on the primary.
- Replicas/AOF/failover have their own mechanisms and lag.
- Returning success from the server **does not mean all replicas have durably received the data**.
- Writes executed before a script error can remain persisted, never auto-rolled back.

Do not call random Lua functions, system time, or non-deterministic inputs for unstructured business logic. When timestamps are needed, consider passing an authoritative timestamp via `ARGV` or using `TIME` under version-verified rules; either way, handle retries and event-time ordering.

### 16.2. Are WAIT/WAITAOF Transactions?

Redis provides replication/persistence waiting mechanisms such as `WAIT`/`WAITAOF` depending on version and architecture. They are **tools to increase confidence that data was replicated/written**, not ACID transactions across Redis and a database, and they do not solve duplicate requests after timeouts.

Do not call blocking/wait commands inside scripts where restricted by the server; if waiting for replication/disk, design it **in the client flow** after the write with explicit timeouts/SLOs and check version docs.

### 16.3. RPO/RTO and Authoritative Data Sources

| Data | Architectural suggestion |
|---|---|
| Reconstructible counter cache | Redis atomic script + AOF/RDB as needed |
| Approximate view-count statistics | Redis counter/script, batch reconciliation |
| Contractual service quota | DB ledger/transaction or designed distributed protocol, Redis as accelerator |
| Auditable money/inventory | Database transactions/unique constraints as source of truth |
| Distributed locks/leases | Tokens, TTL, fencing/conditional updates when needed |

**Never treat "Lua is atomic" as a guarantee against data loss across failovers or duplicate requests.**

## 17. Security: Scripts Are No Place to Bypass ACLs and Validation

Lua code runs on the Redis server and can invoke many Redis commands. It is privileged code on the data path and must be governed strictly:

1. Never accept **script source** directly from HTTP requests/users.
2. Never accept arbitrary **Redis key names** when the app isolates namespaces/tenants.
3. Validate `ARGV`, data types, and input sizes **before writing**.
4. Never let users pass an unbounded `n` to loop millions of times.
5. Enforce ACLs/TLS and grant `EVAL`/`FCALL`, `FUNCTION LOAD` following least privilege.
6. Do not log lock tokens, sensitive IDs, PII, or full Redis commands holding secrets.
7. Do not use Lua to replace API/domain authorization checks.
8. Gate changes to Function libraries with code review, release controls, and rollback.
9. Isolate keys by tenant if multiple organizations share a Redis deployment.
10. Test error/type-mismatch cases in a Redis lab; never intentionally trigger errors in production.

### 17.1. Preventing Key Injection and Unauthorized Access

Example if a client passes:

```text
userId = "../../admin"
```

If an app concatenates strings straight into keys and lets callers steer `KEYS` freely, nothing automatically guarantees the script touches only authorized resources. The domain service must derive tenant/user from an authenticated identity and construct allowed namespaces rather than trusting raw client-supplied IDs.

### 17.2. Do Not Use Lua as a General Computing Environment

Redis Lua runs inside a restricted sandbox scoped to Redis APIs. It is **not** a substitute for application workers capable of network I/O, filesystem access, ML computation, or background batch ETL. Keep heavy processing outside Redis and retain only **small, strictly atomic condition–write steps** in scripts.

## 18. Java/Lettuce: Minimal API and Result Management

Lettuce supports `EVAL`/`EVALSHA` and can invoke `FCALL` on matching client and Redis versions. Conceptual Java API example without tying to one specific overload:

```java
interface AtomicQuotaPort {
    // Returns remaining quota balance, or -1 if insufficient.
    long consume(String quotaKey, long amount);

    // Deletes lock if token matches owner; 1 if deleted, 0 otherwise.
    long releaseLock(String lockKey, String token);
}
```

A service:

```java
public final class LessonQuotaService {
    private final AtomicQuotaPort quota;

    public LessonQuotaService(AtomicQuotaPort quota) {
        this.quota = quota;
    }

    public boolean tryConsume(String userId, long amount) {
        if (userId == null || userId.isBlank()
                || amount < 1 || amount > 1000) {
            throw new IllegalArgumentException("invalid quota request");
        }

        // userId must come from an authenticated identity and be safely encoded.
        String key = "quota:{" + userId + "}";
        long remaining = quota.consume(key, amount);
        if (remaining == -1) {
            return false;
        }
        return true;
    }
}
```

**Note:** Java's `String.isBlank()` requires Java 11+. This is a domain service calling a project adapter, **not a direct Lettuce API implementation**.

### 18.1. Calling EVAL in Lettuce

With `RedisCommands<String,String>`, a typical call looks like:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

public final class LuaCounterAdapter {
    private final RedisCommands<String, String> redis;
    private static final String SCRIPT =
            "return redis.call('INCRBY', KEYS[1], ARGV[1])";

    public LuaCounterAdapter(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    public long add(String key, long amount) {
        if (amount < 1 || amount > 1000) {
            throw new IllegalArgumentException("invalid amount");
        }
        Long value = redis.eval(
                SCRIPT,
                ScriptOutputType.INTEGER,
                new String[] {key},
                Long.toString(amount));
        if (value == null) {
            throw new IllegalStateException("unexpected null reply");
        }
        return value;
    }
}
```

This is valid on Lettuce versions providing the corresponding `eval` API; verify exact dependencies, codec generics, and overloads in your project. A single counter increment here could simply use `redis.incrby(key, amount)`; the snippet just shows how `KEYS` and `ARGV` are passed.

### 18.2. Return Types from Redis Lua

A script can return:

| Lua/Redis return | Client-side type to handle |
|---|---|
| Redis integer reply | `Long` or matching numeric type |
| Simple/bulk string reply | `String` or `byte[]` |
| Array reply | `List` or aggregate per codec |
| Nil/null | `null`/`Optional` per API |
| Error reply | Exception/error type |

Specifically:

```lua
return {1, 0, -1}
```

returns a numeric array. Do not pass `ScriptOutputType.INTEGER` expecting the client to collapse it into one `Long`; choose a matching output type and verify mapping. Redis Lua and RESP2/RESP3 have distinct conversion rules for booleans, nil, and aggregates; avoid hardcoded incompatible parsers.

### 18.3. Timeouts Do Not Mean Non-Execution

A Java timeout can happen when:

- The request never reached Redis.
- The request arrived, yet the script is still waiting in queue.
- The script is currently running.
- The script completed and wrote data, yet the reply was lost.

**The application cannot tell which happened from a timeout alone.** Therefore:

```text
NOSCRIPT:
  confirms script SHA is missing -> safe to load source and retry that request

Timeout/connection reset:
  state unknown -> must rely on request ID/idempotency

BUSY:
  Redis is running a long script -> backoff, alert, avoid retry storms

WRONGTYPE / invalid input:
  contract/schema error -> fix data or code, do not retry forever
```

Set timeouts per SLO and cap retries. A client endlessly retrying `EVAL` while the server is `BUSY` worsens the queue. Separate controlled retries with circuit breakers and metrics rather than blanket retries on all errors.

## 19. Diagnostics: Whether a Script Is Short or Long Must Be Measured

There is no universal runtime threshold "safe for every Redis." A 2 ms script may look negligible at low load yet strain CPU at thousands of calls per second on one server. A 100 ms script can ruin p99 latency even if triggered occasionally.

### 19.1. Observing on Redis

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
redis-cli FUNCTION STATS
redis-cli CONFIG GET lua-time-limit
```

| Observation | What it answers | Limitation |
|---|---|---|
| `INFO commandstats` | Are `EVAL`/`EVALSHA`/`FCALL` called often, and what is average command time? | Version-dependent; does not fully explain tail latency |
| `INFO cpu` | How much CPU is the server consuming? | Does not pinpoint which script/command |
| `SLOWLOG` | Which commands took long server-side execution? | Excludes network/queue time |
| `LATENCY DOCTOR` | Did Redis record latency spikes? | Requires monitoring enabled appropriately |
| `FUNCTION STATS` | Engine/running function status per version | Does not replace business metrics |
| `CONFIG GET lua-time-limit` | Long-script threshold | Not an application SLO |
| Java tracing | p95/p99 and errors per script call | Depends on client-side instrumentation |

**Do not turn on heavy tracing in production just to debug Lua.** `MONITOR` can expose sensitive data and imposes heavy overhead; consider it only in isolated, access-controlled, time-boxed debugging.

### 19.2. Metrics to Put on Dashboards

```text
redis_lua_invocation_total{script="quota_take",outcome="success"}
redis_lua_invocation_total{script="quota_take",outcome="rejected"}
redis_lua_invocation_total{script="quota_take",outcome="error"}
redis_lua_duration_seconds{script="quota_take"}     // histogram
redis_lua_busy_responses_total
redis_lua_noscript_responses_total
redis_lua_timeout_total
redis_lua_request_duplicate_total
redis_lua_input_batch_size                        // histogram
```

*Metric names are suggested examples, not built-in Redis exports.* Never attach `userId` or `requestId` labels to metrics due to high cardinality and data leakage.

Measure concurrently:

1. Redis `EVAL`/`FCALL` command latency.
2. Queue wait/time-to-first-byte and round-trip in Java.
3. p95/p99 of **unrelated commands** sharing the same server.
4. CPU, connected clients, network traffic, backlog, and replication lag.
5. Contention levels on keys/business entities.

A good script is not merely fast in isolation; it must not push **ordinary commands** past SLOs.

### 19.3. Safe Performance Experiment

On a **private lab Redis**:

1. Create an `EVAL` script doing only `INCR` and measure baseline latency.
2. Create a script with a small bounded loop `n ≤ 1000`, touching no large keyspace.
3. Step `n` through 10, 100, 1000—never run an infinite loop.
4. Run a background `GET`/`PING` workload simultaneously to observe queueing effects.
5. Record client p95/p99 latency, `SLOWLOG`, and CPU.
6. Stop once your chosen SLO is breached; never force `BUSY` on a shared Redis.

Syntax example with a small loop for learning (do not benchmark by running millions of iterations):

```bash
redis-cli EVAL "local n=tonumber(ARGV[1]);if not n or n<0 or n>1000 or n%1~=0 then return redis.error_reply('invalid n') end;local x=0;for i=1,n do x=x+i end;return x" 0 10
```

With `n=10`, the script returns `55`. This is a finite CPU loop with no Redis writes. It only illustrates enforcing **an internal bound**, not a real server benchmark.

### 19.4. Define Budgets by SLO Rather Than lua-time-limit

An API with a 50 ms p99 SLO should never let a script run for seconds just because `lua-time-limit` defaults to 5,000 ms. Instead:

```text
Request budget:       50 ms    (example)
Java encode/network:  10 ms
Redis queue:          10 ms
Lua/FCALL CPU:         5 ms
Response/decode:       5 ms
Headroom:             20 ms
```

This is an **illustrative budget** requiring real measurement. If a Lua call still takes 200 ms due to high cardinality, offload part of the work to workers or switch to an appropriate Redis command.

## 20. Design Scenario: API Rate Limiting

An application must cap requests at 100 per minute per account. A fixed-window counter with TTL can be used:

```text
Key: rate:{account42}:202611290800
Window: one minute in UTC or an agreed timezone
Limit: 100
Value: count of accepted requests
TTL: window + allowed skew, never infinite
```

### 20.1. Check-and-Increment Script

```lua
-- KEYS[1] = counter key for one time window
-- ARGV[1] = limit
-- ARGV[2] = window TTL in milliseconds

local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or limit > 10000 or limit % 1 ~= 0 then
    return redis.error_reply('ERR invalid limit')
end
if not ttl or ttl < 1000 or ttl > 120000 or ttl % 1 ~= 0 then
    return redis.error_reply('ERR invalid ttl')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'string' then
    return redis.error_reply('ERR invalid counter type')
end
local raw = redis.call('GET', KEYS[1])
local count = tonumber(raw or '0')
if not count or count < 0 or count > 1000000
   or count % 1 ~= 0 then
    return redis.error_reply('ERR invalid counter state')
end

if count >= limit then
    return {0, count} -- reject without incrementing
end

local nextCount = redis.call('INCR', KEYS[1])
if nextCount == 1 then
    redis.call('PEXPIRE', KEYS[1], ttl)
end
return {1, nextCount}
```

Reply:

| Element 1 | Element 2 | Meaning |
|---:|---:|---|
| 1 | 1..limit | Request allowed, counter incremented |
| 0 | limit or higher | Rejected, not incremented |

Because checking and `INCR` happen inside the same script, two concurrent requests at 99 cannot **both read 99 and exceed 100**. Still, **window boundaries** and TTL nuances remain:

- This script starts TTL from **the first increment**, not aligned to calendar minute edges. If the key name encodes a calendar minute yet the first request arrives late, the TTL outlives the minute boundary; that does not break quota inside that key, though retention should be accounted for.
- If an external command strips the key's TTL, the counter could linger too long; verify TTLs and remediate properly.
- `PEXPIRE` after `INCR` could hit a runtime/OOM error or anomaly; Redis does not roll back the increment. You can use `SET ... NX PX` or stronger script validation to bound the window, while still understanding what wrote first.
- Fixed windows allow bursts across minute boundaries; if strict sliding-window enforcement is required, use another algorithm (Sorted Set token bucket/sliding window) and benchmark its cost.

### 20.2. Time-of-Check and Retries

Rate limiting accepting a query does not mean the downstream business request will succeed. If billing depends on success, handle refunds/settlement on downstream failures. If a client retries after a timeout once the script already incremented, the counter increments again—use an idempotency key if quota must count **unique logical business requests**.

### 20.3. Lua vs. Specialized Redis Modules/Commands?

Redis supports several rate-limiting approaches depending on accuracy needs: fixed-window counters, Sorted Set sliding windows, token buckets, and dedicated ingress/gateway services. Lua helps when you need conditional writes on one key, but avoid writing a thousand-line script for complex policies when a gateway or service fits better.

## 21. Practice Exercises

All exercises use the `lab:lua:` prefix and require a **lab** Redis; never run infinite loops, `SHUTDOWN NOSAVE`, or `BUSY`-inducing ops on shared Redis.

### Exercise 1 — Spotting the GET/SET Race

Suppose quota equals 1. Both workers A and B run:

```text
GET quota
if quota >= 1:
   SET quota 0
   confirmOrder()
```

**Task:** describe an interleaving that causes both A and B to confirm orders. Why isn't single-command Redis atomicity enough?

**Answer:** A and B both read 1 before either writes; both confirm. You need a conditional command or an atomic check-and-write script.

### Exercise 2 — Single Commands Instead of Lua

```bash
redis-cli SET lab:lua:counter:ex2 0
redis-cli INCR lab:lua:counter:ex2
redis-cli INCRBY lab:lua:counter:ex2 5
redis-cli GET lab:lua:counter:ex2
```

**Answer:** final value 6. No Lua is needed because `INCR`/`INCRBY` are inherently atomic.

### Exercise 3 — EVAL Receiving Keys and Arguments

```bash
redis-cli SET lab:lua:ex3 8
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]));local delta=tonumber(ARGV[1]);if not n or not delta then return redis.error_reply('bad input') end;return redis.call('INCRBY',KEYS[1],delta)" 1 lab:lua:ex3 2
redis-cli GET lab:lua:ex3
```

**Answer:** `EVAL` returns 10, `GET` is `"10"`. `numkeys=1` places the key in `KEYS[1]` and `2` in `ARGV[1]`. Discuss checking integer/range bounds before `INCRBY`.

### Exercise 4 — Verifying "Errors Do Not Rollback"

```bash
redis-cli DEL lab:lua:ex4
redis-cli EVAL "redis.call('SET',KEYS[1],'hello');return redis.call('LPUSH',KEYS[1],'oops')" 1 lab:lua:ex4
redis-cli GET lab:lua:ex4
```

**Answer:** `EVAL` fails with `WRONGTYPE` because `LPUSH` ran on a String, yet `GET` returns `hello` since the earlier `SET` succeeded. Explain why this does not contradict atomic execution.

### Exercise 5 — Token-Matched Lock Release

```bash
redis-cli SET lab:lua:ex5 token-B PX 30000
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:ex5 token-A
redis-cli GET lab:lua:ex5
redis-cli EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lab:lua:ex5 token-B
```

**Answer:** `token-A` cannot delete it; `token-B` deletes it if the TTL has not expired. If the TTL expires mid-exercise, results depend on timing; discuss why tokens do not replace fencing.

### Exercise 6 — Evaluating a Script with a Loop

```bash
redis-cli EVAL "local n=tonumber(ARGV[1]);if not n or n<0 or n>1000 or n%1~=0 then return redis.error_reply('n out of bounds') end;local s=0;for i=1,n do s=s+i end;return s" 0 100
```

**Answer:** sum `1+2+...+100 = 5050`. It is safer than an unbounded loop because `n` is capped. Propose measuring background `GET`/`PING` p95/p99; do not push `n` to millions on shared servers.

### Exercise 7 — SCRIPT LOAD and NOSCRIPT

```bash
redis-cli SCRIPT LOAD "return redis.call('INCR',KEYS[1])"
```

**Task:** take the returned SHA and run `EVALSHA <sha> 1 lab:lua:ex7`. If the client receives `NOSCRIPT`, what is the valid recovery? Why can't timeouts be handled the same way as `NOSCRIPT`?

**Answer:** load or `EVAL` the canonical source and retry; `NOSCRIPT` confirms that SHA never ran on that request, whereas a timeout cannot tell whether the script executed.

### Exercise 8 — Redis Functions (Redis 7.0+)

Write a library `#!lua name=counter_lib` registering `counter_add` taking `keys[1]` and `args[1]`, checking that increment is 1..100, then calling `INCRBY`.

**Task:** load via `FUNCTION LOAD` on a lab Redis supporting Functions, verify with `FUNCTION LIST`, and call `FCALL counter_add 1 lab:lua:ex8 3`. Can `FCALL_RO` be used for this function? Why?

**Answer:** no, because the function performs a write. Only read-only functions flagged `no-writes` are suitable for `FCALL_RO`.

### Exercise 9 — Redis Cluster and Hash Tags

Keys:

```text
quota:{alice}
request:{alice}:R1
quota:{bob}
request:{bob}:R2
```

**Task:** which key pairs share a slot? Can one Cluster script update both Alice's and Bob's quotas in a single `FCALL`?

**Answer:** Alice's pair shares a slot and Bob's pair shares a slot; Alice and Bob do not share a hash tag, so they cannot automatically transact atomically across two primaries in one script.

### Exercise 10 — Retrying After Timeout

Redis deducted quota 3 → 2 and the response was lost. The client retries the same request R1.

**Task:** explain the risk, and propose a request ID marker, marker TTL, payload fingerprint, post-timeout state checks, and strategy when a database is the source of truth.

**Answer:** blind retries can deduct 2 → 1; use an idempotency marker checked and updated in the same script on the same slot when Redis holds state. For cross-system exact money/quota, rely on transactions/ledgers in the primary data store.

### Exercise 11 — Testing Scripts Failing Before vs. After Writes

Write two scripts:

1. Script A validates invalid `ARGV` **before** calling `HINCRBY`.
2. Script B calls `HINCRBY` successfully and only then validates `ARGV` and returns an error.

**Task:** run both on lab keys, compare final state, and explain why an "error reply" does not prove zero side effects.

**Answer:** A writes nothing when validation fails; B incremented before returning the error. Move all checks and error-prone commands before writes.

### Exercise 12 — Designing Bounded-Work Cost

A script currently uses:

```lua
-- PSEUDOCODE: DO NOT run directly on production data.
local all = redis.call('SMEMBERS', KEYS[1])
for _, id in ipairs(all) do
    -- multiple redis.call calls per id
end
```

**Task:** analyze why this is O(N) and blocks the server; design a Java worker processing batches of 100–1,000 items with cursor/checkpoint, idempotency, and a short function per batch. If you loop `SSCAN` **inside Lua until finished**, does it still block?

**Answer:** yes; the entire script still occupies execution continuously. Split the workload across multiple requests outside Redis Lua to yield to other commands and control timeouts.

## 22. Self-Check Questions

1. Why is a standalone `INCR` atomic while Java `GET` + `SET` has a race?
2. In what sense does Redis Lua ensure isolation between commands?
3. If a Lua script errors after a `SET`, does Redis automatically roll back `SET`?
4. How do `MULTI/EXEC` and `WATCH` differ regarding conditional checks and retries?
5. How do `EVAL` and `EVALSHA` differ regarding source transmission and script caching?
6. Why must key arguments go into `KEYS` instead of being hidden in `ARGV`?
7. Does Lua indexing for `KEYS`/`ARGV` start at 0 or 1?
8. How do `redis.call` and `redis.pcall` differ in error handling?
9. Does `redis.pcall` roll back when a subsequent command errors?
10. What role does `SET KEEPTTL` play when a script updates a String?
11. Why can `SET NX PX` replace Lua for simple locking?
12. Why doesn't token compare-and-delete stop a stale worker from writing to a DB after lease expiry?
13. Why does a 500 ms script loop affect the p99 latency of unrelated `GET` commands?
14. When `lua-time-limit` is exceeded, does Redis automatically kill and roll back the script?
15. Under what condition are `SCRIPT KILL`/`FUNCTION KILL` permitted?
16. Why is `SHUTDOWN NOSAVE` not a normal recovery procedure?
17. Why does `SCAN` inside a Lua loop fail to make the script non-blocking?
18. Why must element counts in `KEYS`/`ARGV` and batch sizes be bounded?
19. Why don't `SCRIPT LOAD`/`EVALSHA` eliminate Lua execution CPU cost?
20. When should a client fall back from `EVALSHA` to `EVAL`?
21. Do Redis Functions automatically prevent scripts from blocking the server?
22. How do the lifecycles of `EVAL` cache and `FUNCTION LOAD` differ?
23. When can `FCALL_RO` be used?
24. What does having two keys share a hash tag mean in Redis Cluster?
25. Why can't a single script form a transaction across two primaries?
26. Does a Java timeout prove the Redis script did not execute?
27. Why are request IDs and marker TTLs part of idempotency?
28. Does an atomic Redis command prove writes survive failover durably?
29. Why aren't Redis command p95/p99 metrics enough to describe a service's overall HTTP p99?
30. When should Redis Lua be replaced by a database transaction/outbox?

## 23. Implementation Checklist and Summary

| Item | What to verify |
|---|---|
| **Necessity** | Could a single command or `MULTI/EXEC`/`WATCH` solve it better? |
| **Atomicity** | Exact key/server boundary; no other commands interleaving |
| **Rollback** | Not automatic; validate all predictable conditions before writes |
| **Inputs** | Correct `KEYS`/`ARGV` order, integer/range bounds, namespaces, and permissions |
| **Cost** | Bounded keys/commands/loops; never scan the entire keyspace |
| **Busy/liveness** | Understand `lua-time-limit`, `BUSY`, `SCRIPT KILL`/`FUNCTION KILL` |
| **Client** | Timeouts, `NOSCRIPT`, reply types, backoff, and circuit breakers |
| **Idempotency** | Request ID, marker TTL, payload fingerprint, and retry window |
| **Cluster** | Same slot for multi-key calls; avoid abusing global hash tags |
| **Functions** | Versioned library source, `FUNCTION LOAD`, `FCALL`/`FCALL_RO`, rollout |
| **Durability** | AOF/RDB, replication/failover, source of truth/rebuild |
| **Security** | ACL/TLS, no user-supplied raw Lua/`KEYS`, no secret logging |
| **Performance** | CPU, queue wait, normal-command and script p95/p99, memory |
| **Operations** | Long-script runbook, never routine `SHUTDOWN NOSAVE` |
| **Validation** | Lab race/error/timeout tests, bounded load tests without triggering real `BUSY` |

### Quick Reference Table

| Tool | When to choose | What to avoid |
|---|---|---|
| `INCR/INCRBY/HINCRBY` | Simple atomic counters | Unnecessary Lua |
| `SET NX PX` | Simple locks/leases | Acquiring a lock without TTL |
| `MULTI/EXEC` | Multiple fixed commands run sequentially | Thinking runtime rollback exists |
| `WATCH` | Client-side optimistic checks | Infinite retries under high contention |
| `EVAL` | Short server-side conditional writes | Building dynamic source per request |
| `EVALSHA` | Reusing cached scripts | Assuming cache never vanishes |
| `redis.call` | Redis commands with direct error propagation | Writing before validating |
| `redis.pcall` | Handling expected command errors | Mistaking it for rollback |
| `FCALL` | Reusable logic managed by Redis Functions | Long blocking functions |
| `FCALL_RO` | Functions declared `no-writes` | Calling write functions |
| Bounded Lua batch | Few keys/items needing atomicity | Scanning entire keyspace inside |
| Java worker + Streams | Long ETL/batching, retries/checkpoints | Using `EVAL` as a background job |
| Database transaction | Money, inventory, cross-system truth | Relying solely on atomic Redis scripts |

**Conclusion:** the power of Lua and Redis Functions lies in bringing a **small, bounded check–update step** close to the data so other clients cannot interleave commands in between. The price is that the script/function **keeps the server busy for its entire duration**. To use them safely, validate everything before writing, harbor no illusions about rollback, bound CPU/responses, measure p95/p99, and design proper idempotency and durability. For critical transactions spanning beyond one Redis server or across databases, use an authoritative transactional boundary rather than treating Lua as magic.

### Official Redis Documentation

- [Redis programmability — Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — `EVAL`, script cache, and execution rules.
- [EVAL](https://redis.io/docs/latest/commands/eval/) and [EVALSHA](https://redis.io/docs/latest/commands/evalsha/) — passing `KEYS`/`ARGV` and invoking scripts.
- [SCRIPT LOAD](https://redis.io/docs/latest/commands/script-load/) and [SCRIPT KILL](https://redis.io/docs/latest/commands/script-kill/) — caching/killing scripts.
- [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/) — libraries, registering functions, `FCALL`.
- [FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/), [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/), and [FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/).
- [MULTI](https://redis.io/docs/latest/commands/multi/), [EXEC](https://redis.io/docs/latest/commands/exec/), [WATCH](https://redis.io/docs/latest/commands/watch/) — transactions/optimistic concurrency.
- [Redis distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — tokens and lock safety.
- [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) — diagnosing latency, slow commands, and runtime issues.
