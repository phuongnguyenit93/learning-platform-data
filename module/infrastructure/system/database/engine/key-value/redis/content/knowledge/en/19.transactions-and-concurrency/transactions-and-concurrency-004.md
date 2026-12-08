# Rollback Limitations and the Meaning of Atomicity

Redis is known for fast operations on Strings, Hashes, Sets, Sorted Sets, and Streams. In real-world applications, multiple Java processes may concurrently update the same key or group of keys: incrementing visit counts, reserving inventory, transferring points, or recording task state. When updates must satisfy a business invariant, the critical question is: **"Does atomic execution mean every change is automatically undone if one step fails?"**

The answer is **no**. Redis provides the `MULTI`/`EXEC` transaction mechanism and server-side scripting with Lua/Redis Functions, allowing multiple operations to execute **consecutively without commands from other clients interleaving** within the relevant server scope. However, Redis **does not provide SQL-style rollback** for commands that already succeeded when a subsequent command fails at runtime. Understanding this difference accurately is essential for designing transactions, concurrency control, and error handling without corrupting data.

This lesson belongs to the **Transactions and Concurrency** chapter of the Redis module. The content progresses from single-command atomicity to `MULTI`/`EXEC`, `WATCH`, `DISCARD`, queue-time vs. runtime errors, Lua script limitations, Java examples, and strategies for check–write–recover workflows in critical business logic.

## 1. Learning Objectives

After studying this lesson, you can:

- Explain **atomicity**, **isolation**, **durability**, and **rollback**, and why they are not synonymous.
- Distinguish the atomicity of **a single Redis command** from the execution isolation of **a `MULTI`/`EXEC` transaction**.
- Use `MULTI`, `EXEC`, `DISCARD`, `WATCH`, and `UNWATCH` at the right moments.
- Predict outcomes when a command errors **before `EXEC`** or **while `EXEC` is running**.
- Demonstrate that runtime errors **do not automatically undo** other commands that already succeeded in the transaction.
- Design conditional updates using `WATCH` or Lua/Functions and guard failure cases before writing.
- Distinguish **non-interleaving**, **all-succeeding**, **exactly-once execution**, and **durability across failover**.
- Build tests and production observability to prevent lost updates, duplicate processing, and half-applied data states.

## 2. Four Concepts That Must Be Kept Separate

In databases, words like "transaction," "atomic," and "correctness" are easily conflated. When discussing Redis, you must define the exact **scope**.

| Concept | Question to Answer | What Redis Guarantees / Limits |
| --- | --- | --- |
| **Atomic operation** | Can another client interleave mid-operation? | A single Redis update command runs as a single execution unit on the relevant server |
| **Isolation / serial execution** | Can other commands interleave among commands in `EXEC`? | No; Redis runs the transaction queue consecutively |
| **Rollback** | Does one failing command reverse prior commands that already ran? | **No** automatic rollback for runtime errors inside a transaction |
| **Durability** | Is a successfully returned result guaranteed to survive every failure? | Depends on AOF/RDB, replication, failover, and configuration; not guaranteed by `EXEC` alone |
| **Idempotency** | Does resending the same request apply the effect again? | Not automatic; depends on the command and event identification |

### 2.1. Atomicity in Redis Does Not Mean "All-or-Nothing" on Runtime Errors

In many relational database management systems, a transaction can be **ROLLED BACK** on error, returning data to its state before the transaction began. Redis `MULTI`/`EXEC` is designed differently: commands are queued and then executed sequentially. If a queued command encounters a data-type or value error **at runtime**, Redis still continues executing the remaining commands.

Therefore, when saying "Redis transactions are atomic," you must explicitly add **in the sense that commands execute without interleaving**. Do not infer further that "if one step fails, every step already run will be reversed."

### 2.2. A Single Command Can Be Atomic Enough Without a Transaction

Redis provides many single-command atomic operations:

```redis
INCR page:views
INCRBY account:points 5
HINCRBY product:101 stock -1
ZINCRBY leaderboard 10 user:42
SET lock:job-1 token-abc NX PX 30000
MSET config:a one config:b two
```

For example, two workers calling `INCR counter` do not need to run `GET counter` then `SET counter newValue` in Java. Redis processes each increment as a separate unit, avoiding **lost updates** from manual read–write pairs.

However, `HINCRBY stock -1` can still drive stock negative without a business condition check, and `ZINCRBY` can still double-add if the same event is retried. **Atomicity of an update operation does not automatically validate pre-update conditions or event uniqueness.**

## 3. MULTI and EXEC: Queue Commands, Then Execute Consecutively

### 3.1. Basic Syntax

```redis
MULTI
INCR stats:views
INCR stats:downloads
EXEC
```

Behavior:

1. `MULTI` starts a transaction on the **current connection**.
2. Subsequent commands are **placed into the queue** and typically return `QUEUED`; they have not updated data yet.
3. `EXEC` executes the queued commands in the order sent.
4. `EXEC` returns an **array of results**, each element corresponding to a command in the transaction.
5. Redis does not execute commands from other clients in between commands of the `EXEC` queue on the same execution server scope.

Example in a continuous `redis-cli` session:

```text
> DEL demo:tx:views demo:tx:downloads
(integer) 0
> MULTI
OK
> INCR demo:tx:views
QUEUED
> INCR demo:tx:downloads
QUEUED
> EXEC
1) (integer) 1
2) (integer) 1
```

The `DEL` output assumes the demo keys did not previously exist; if they did, the `DEL` count may differ. The key point to remember is that the `INCR` commands **only run when `EXEC` is called**.

### 3.2. Do Not Use a New Connection Per Line

`MULTI` and the transaction queue belong to **connection state**. For example:

```text
redis-cli MULTI
redis-cli INCR demo:tx:views
redis-cli EXEC
```

is not the right way to run a transaction if each command spawns **a separate connection**. `EXEC` on a new connection does not have the queue from the earlier `MULTI`.

Use interactive `redis-cli` on the same connection, or a Redis client's transaction API that guarantees the same connection from `MULTI` through `EXEC`.

### 3.3. Visibility Across Clients

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary
    participant B as Client B
    A->>R: MULTI
    R-->>A: OK
    A->>R: INCR counter:a
    R-->>A: QUEUED
    B->>R: GET counter:a
    R-->>B: Value before EXEC
    A->>R: INCR counter:b
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Run INCR a, INCR b consecutively
    R-->>A: [newA, newB]
    B->>R: MGET counter:a counter:b
    R-->>B: Observe state after EXEC
```

In the example, B's `GET` happens **before `EXEC`**, so it sees the old value. If B sends commands while A is building the queue, they can still execute. What **does not happen** is B running a command between `INCR a` and `INCR b` *while Redis is executing `EXEC` itself*.

This is execution-turn isolation, **not locking the entire database from `MULTI` until `EXEC`**.

## 4. Three Points Where Errors Can Occur

To understand rollback limitations, distinguish **errors while queuing**, **errors while executing a queued command**, and **network/server failures leaving the client unsure whether commands ran**.

| Phase | Examples | Impact |
| --- | --- | --- |
| **Queue-time**: between `MULTI` and `EXEC` | Wrong argument count, unknown command | Redis rejects queuing the command; `EXEC` can discard the entire transaction |
| **Execution-time**: inside `EXEC` | `WRONGTYPE`, non-integer value | That command fails while other commands still run; **no rollback** |
| **Transport/failover**: before receiving result | Timeout, network drop, primary failure | Client may not know whether transaction executed; must avoid blind retry |

### 4.1. Queue Error: EXECABORT

Example of a command with wrong argument count:

```text
> MULTI
OK
> INCR demo:tx:counter extra
(error) ERR wrong number of arguments for 'incr' command
> SET demo:tx:other "value"
QUEUED
> EXEC
(error) EXECABORT Transaction discarded because of previous errors.
```

Modern Redis detects queue-time errors and causes `EXEC` to discard the queue; `SET demo:tx:other`, even though queued, **does not execute**. This automatic abort behavior has been present since Redis **2.6.5**.

**Do not conclude that Redis performed a rollback in this example**: the commands never executed, so there were no changes in the transaction to reverse.

### 4.2. Runtime Error: Other Commands Still Run

Deterministic test using a String key:

```redis
DEL demo:tx:runtime
MULTI
SET demo:tx:runtime "text-not-a-list"
LPUSH demo:tx:runtime "item"
GET demo:tx:runtime
EXEC
```

Result looks like:

```text
1) OK
2) (error) WRONGTYPE Operation against a key holding the wrong kind of value
3) "text-not-a-list"
```

Here:

1. `SET` succeeds and stores a String.
2. `LPUSH` is syntactically valid, but has the wrong data type when running against a String, resulting in `WRONGTYPE`.
3. `GET` **still executes** and sees `"text-not-a-list"` created by `SET`.

This very example proves Redis **does not undo `SET` just because `LPUSH` failed**. There is no `ROLLBACK` command to restore the entire pre-`EXEC` state.

### 4.3. Do Not Ignore Individual EXEC Result Elements

In many Java libraries, transaction methods return a `List<Object>` or corresponding result collection; an element may carry an error. Depending on the client, runtime errors may surface as an exception on one element, a call-level exception, or a dedicated result structure.

**Merely seeing that `EXEC` returned a response is not enough to declare the business transaction successful.** You must inspect each expected command result and handle partial-effect cases.

## 5. Imbalance Example When Transferring Points Between Two Keys

Suppose an application wants to transfer **30 points** from `account:A` to `account:B`:

```redis
SET demo:tx:account:A 100
SET demo:tx:account:B "invalid-number"
```

Worker executes:

```redis
MULTI
DECRBY demo:tx:account:A 30
INCRBY demo:tx:account:B 30
EXEC
```

Reply:

```text
1) (integer) 70
2) (error) ERR value is not an integer or out of range
```

Post-`EXEC` state:

```redis
GET demo:tx:account:A
GET demo:tx:account:B
```

```text
account:A = "70"
account:B = "invalid-number"
```

This state **violates the point-transfer invariant**: A was deducted, B was not credited. Redis followed its transaction semantics faithfully: commands did not interleave, yet a runtime error did not automatically undo the other command.

### 5.1. Why Putting Both Commands in MULTI Is Not Enough

`MULTI` does not know the business rule "transfer only if both accounts hold valid integers and A has sufficient balance." Redis does not perform validation and roll back upon finding a wrong-type value.

Adding check commands inside the same `MULTI` is also insufficient:

```redis
MULTI
GET demo:tx:account:A
GET demo:tx:account:B
DECRBY demo:tx:account:A 30
INCRBY demo:tx:account:B 30
EXEC
```

When `GET` is placed inside the transaction, the client only receives `QUEUED` and **cannot use those `GET` values to decide whether to queue `DECRBY` before `EXEC`**. Waiting for `EXEC` to return results means the writes have already happened.

### 5.2. Is "Fixing Backward" After an Error a Rollback?

The application might try calling:

```redis
INCRBY demo:tx:account:A 30
```

to refund 30 points. However, between `EXEC` finishing and the compensating command running, another client might have updated A; other risks include:

- Network timeout leaving it unclear whether the compensating command ran.
- Compensation job dispatched twice, adding **60 points**.
- External systems already observed the balance of 70 or triggered other side effects.
- B might have been fixed and received the transfer on another retry.

This is **compensation (business-level reversal)**, not atomic Redis rollback. Event IDs, transaction states, reconciliation records, and idempotency rules are required to compensate safely.

## 6. DISCARD: Canceling the Queue Before Execution, Not ROLLBACK

`DISCARD` clears queued commands and ends transaction mode on the current connection:

```redis
SET demo:tx:discard 10
MULTI
INCRBY demo:tx:discard 5
DISCARD
GET demo:tx:discard
```

The `GET` result is `"10"` because the increment **was never executed**. `DISCARD` does not "revert 15 back to 10"; the value 15 was never written.

Cases:

| State | What Does `DISCARD` Do? |
| --- | --- |
| After `MULTI`, before `EXEC` | Drops the queue; runs none of its commands |
| `WATCH` called before `MULTI` | `DISCARD` also clears key watching on the connection |
| `EXEC` already finished | No open transaction left to roll back; `DISCARD` does not restore data |
| A command sent **outside** `MULTI` | `DISCARD` has no effect on it |

**Never write a workflow "`EXEC` returns error → `DISCARD` to roll back."** Once `EXEC` has run, `DISCARD` has no reversal effect.

### 6.1. Why Doesn't Redis Have ROLLBACK?

Redis documents that transactions do not support rollback. Redis's design favors a simple execution model, avoiding the overhead of maintaining undo logs and keeping performance high, while operations are generally small, discrete data commands.

The application's solution is not to try recreating `ROLLBACK` with post-error commands, but to **detect failure conditions before writing**, guard commands that might fail at runtime, and implement separate compensation/reconciliation when business rules require it.

## 7. WATCH: Optimistic Locking and Pre-Execution Abort

`WATCH` monitors one or more keys to implement an optimistic **check-and-set** (CAS) pattern:

```redis
WATCH key [key ...]
```

Correct flow:

1. `WATCH` the relevant keys.
2. Read data with `GET`/`HGET` and evaluate conditions **before `MULTI`**.
3. If the condition fails, call `UNWATCH` and return a business error without writing.
4. If the condition passes, call `MULTI`, queue the write commands, then `EXEC`.
5. If a watched key was modified before `EXEC` runs, **Redis aborts the transaction before executing any queued command**.
6. If there is no conflict, `EXEC` runs the queue and returns per-command results; **runtime errors must still be checked**.

### 7.1. Example: Selling One Item When in Stock

Suppose `demo:tx:inventory:sku1` stores stock quantity `1`:

```redis
SET demo:tx:inventory:sku1 1
WATCH demo:tx:inventory:sku1
GET demo:tx:inventory:sku1
```

The client sees `1`, determines stock is available, and executes:

```redis
MULTI
DECR demo:tx:inventory:sku1
EXEC
```

If no client modified the watched key, `EXEC` returns an array containing `0`. If another client modified the key between `WATCH` and `EXEC`, Redis returns **null** for `EXEC` without running `DECR`.

In Java code, after receiving null on conflict, you can retry from the start within a **bounded** number of attempts, but you must re-read inventory because conditions may have changed.

### 7.2. Illustrating Two Clients Competing for the Last Item

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: WATCH inventory
    B->>R: WATCH inventory
    A->>R: GET inventory
    R-->>A: 1
    B->>R: GET inventory
    R-->>B: 1
    A->>R: MULTI / DECR / EXEC
    R-->>A: [0]
    B->>R: MULTI / DECR / EXEC
    R-->>B: null (watch conflict)
    Note over B: Re-read, do not sell when stock = 0
```

The protection comes from **one client modifying the watched key causing the other client's EXEC to abort before running its queue**. Neither worker holds an "exclusive lock" starting from `WATCH`.

### 7.3. WATCH Does Not Automatically Guarantee All Commands Are Safe

WATCH protects against modifications by other clients to **watched keys** before `EXEC`. It does not:

- Block all other clients from reading/writing while WATCH is active.
- Check conditions on keys you **forgot to WATCH**.
- Automatically detect an unparseable non-numeric value unless the application checks it.
- Roll back when a wrong-type command fails during an active `EXEC`.
- Prevent a retried request from incrementing/decrementing a second time.

According to Redis documentation, modifying, deleting, or expiring a watched key can also cause `EXEC` to abort; since Redis **6.0.9**, key expiration counts as a modification that aborts the transaction.

## 8. UNWATCH and Connection State

`UNWATCH` stops watching keys that were `WATCH`ed, **without starting a transaction** or writing data:

```redis
WATCH demo:tx:inventory:sku1
GET demo:tx:inventory:sku1
UNWATCH
```

After `UNWATCH`, the client no longer uses conflict detection from that WATCH. Calling `EXEC` after a new `MULTI` will not check changes to the unwatched keys.

Points to remember:

- `WATCH` is set on the **connection**, not inside a Java object usable across arbitrary connections.
- `EXEC` or `DISCARD` ends the WATCH scope for that transaction.
- When business conditions fail before `MULTI`, call `UNWATCH` to avoid leaving unintended watch state behind.
- You generally cannot issue a new `WATCH` **inside** an already started `MULTI`; do it beforehand.
- If the client uses a connection pool, the transaction callback must use the same connection for WATCH/read/MULTI/EXEC; never leak connections or WATCH state to another request.

## 9. Distinguishing Two Ways a Transaction "Cancels"

| Scenario | Did the Queue Run? | Was Data Modified by Transaction Commands? | Is There Rollback? |
| --- | --- | --- | --- |
| `DISCARD` before `EXEC` | No | No | Not needed |
| Queue-time error → `EXECABORT` | No | No | Not needed |
| `WATCH` conflict → `EXEC` null | No | No | Not needed |
| Runtime `WRONGTYPE` inside `EXEC` | Other commands may still run | **Possibly yes** | **No** |
| Lost `EXEC` reply after server ran | May have run | **Unknown from client side** | Not auto-restored |

The first three cases can be termed **transactions aborted before writing**, completely different from an undo mechanism for succeeded writes in the fourth case.

## 10. Lua Script Atomicity: Strong Isolation, Still No Rollback

Redis allows `EVAL` or Redis Functions to run a block of logic on the server. During execution, a synchronous script prevents commands from other clients from interleaving between Redis commands run by the script.

```redis
EVAL "return redis.call('INCR', KEYS[1])" 1 demo:tx:lua:counter
```

This increments inside a script. Lua's maximum integer precision relative to Java and Redis integers must be managed separately when handling very large numbers.

### 10.1. A Script Erroring After a Write Can Still Leave Changes

Illustrative example:

```redis
DEL demo:tx:lua:partial
EVAL "redis.call('SET', KEYS[1], 'hello'); return redis.call('LPUSH', KEYS[1], 'x')" 1 demo:tx:lua:partial
GET demo:tx:lua:partial
```

`EVAL` raises a `WRONGTYPE` error when `LPUSH` operates on the String just written by `SET`, yet the subsequent `GET` **still returns `"hello"`**. Redis **does not roll back** `SET` just because the script terminated with an error.

This is the difference between:

- **Atomic execution/isolation:** no commands from other clients interleave between `SET` and `LPUSH` inside the script.
- **All-or-nothing failure semantics:** when `LPUSH` fails, `SET` is not automatically undone.

Even using `redis.pcall` in Lua to catch errors and branch accordingly **does not automatically generate an undo log**. Unexpected failures like memory limits, wrong data types, invalid arguments, or logic errors after a write step must be considered before shipping to production.

### 10.2. Principles for Safer Script Writing

For an operation modifying multiple values conditionally:

1. Validate inputs, numeric formats, and key meanings.
2. **Read all required data** and verify types/conditions before starting any writes.
3. Compute new values and check min/max, large integers, or overflow.
4. Execute write commands only after every condition is valid.
5. Inspect results, record a request ID when deduplication is required, and prepare reconciliation for unavoidable errors.

Nothing in `EVAL` makes errors **after a write** harmless. Correctness depends on script and data design.

## 11. Lua Example: Transferring Points with Pre-Write Checks

Suppose each account is represented by **a Redis String holding a non-negative integer**, not a Hash or arbitrary string. The business logic only permits transfers when:

- The two keys are distinct and both exist.
- Both values are valid integers within the application's point range.
- The transfer amount is a positive integer.
- The source account has sufficient points and the destination does not exceed the cap.

Here is one way to reduce partial-update risk by **validating first, writing later** inside a single Lua script:

```lua
-- KEYS[1] = demo:tx:{group1}:from
-- KEYS[2] = demo:tx:{group1}:to
-- ARGV[1] = amount, e.g. "30"
--
-- Illustrative point range: 0..1000000000.
-- Do not use this script as a real payment system.

if KEYS[1] == KEYS[2] then
    return redis.error_reply("source and destination must differ")
end

local amount = tonumber(ARGV[1])
if not amount or amount ~= math.floor(amount)
   or amount <= 0 or amount > 1000000000 then
    return redis.error_reply("invalid amount")
end

-- GET returns nil if key is missing; wrong type errors before writing.
local fromText = redis.call("GET", KEYS[1])
local toText = redis.call("GET", KEYS[2])
if not fromText or not toText then
    return redis.error_reply("missing account")
end

local from = tonumber(fromText)
local to = tonumber(toText)
if not from or not to or from ~= math.floor(from)
   or to ~= math.floor(to) or from < 0 or to < 0
   or from > 1000000000 or to > 1000000000 then
    return redis.error_reply("invalid account balance")
end

if from < amount then
    return redis.error_reply("insufficient points")
end
if to + amount > 1000000000 then
    return redis.error_reply("destination limit exceeded")
end

-- Begin writing only after all conditions are valid.
redis.call("DECRBY", KEYS[1], tostring(amount))
redis.call("INCRBY", KEYS[2], tostring(amount))
return {from - amount, to + amount}
```

This can be tested in Java or via `EVAL`, passing the script through an appropriate tool/client. Notice the source and destination keys share the hash tag `{group1}` to satisfy the **same hash slot** requirement in Redis Cluster:

```redis
SET demo:tx:{group1}:from 100
SET demo:tx:{group1}:to 40
```

After calling the script with `amount=30`, the expected business state is `70` for source and `70` for destination.

### 11.1. Safer Script, Still No True Rollback

Why does the example enforce a modest upper bound? Redis `INCRBY`/`DECRBY` uses signed 64-bit integers, whereas numbers in Redis Lua are handled as numbers with precision representation limits. By capping application points at 1 billion, the script avoids large-integer addition issues within **the example's scope**; do not assume arbitrary int64 values are safe when computed via Lua numbers.

Remaining limitations:

- Infrastructure failures, out-of-memory conditions, or errors **after the first write command** can still leave partial effects; Redis does not automatically roll back scripts.
- Without careful condition checks, a script can still write invalid business state even without interleaving.
- If the response is lost after Redis executes, re-invoking the script **can transfer another 30 points a second time**.
- If two keys live in **different slots** in Redis Cluster, you cannot assume a single-node script updates both atomically.
- If financial accuracy or cross-system reconciliation is needed, use an authoritative source of truth, ledger, and proper transactions outside this example.

**Bottom line:** good design is not "write and pray Redis undoes it," but **checking sufficient conditions before starting non-rollbackable writes**.

## 12. Idempotency: Avoiding Running the Same Request Twice

Suppose Java sends:

```text
Request: transfer-id = tx-901, from = A, to = B, amount = 30
Client -> Redis: EVAL transfer script
Redis executes A -= 30, B += 30
Response lost due to timeout
Client automatically retries EVAL
Redis executes A -= 30, B += 30 a second time
```

Each execution may follow Redis rules without interleaving. Yet business logic wants **each transfer-id applied only once**. That is *idempotency*, which is distinct from isolation.

### 12.1. A Stable Identifier Per Request

The application should assign a unique **operation ID** within the business scope and keep it unchanged across all retries:

```text
requestId = transfer:tx-901
from = account:A
to = account:B
amount = 30
```

Do not generate a new UUID for each Redis call belonging to **the same request**. Conversely, never reuse a request ID for a different payload; when a duplicate ID arrives with different content, reject it.

### 12.2. The Marker Must Accompany the Write Logic

An error-prone pattern:

```text
SET marker:tx-901 done NX EX 86400
if OK:
    DECRBY account:A 30
    INCRBY account:B 30
```

If the process dies right after `SET marker` before performing the transfer, a retry sees the marker and skips: **missing point transfer**. Reversing the order—writing first and setting the marker afterward—means the process can die after writing and a retry **transfers a second time**.

You can combine marker check, balance check, both account updates, and marker save inside a **carefully designed and error-tested** Lua/Function, but keep in mind:

- Lua still has **no rollback** if an error happens after a write step.
- Markers have a TTL; expiration allows replaying the same ID unless a durable layer protects against it.
- Must validate payload mismatches on duplicate IDs and satisfy same-hash-slot placement in Cluster.
- Failover/replication/persistence may still require reconciliation and recovery.

For financial transactions or queues needing exactly-once semantics, a **database transaction and idempotency ledger** are usually more suitable as the source of truth; Redis can serve to cache state and offload traffic.

## 13. Pipelining Is Not MULTI/EXEC

*Pipelining* lets a client send multiple Redis commands without waiting for each reply, reducing round trips. However, **plain pipelining does not turn commands into an isolated transaction**.

```text
Plain pipeline:
    Client A sends INCR a
    Client A sends INCR b
    Client B can be processed between A's commands

MULTI/EXEC:
    Client A queues INCR a, INCR b
    Client A calls EXEC
    Redis runs INCR a then INCR b consecutively
    No other client's command interleaves while EXEC runs
```

| Characteristic | Pipeline | MULTI/EXEC | Lua/Function |
| --- | --- | --- | --- |
| Primary purpose | Reduce round-trip cost | Isolate command group at execution | Conditional logic on the server |
| Can other clients interleave? | **Yes** | No while `EXEC` is running | No while script/function is running |
| Read intermediate results to decide next step | Typically no within sent batch | No, commands queued before `EXEC` | Yes, directly in the script |
| Rollback on runtime error | No | **No** | **No** |
| Must handle timeouts and retries | Yes | Yes | Yes |

Some clients implement transactions over a pipeline to save round trips; read the actual API documentation rather than assuming server guarantees just from names like "pipeline" or "transaction pipeline."

## 14. Atomicity Does Not Mean Durability

A transaction may execute on a Redis primary and return success, yet if the primary dies before data is persisted or replicated to the replica promoted next, recent updates can still be lost.

Related mechanisms:

| Mechanism | What It Protects | What It Does Not Automatically Protect |
| --- | --- | --- |
| `MULTI/EXEC` | Prevents other commands from interleaving during queue execution | No runtime-error rollback, no duplicate-retry protection |
| `WATCH` | Aborts before running if watched keys changed | Does not guarantee persistence after crash |
| AOF | Logs operations for recovery per config | Does not guarantee every acknowledged write is fsynced immediately |
| RDB | Point-in-time data snapshots | Can lose writes since the latest snapshot |
| Replication | Copies data from primary to replicas | Usually asynchronous; lag may exist |
| `WAIT` | Waits for replicas to acknowledge receiving writes per demand | Does not turn the system into strongly synchronous consensus/rollback |

Redis writes transactions to the AOF using framing/markers that detect an AOF truncated mid-transaction; if an incomplete AOF is detected at startup, mechanisms exist to check/repair and discard the incomplete portion. That is **log-recovery behavior**, not business-logic rollback caused by `WRONGTYPE` inside `EXEC`.

### 14.1. Timeouts Do Not Tell You Whether Commit Happened

Scenario:

```mermaid
sequenceDiagram
    participant A as Java API
    participant R as Redis primary
    A->>R: EXEC [DECR A, INCR B]
    Note over R: Both commands execute
    R--xA: Reply lost on network
    Note over A: Timeout - unknown outcome
    A->>R: Retry same operation (if no ID)
    Note over R: May execute a second time
```

The client **must not** infer from a timeout that Redis definitely ran nothing. Conversely, receiving an `EXEC` reply does not prove durability across all replicas. State must be verified via request ID, authoritative data sources, and recovery procedures.

### 14.2. Atomicity in Redis Cluster

Redis Cluster partitions keys across **hash slots**. A transaction or Lua script touching multiple keys must satisfy same-slot constraints as required by the server; `MULTI` cannot create an atomic transaction across shards.

Example of two keys sharing a hash tag:

```text
bank:{customer-group}:A
bank:{customer-group}:B
```

They will belong to the same slot in the cluster. However, forcing too many keys into one hash tag can create a hotspot. If business logic requires transactions across shards, adopt an appropriate architecture instead of assuming Redis supports distributed transactions/rollback like an RDBMS.

## 15. Java: Handling WATCH, EXEC, and Errors Explicitly

This example designs an adapter **independent of specific Jedis/Lettuce/Spring Data Redis versions**. The reason for not hard-coding a library signature is that connection management, result types, and timeouts vary across clients. The methods below represent Redis commands; in a real implementation, the adapter must maintain **the same connection**.

```java
import java.util.List;
import java.util.Objects;

public final class InventoryReservation {

    public interface RedisTxSession extends AutoCloseable {
        void watch(String key);      // WATCH key
        String get(String key);      // GET key
        void multi();                // MULTI
        void decrement(String key);  // DECR key -> QUEUED
        ExecOutcome exec();          // EXEC
        void unwatch();              // UNWATCH
        void discard();              // DISCARD, if MULTI is open
        @Override void close();
    }

    public interface SessionFactory {
        RedisTxSession open();
    }

    public record ExecOutcome(
            boolean watchConflict,
            List<Object> replies) {
    }

    private final SessionFactory sessions;
    private static final int MAX_ATTEMPTS = 5;

    public InventoryReservation(SessionFactory sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    public boolean reserveOne(String inventoryKey) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (RedisTxSession tx = sessions.open()) {
                tx.watch(inventoryKey);

                String raw = tx.get(inventoryKey);
                if (raw == null) {
                    tx.unwatch();
                    return false;
                }

                long current;
                try {
                    current = Long.parseLong(raw);
                } catch (NumberFormatException e) {
                    tx.unwatch();
                    throw new IllegalStateException("Invalid stock", e);
                }

                if (current <= 0) {
                    tx.unwatch();
                    return false;
                }

                tx.multi();
                tx.decrement(inventoryKey); // QUEUED, not yet decremented

                ExecOutcome outcome = tx.exec();
                if (outcome.watchConflict()) {
                    // EXEC null: no commands in the transaction ran.
                    continue;
                }
                if (outcome.replies() == null
                        || outcome.replies().size() != 1
                        || !(outcome.replies().get(0) instanceof Long)) {
                    throw new IllegalStateException("Unexpected EXEC result");
                }
                return true;
            }
        }
        throw new IllegalStateException("Too much contention");
    }
}
```

### 15.1. Essence of the Example

- `WATCH` monitors stock; `GET` reads **before `MULTI`** so the application can validate.
- `DECR` sits inside `MULTI` and does not run before `EXEC`.
- When `EXEC` returns null due to conflict, **no decrement in that attempt was applied**, so retrying after re-reading new data is possible.
- If `EXEC` returns an array containing a runtime error, **do not** treat it as success. The adapter must surface errors clearly instead of turning an error into a valid value.
- Each attempt uses a session on the same connection and closes the session afterward.

This example only preserves the invariant **"never decrement negative due to two concurrent clients racing for inventory"** if all other writers follow a compatible update model. If another service calls `SET stock 100` arbitrarily or external database side effects exist, integration logic is still required.

### 15.2. Mandatory Parts of a Production Adapter

The code above is a control-flow model, **not a finished Redis adapter**. With a real library you must:

1. Ensure WATCH/GET/MULTI/DECR/EXEC run on the same connection and never share an active transaction connection with another request.
2. Distinguish an `EXEC` **null due to WATCH** from **protocol errors, timeouts, or connection drops**.
3. Map each `EXEC` result element according to the client's types.
4. Handle exceptions between `MULTI` and `EXEC` with `DISCARD` if the connection is still usable; never reuse a connection with an incomplete transaction.
5. Configure retries **only for confirmed unwritten conflicts**. For network errors after `EXEC`, use a request ID or verify from the source; never blindly retry decrements.
6. Enforce retry limits, backoff, and contention metrics; never spin infinitely on a hot key.

**Note on exceptions when `EXEC` loses its reply:** you cannot distinguish a watch conflict from an executed transaction from the exception alone. The Java flow in the example assumes `EXEC` outcomes clearly classified by the adapter, and forbids the adapter from treating every exception as a conflict.

## 16. Reproducible Tests: Comparing Four Scenarios

All experiments should use `demo:tx:` or `test:tx:` keys on an isolated Redis instance. The snippets below are **independent scenarios**; do not rely on data from one scenario as the initial state for another.

### 16.1. Scenario A — DISCARD Does Not Execute

```redis
SET test:tx:a 10
MULTI
INCRBY test:tx:a 5
DISCARD
GET test:tx:a
```

**Expected:** `"10"`. `INCRBY` was only queued and then discarded; no rollback needed.

### 16.2. Scenario B — EXECABORT from Queue-Time Error

```text
> DEL test:tx:b
> MULTI
OK
> INCR test:tx:b extra
(error) ERR wrong number of arguments for 'incr' command
> SET test:tx:b 100
QUEUED
> EXEC
(error) EXECABORT Transaction discarded because of previous errors.
> EXISTS test:tx:b
(integer) 0
```

**Expected:** `test:tx:b` still does not exist (assuming no other client wrote to it). `SET` was queued but never executed because the transaction aborted.

### 16.3. Scenario C — Runtime Error Does Not Roll Back

```redis
DEL test:tx:c
MULTI
SET test:tx:c plain-string
LPUSH test:tx:c element
GET test:tx:c
EXEC
```

**Expected:** array `[OK, WRONGTYPE, "plain-string"]`; `GET test:tx:c` afterward still returns the string. This demonstrates that the succeeded command is not undone.

### 16.4. Scenario D — WATCH Conflict Aborts Before Running

**Connection A:**

```redis
SET test:tx:d 5
WATCH test:tx:d
GET test:tx:d
```

**Connection B:** runs after A calls `WATCH` but before A calls `EXEC`:

```redis
SET test:tx:d 10
```

**Connection A** continues on the same connection:

```redis
MULTI
DECR test:tx:d
EXEC
```

**Expected:** `EXEC` returns null due to watch conflict; `test:tx:d` remains `10` (assuming no other writers). A's `DECR` did not run. This is a **pre-write abort**, not a rollback of the subtraction.

### 16.5. Scenario E — Lua Errors After Writing

```redis
DEL test:tx:lua
EVAL "redis.call('SET', KEYS[1], 'alpha'); return redis.call('LPUSH', KEYS[1], 'beta')" 1 test:tx:lua
GET test:tx:lua
```

**Expected:** the script reports `WRONGTYPE`, yet `GET` still returns `"alpha"` because `SET` already ran. Just like transactions, scripts must not be assumed to roll back.

### 16.6. Scenario F — Concurrent Increments Without Lost Updates

Setup:

```redis
SET test:tx:counter 0
```

Have multiple workers send a total of 100 independent `INCR test:tx:counter` commands, ensuring **each command executes exactly once**. The expected final result is `100`. If workers instead run `GET` then `SET`, you can observe lost updates.

However, if an `INCR` request times out and you do not know whether it ran, **you cannot automatically conclude** the executed count is 100. That is a separate retry/idempotency test, not an atomicity test of `INCR`.

## 17. Tool Selection Table by Requirement

| Need | Tool to Consider | Notes on Rollback |
| --- | --- | --- |
| Increment a counter | `INCR`/`INCRBY` | Atomic single command, though retries can add extra increments |
| Set a key only if absent | `SET ... NX` | Check-and-write in one command; not a system-wide lock |
| Run multiple commands consecutively without interleaving | `MULTI`/`EXEC` | **No rollback on runtime errors** |
| Read value, check, then update if unmodified | `WATCH` + `MULTI`/`EXEC` | Conflict aborts before running; must perform bounded retries |
| Branching logic and multiple operations in Redis | Lua/Redis Function | Execution isolation; **no rollback on errors after writes** |
| Reduce round trips for independent commands | Pipeline | **No isolation** unless paired with a transaction |
| Record a business event once despite retries | Request ID + exact idempotency mechanism | Not built into Redis transactions |
| Transfer money and reconcile with another database | Database transaction/ledger, outbox, or saga | Never use Redis MULTI as a distributed transaction |
| Improve recovery when primary fails | Persistence, replication, backups | Does not replace rollback logic or idempotency |

### 17.1. Ask "Which Guarantee Do I Truly Need?"

Before choosing a tool, state the invariant in one sentence:

- "Each view increments the counter by exactly one" → requires event uniqueness, not just `INCR`.
- "Never oversell available inventory" → requires atomic check-and-update or an appropriate script/transaction.
- "If points are deducted from A, they are definitely added to B" → requires validating all conditions before writing, assessing infrastructure failures, and reconciling.
- "If a message is acked, the DB is definitely updated" → requires coordinating external transactions and message state, not just `XACK`.
- "Written data is not lost after a crash" → depends on durability/persistence/replication, not just `EXEC`.

Defining the requirement first avoids picking a feature with the right name but the wrong guarantee.

## 18. Specific Risks with Long Transactions and Hot Keys

Redis executes the `EXEC` queue and scripts on the server without interleaving other clients' commands between their steps. This helps isolation, yet also incurs **the cost of blocking other requests** if the transaction/script is too large.

A transaction queuing hundreds of thousands of commands or a script running heavy loops can:

- Increase P95/P99 latency for other clients.
- Increase response wait times, making timeouts more likely.
- Hold many pending operations in connection queues.
- Put write pressure on AOF/replication and consume CPU.
- Cause careless retry mechanisms to amplify load even further.

**Do not turn every large batch job into a single transaction** just to avoid interleaving. Analyze the level of isolation genuinely needed and split work into controlled batches where business contracts allow.

Under high contention with `WATCH`, many clients may repeatedly abort and retry. Bound retry counts, monitor conflict rates, and consider built-in atomic commands or short Lua scripts when appropriate.

## 19. Monitoring and Failure Diagnostics

| Signal | Likely Indication | Handling Action |
| --- | --- | --- |
| `EXECABORT` | Error while queuing commands | Inspect per-command errors before `EXEC` |
| `EXEC` returns null | `WATCH` saw key modified/expired | Re-read data and perform bounded retry |
| An `EXEC` result element is `WRONGTYPE` | Valid command, wrong key type at runtime | Check impact of other commands; do not assume rollback |
| Lua returns `WRONGTYPE` after a write | Script may already have modified data | Reconcile state; move checks before writes |
| Request times out after `EXEC` | Uncertain whether transaction ran | Request ID, idempotency, query authoritative source |
| Frequent consecutive `WATCH` aborts | Hot key / contended key | Backoff, shorten logic, consider other tools |
| Data mismatch after failover | Replication/persistence lagged behind | Check config, incidents, and reconcile |
| Duplicated data | Non-idempotent retries | Event ID and deduplication ledger |

Useful metrics:

- Counts of successful transactions, `EXECABORT`, WATCH conflicts, and runtime errors.
- Latency of `EXEC` and scripts, especially P95/P99.
- Retry rate and breakdown by retry reason.
- Count of partial-update states detected after runtime errors.
- Replication/persistence lag when high durability is required.
- Count of concurrent requests contending on a hot key.

Never put access tokens, sensitive account values, or confidential payloads in logs. Log **operation IDs**, operation types, errors, and processing states with appropriate data masking.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Redis transaction = SQL transaction, any error rolls back" | Redis **does not roll back** runtime errors inside `EXEC` |
| "`QUEUED` means the command already modified data" | Commands sit in the queue until `EXEC` |
| "`EXEC` returning a reply means all commands succeeded" | The reply can contain **per-element errors** |
| "`DISCARD` after `EXEC` will undo" | `DISCARD` only cancels **unexecuted commands** |
| "`WATCH` locks keys so other clients cannot write" | `WATCH` is **optimistic locking**, does not block writes |
| "WATCH conflict and runtime error are both rollbacks" | Conflict aborts before running; runtime errors can leave writes behind |
| "Lua atomic means errors undo the script" | Scripts prevent interleaving, but **do not undo completed writes** |
| "Pipelining guarantees multiple commands don't interleave" | Plain pipelining primarily reduces round trips |
| "A timeout means the command did not run" | The command may have run while the response was lost |
| "`INCR` is atomic so an event increments only once" | Retried events can increment multiple times |
| "`EXEC` success means durable on every replica" | Durability is a separate concern |
| "MULTI can atomically update any slots in Redis Cluster" | Multi-key transactions are subject to slot constraints |

## 21. Self-Check Exercises

### Exercise 1 — QUEUED

Run `MULTI`, `INCR counter` without sending `EXEC` yet. Will another client reading `counter` see the new or old value?

**Answer:** It sees the old value unless another write occurred. `INCR` was only queued and has not run.

### Exercise 2 — EXECABORT

Inside `MULTI`, a command with the wrong argument count is rejected, and a subsequent `SET x 1` is queued. What will `EXEC` do in modern Redis?

**Answer:** Return `EXECABORT`, executing none of the queued commands in that transaction.

### Exercise 3 — Runtime WRONGTYPE

```redis
MULTI
SET x "hello"
LPUSH x "a"
SET y "done"
EXEC
```

**Question:** What are the final values of `x` and `y`?

**Answer:** `x` is the String `"hello"`; `LPUSH` errors with `WRONGTYPE`; `y` is still written as `"done"`. No rollback for `SET`.

### Exercise 4 — DISCARD

`MULTI` → `INCR c` → `DISCARD`. Was `c` incremented?

**Answer:** No. `DISCARD` clears the queue before execution.

### Exercise 5 — WATCH Conflict

Client A calls `WATCH stock` and reads `stock=2`. Client B changes `stock=1` before A sends `EXEC`. Will A's queued `DECR stock` run?

**Answer:** No; A's `EXEC` returns null, aborting the transaction before write commands execute.

### Exercise 6 — WATCH Does Not Undo Runtime Errors

A `WATCH`es two keys; no other client modifies them, yet when `EXEC` runs, an `INCR` command hits a non-numeric String.

**Question:** Does WATCH roll back the remaining commands?

**Answer:** No. WATCH only checks conflicts before execution; runtime errors can still leave other writes behind.

### Exercise 7 — Lua

A script runs `SET x 1` then `LPUSH x a` and gets `WRONGTYPE`. Can you assume `x` retains its pre-script value?

**Answer:** No. `x` may now be the String `"1"` because `SET` succeeded before the error.

### Exercise 8 — Retries

A client sends `INCRBY points 5`; the server executes it, but the response is lost. The client automatically retries. When both run, how much do points increase?

**Answer:** By `10`. Per-command atomicity does not prevent the same business operation from being applied twice.

### Exercise 9 — Point Transfer

You need to transfer 20 points between two Redis keys, but the destination account currently holds a non-numeric string. Why is `MULTI; DECRBY A 20; INCRBY B 20; EXEC` not safe enough?

**Answer:** `DECRBY A` can succeed while `INCRBY B` fails at runtime, and Redis does not roll back A. Pre-write validation, considering scripts, and idempotency/reconciliation are required.

### Exercise 10 — Pipelining

A client sends `INCR a` and `INCR b` in a pipeline. Is it guaranteed that no commands from other clients interleave between them?

**Answer:** No. Pipelining does not provide isolation like `EXEC`.

### Exercise 11 — Durability

`EXEC` returns success. Can you assert that a newly promoted replica after an immediate failover always contains that transaction?

**Answer:** No. Redis replication is typically asynchronous; outcomes also depend on persistence and failover state.

### Exercise 12 — Choosing a Mechanism

Requirement: "Deduct stock only if available, with 20 workers contending for the same product." Should you use separate `GET` then `DECR`, or `WATCH`/`MULTI`/`EXEC` (or conditional Lua)?

**Answer:** Use a concurrency-protected check-and-write operation such as a WATCH transaction or Lua/Function; separate `GET` then `DECR` can easily oversell. Upon a WATCH conflict, re-read and retry with limits.

## 22. Redis Transaction Design Checklist

- [ ] Clearly stated the business invariants to preserve and the scope of involved keys.
- [ ] Distinguished **a single atomic command** from **multiple commands inside `MULTI`/`EXEC`**.
- [ ] Understood that `MULTI` only queues and `EXEC` executes; `QUEUED` is not a successful update.
- [ ] Handled queue-time `EXECABORT` separately from runtime errors inside the `EXEC` array.
- [ ] Do not expect Redis to roll back succeeded commands when another command errors.
- [ ] Never use `DISCARD` as an undo mechanism after `EXEC`.
- [ ] With `WATCH`, read data before `MULTI` and keep the same connection through `EXEC`.
- [ ] Auto-retry only when certain the transaction wrote nothing, such as a WATCH conflict.
- [ ] With Lua/Functions, validate inputs, types, numeric caps, and conditions before writing.
- [ ] Accounted for unexpected errors after the first write step, since Lua also has no rollback.
- [ ] Distinguished pipelining (network optimization) from transactions (execution isolation).
- [ ] Designed stable request/event IDs and deduplication for non-idempotent operations.
- [ ] Do not treat timeouts as proof an operation never ran, or a success reply as absolute durability.
- [ ] Considered AOF/RDB, replica lag, failover, and post-incident reconciliation needs.
- [ ] For Redis Cluster, verified related keys share a hash slot where required.
- [ ] Tested queue errors, runtime errors, WATCH conflicts, Lua partial writes, timeouts, and concurrency.
- [ ] Monitored latency, retries, contention, and invariant violation counts.
- [ ] For financial data or cross-database transactions, selected an authoritative source of truth and suitable transaction/ledger mechanism.

**Key takeaway:** Redis can execute a group of commands **without other clients interleaving** via `MULTI`/`EXEC`, yet **does not undo succeeded writes when a later command fails at runtime**. `DISCARD`, `EXECABORT`, and WATCH conflicts are cases of **canceling before execution**, not rolling back written data. To uphold business invariants, validate conditions before writing, pick the right atomic command or Lua/WATCH mechanism, inspect every command result, and add idempotency, durability, and reconciliation proportional to the criticality of the data.

## References

- [Redis — Transactions: MULTI, EXEC, pre/post-EXEC errors, WATCH, and rollback limits](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — DISCARD: drop queued commands and clear WATCH](https://redis.io/docs/latest/commands/discard/)
- [Redis — EXECABORT: error occurring while queuing a transaction](https://redis.io/docs/latest/develop/reference/errors/common/execabort/)
- [Redis — Lua scripting: atomic execution and operational limits](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — WATCH: monitor key changes before EXEC](https://redis.io/docs/latest/commands/watch/)
- [Redis — WAIT: asynchronous replication and replica acknowledgment levels](https://redis.io/docs/latest/commands/wait/)
- [Redis — Pipelining: reducing round trips, distinct from transactions](https://redis.io/docs/latest/develop/using-commands/pipelining/)
