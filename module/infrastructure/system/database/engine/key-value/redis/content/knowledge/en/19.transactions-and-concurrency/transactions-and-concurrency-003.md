# Pre-EXEC Errors and Per-Command Execution Errors in Redis

Redis transactions use `MULTI` and `EXEC` to group multiple commands into a sequence executed **consecutively, without commands from other clients interleaving**. However, a dangerous misconception is: "once `MULTI` is called, if one command fails, Redis will automatically roll back the whole transaction like a SQL transaction." **That is false.** Redis distinguishes errors **when queuing commands** from errors **when commands actually run inside `EXEC`**; the consequences of these two error classes are very different.

This topic belongs to the **Transactions and Concurrency** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. In Java systems using Redis as a cache, counter, index, state store, or coordinator alongside a database, misunderstanding transaction errors can cause an application to report failure even though some changes already occurred, creating inconsistent state or retries with duplicate side effects.

This lesson helps you accurately interpret `QUEUED` replies, `EXECABORT`, per-element errors in `EXEC`, and nil replies when `WATCH` detects modifications—and apply that knowledge to Java error checking, retry handling, atomic operation design, and operational diagnostics.

## 1. The MULTI/EXEC Mechanism: Queue First, Run Later

A basic transaction has the structure:

```redis
MULTI
SET lab:tx:intro:name "Redis"
INCR lab:tx:intro:views
GET lab:tx:intro:name
EXEC
```

In an interactive `redis-cli` session:

1. `MULTI` returns `OK` and places the connection into transaction mode.
2. Valid `SET`, `INCR`, and `GET` commands are **enqueued**; Redis replies `QUEUED` instead of the real result.
3. `EXEC` begins executing the queued commands in the **order received**.
4. The `EXEC` result is an **array of replies**, each position corresponding to an executed command in the transaction.

```text
Client                            Redis
  |-- MULTI --------------------->| OK
  |-- SET name "Redis" --------->| QUEUED
  |-- INCR views --------------->| QUEUED
  |-- GET name ----------------->| QUEUED
  |-- EXEC --------------------->| execute SET -> INCR -> GET
  |<-----------------------------| [OK, 1, "Redis"]
```

**`QUEUED` does not mean the command wrote successfully.** It only tells you Redis accepted the command into the pending queue. To know whether the command actually completed and what its result was, you must inspect `EXEC`.

### What Does Atomicity Mean Here?

Redis does not allow commands from other connections to **interleave between** commands of a running `EXEC`. However, this concept **does not include rollback** if a command errors during execution. You can understand Redis as guaranteeing **execution order and non-interleaving**, rather than guaranteeing that every operation in `EXEC` succeeds or that all changes will be undone.

```mermaid
flowchart TD
    A["MULTI: start queuing"] --> B["Receive commands"]
    B --> C{"Any queue-time error?"}
    C -->|"Yes"| D["EXEC: EXECABORT"]
    D --> E["Do not run queued commands"]
    C -->|"No"| F{"Was WATCH modified?"}
    F -->|"Yes"| G["EXEC returns nil: aborted due to conflict"]
    F -->|"No"| H["EXEC runs each command in order"]
    H --> I{"Any command errored at runtime?"}
    I -->|"Yes"| J["Corresponding reply position holds error; other commands still run"]
    I -->|"No"| K["Normal result array"]
```

The diagram shows three distinct outcomes. The following sections reproduce each one with the Redis CLI.

## 2. Classifying Errors by Detection Time

| Scenario | When Does Redis Detect It? | Characteristic Reply | Do Queued Commands Run? |
| --- | --- | --- | --- |
| Calling a non-existent command in `MULTI` | At queue time | Immediate error; `EXEC` reports `EXECABORT` | **None** of the transaction's commands run |
| Wrong argument count such as `SET key` | At queue time | Immediate syntax/arity error; `EXECABORT` | **No** |
| A queued command uses a wrong-type key, e.g., `LPUSH` on a String | When `EXEC` reaches that command | One element in the `EXEC` reply is `WRONGTYPE` | Other commands **can still run** |
| `INCR` on a non-numeric String | When `EXEC` runs `INCR` | Integer conversion error at that command's index | Other commands **can still run** |
| A `WATCH`ed key is modified by another client before `EXEC` | When checking the `WATCH` condition | `EXEC` returns **nil/null**, not `EXECABORT` | Do not run |
| Client disconnects before or while receiving `EXEC` | Network/client | Timeout or disconnect | **Cannot conclude** from client error alone whether transaction ran |

**The boundary is not just "syntax vs. business logic."** Redis can detect unknown command names or wrong argument counts at queue time, yet cannot know whether an `LPUSH` will fail with `WRONGTYPE` until the command runs against the key's actual state. Some other server errors (such as memory limits or conditional checks) behave differently depending on detection point and Redis version: do not assume all errors belong to one bucket purely from wording.

In modern Redis, queue-time errors cause `EXEC` to reject the entire transaction with `EXECABORT`. Runtime errors **do not automatically stop subsequent commands** and **do not roll back prior commands**.

## 3. Lab Environment Setup and Output Conventions

All test keys use the prefix `lab:tx:`. **Run only on a dedicated practice Redis instance**, never on a Redis instance holding customer data. You can run Redis 7.4 in Docker without exposing a port on the host:

```bash
docker pull redis:7.4
docker run --name redis-tx-errors-lab --rm -d redis:7.4
docker exec redis-tx-errors-lab redis-cli PING
docker exec -it redis-tx-errors-lab redis-cli
```

After the last command, enter the `redis` blocks within **the same `redis-cli` session**. This is important because `MULTI`, the queue, and `WATCH` are bound to the **connection**; you cannot run each line in a new `redis-cli` process and expect the transaction to persist.

Before practicing:

```redis
PING
INFO server
DEL lab:tx:intro:name lab:tx:intro:views lab:tx:queue:before lab:tx:queue:after lab:tx:exec:type lab:tx:exec:marker lab:tx:exec:counter lab:tx:exec:state lab:tx:exec:finished lab:tx:watch:counter lab:tx:watch:flag lab:tx:discard:key
```

`DEL` only removes the listed lab keys. The count of actually deleted keys may be smaller than the number of names; never use `FLUSHDB`/`FLUSHALL` on a shared Redis instance. The examples below assume the initial state after clearing these keys.

Some display conventions:

- `(integer) 1` is how `redis-cli` displays integers; the raw RESP wire content does not literally contain the word "integer."
- `(nil)` indicates a null/nil reply (may display differently with RESP3 enabled or other SDKs).
- In a protocol-successful `EXEC`, one **element** may be an error; the overall reply can be an array containing both successes and failures.
- An `EXECABORT` error is not the same as an array containing per-command errors.

## 4. Pre-EXEC Errors: A Command Fails to Queue Properly

### 4.1. Demonstrating Wrong Argument Count

Execute **as a single block in one CLI session**:

```redis
MULTI
SET lab:tx:queue:before value
SET lab:tx:queue:broken
SET lab:tx:queue:after value
EXEC
GET lab:tx:queue:before
GET lab:tx:queue:after
```

Expected sequence of replies:

```text
MULTI                           -> OK
SET lab:tx:queue:before value   -> QUEUED
SET lab:tx:queue:broken         -> ERR wrong number of arguments ...
SET lab:tx:queue:after value    -> QUEUED
EXEC                            -> EXECABORT Transaction discarded because of previous errors.
GET lab:tx:queue:before         -> (nil)
GET lab:tx:queue:after          -> (nil)
```

Because `SET lab:tx:queue:broken` is missing its value argument, Redis detects the error **before EXEC**. Valid `SET` commands before and after still show `QUEUED`, but the transaction is **marked with a queue error**. At `EXEC`, **none of the transaction's commands are executed**.

**Key point:** `QUEUED` on `SET ... before` **does not save** it from `EXECABORT`. A transaction with a queue-time error does not run its remaining valid portion.

### 4.2. Unknown Commands Are Also Queue-Time Errors

```redis
MULTI
SET lab:tx:queue:before ok
NOT_A_REDIS_COMMAND lab:tx:queue:after
EXEC
GET lab:tx:queue:before
```

An unrecognized command errors immediately during the queue phase; `EXEC` returns `EXECABORT`, and key `before` still does not exist.

The non-existent command is an **intentionally invalid** practice example; do not copy it into a production script. Depending on the server version, exact error wording may differ. What to verify is **no changes were made by the transaction**.

### 4.3. What to Do When a Queue-Time Error Occurs?

In a Java client, if building a transaction hits a queue-time error:

1. **Do not treat `QUEUED` replies as commits.**
2. If still in transaction state, **cancel with `DISCARD`**, or let `EXEC` report `EXECABORT` and handle the failure (do not proceed blindly).
3. Log the error code, safe command name, key namespace, and request correlation ID; avoid logging tokens, secrets, or sensitive payloads.
4. Fix the command, argument count, or error condition, and **retry the entire operation in a new transaction** if retrying is safe.

After `EXECABORT`, the old transaction ends. There is no concept of "resending only the broken command and running the old queue" as if the queue still existed.

## 5. Errors During EXEC Execution: WRONGTYPE Does Not Roll Back Other Commands

A syntactically valid command can be queued yet fail **when running against the key's current state**.

### 5.1. Example: SET Before, Wrong-Type LPUSH, SET After

```redis
DEL lab:tx:exec:type lab:tx:exec:marker
MULTI
SET lab:tx:exec:type "hello"
LPUSH lab:tx:exec:type item-1
SET lab:tx:exec:marker "finished"
EXEC
TYPE lab:tx:exec:type
GET lab:tx:exec:type
GET lab:tx:exec:marker
```

During queuing, all three commands are valid and return `QUEUED`. Upon `EXEC`:

| Reply Index | Command | Execution Result |
| ---: | --- | --- |
| 1 | `SET ... type "hello"` | `OK` — creates a **String** |
| 2 | `LPUSH ... type item-1` | **`WRONGTYPE`** — cannot LPUSH onto a String |
| 3 | `SET ... marker "finished"` | `OK` — **still executed** |

After `EXEC`, `TYPE ... type` is `string`, `GET ... type` returns `hello`, and `GET ... marker` returns `finished`.

```text
EXEC -> [
  OK,
  WRONGTYPE Operation against a key holding the wrong kind of value,
  OK
]
```

This is proof of the difference: **an error element in the `EXEC` array does not make Redis undo changes that already succeeded**. The wrong-type command has no effect, while valid commands before and after it still take effect.

### 5.2. Why Doesn't Redis "Know WRONGTYPE in Advance"?

Before `EXEC`, Redis only queues a syntactically valid `LPUSH key member` command. At execution time, an earlier command may just have created or changed the key's type. Thus, the value and type **at runtime** determine whether the command can complete.

Within the same transaction, a command **can see changes made by earlier commands**:

```redis
MULTI
SET lab:tx:exec:type "temporary"
DEL lab:tx:exec:type
LPUSH lab:tx:exec:type item-1
LRANGE lab:tx:exec:type 0 -1
EXEC
```

In this example, `DEL` removes the String just created, and then `LPUSH` recreates the key as a List, so the commands can succeed. The outcome depends on **command order inside the transaction**, not on the key's type right before `MULTI`.

## 6. Runtime Data Errors: INCR on a Non-Numeric Value

A syntactically valid command with unsuitable data can also fail at runtime.

```redis
DEL lab:tx:exec:counter lab:tx:exec:state
SET lab:tx:exec:counter abc
MULTI
INCR lab:tx:exec:counter
SET lab:tx:exec:state "saved"
GET lab:tx:exec:counter
EXEC
GET lab:tx:exec:counter
GET lab:tx:exec:state
```

Expected behavior:

1. `INCR` queues validly, but inside `EXEC` returns an error because `abc` **is not an integer accepted by Redis**.
2. `SET ... state` still returns `OK` and writes `saved`.
3. `GET ... counter` inside `EXEC` still reads `"abc"` (unchanged by the failed `INCR`).
4. The two `GET` commands after the transaction confirm `counter = abc` and `state = saved`.

A similar case is a number outside `INCR`'s allowed range; the syntax is not necessarily wrong, but the arithmetic result is invalid at runtime.

**Do not infer "EXEC didn't throw a top-level error so all commands succeeded."** A client may receive an array containing an error element without throwing at `exec()`, or an SDK may convert some errors into exceptions. Check the API contract of the client in use.

## 7. Matrix for Identifying the Three Common EXEC Outcomes

| Observed Symptom | Classification | Were Changes Applied? | How to Handle |
| --- | --- | --- | --- |
| `EXECABORT Transaction discarded...` | Error during queue phase | **None** of the transaction's queued commands ran | Report error and fix command/queue conditions |
| `EXEC` returns **nil/null** with `WATCH` | Watched key changed, transaction aborted | **None** of the queued commands ran | Concurrency conflict; re-read state and perform bounded retry |
| `EXEC` returns array `[OK, WRONGTYPE, OK]` | Error when executing the second command | Commands 1 and 3 **ran** | Inspect each result; do not assume rollback |
| `EXEC` returns array with no errors | All commands ran and returned normal replies | Changes were applied by Redis | Address durability, replication, and business checks next |
| Timeout/disconnect while waiting for `EXEC` | Uncertain whether server received and ran `EXEC` | **Indeterminate from network error** | Verify state using business ID and retry only if idempotent |

The crux is the **level of the reply**. `EXECABORT` is a whole-transaction error due to invalid queuing; `WRONGTYPE` in **one reply element** is a per-command runtime error; and `nil` under `WATCH` is an **intentional abort due to contention**, not a command bug.

## 8. DISCARD: Canceling a Transaction Before EXEC

`DISCARD` clears the transaction queue and exits `MULTI` mode. It is the proactive way to abandon an **unexecuted** transaction.

```redis
DEL lab:tx:discard:key
MULTI
SET lab:tx:discard:key "not-committed"
DISCARD
GET lab:tx:discard:key
```

`SET` returns `QUEUED`; `DISCARD` returns `OK`; the subsequent `GET` returns nil because the queued `SET` **never ran**.

### DISCARD Is Not Rollback After EXEC

Once `EXEC` has finished executing, calling `DISCARD` cannot undo prior changes. `DISCARD` means **drop an unexecuted queue**, with no "undo" capability on already modified data.

`DISCARD` also ends `WATCH` tracking on that connection. When a client decides not to proceed with a transaction, properly canceling/clearing transaction state is critical so the connection is not reused in an unclear state.

## 9. WATCH: Concurrency Conflicts Are Neither Queue Nor Runtime Errors

`WATCH` is **optimistic locking**. The client watches one or more keys before `MULTI`, reads existing state, prepares update commands, and then `EXEC` runs only if the watched keys **were not modified** since being watched.

```text
WATCH key
GET key
MULTI
SET key newValue
EXEC
```

`WATCH` must be called **before `MULTI`**. Calling `WATCH` inside a queuing transaction is not a valid way to begin watching. `WATCH`, `MULTI`, and `EXEC` must use **the same Redis connection**.

### 9.1. Two-Connection Lab: Seeing EXEC Return nil

To simulate conflict, you need **two separate `redis-cli` sessions**, such as two terminals pointing to the lab container:

```bash
docker exec -it redis-tx-errors-lab redis-cli
```

**In Terminal A**, prepare:

```redis
DEL lab:tx:watch:counter lab:tx:watch:flag
SET lab:tx:watch:counter 0
WATCH lab:tx:watch:counter
GET lab:tx:watch:counter
MULTI
SET lab:tx:watch:counter 100
SET lab:tx:watch:flag "transaction-committed"
```

The last two `SET` commands return `QUEUED`. **Do not type `EXEC` in A yet.**

**In Terminal B**, run:

```redis
INCR lab:tx:watch:counter
```

B returns **1**, modifying the key Terminal A is watching.

Return to **Terminal A**:

```redis
EXEC
GET lab:tx:watch:counter
GET lab:tx:watch:flag
```

`EXEC` returns **nil/null** because the `WATCH`ed key changed. None of the `SET` commands in A's transaction executed; `counter` remains **1** (written by B) and `flag` does not exist.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: WATCH counter
    A->>R: GET counter
    R-->>A: 0
    A->>R: MULTI
    A->>R: SET counter 100
    R-->>A: QUEUED
    B->>R: INCR counter
    R-->>B: 1
    A->>R: EXEC
    R-->>A: nil (WATCH conflict)
```

### 9.2. WATCH Tracks Key Modification, Not "Final Value Equality"

If Client B changes a key from 0 to 1 and back to 0 before A calls `EXEC`, `WATCH` still detects that **a modification occurred**. Thus, it is not a simple comparison between the current value and the value A read.

Key deletion (`DEL`), expiration (`EXPIRE`), or eviction can also affect `WATCH` depending on Redis version behavior. Starting with Redis 6.0.9, automatic key expiration during the watch window counts as a modification that aborts the transaction. Test on your actual server version when deploying.

### 9.3. UNWATCH and Its Limits

`UNWATCH` stops watching keys on the connection when optimistic locking is no longer needed; `EXEC` or `DISCARD` also ends the transaction's watch state.

`WATCH` only prevents the transaction when a change is detected before `EXEC`; it **does not lock keys**, does not block other clients, does not compute business conditions itself, and **does not roll back runtime errors** inside an `EXEC` that has already started.

## 10. Programming with WATCH: Bounded Retry Loops

A common problem is "update only if remaining seats > 0." If you only do:

```text
GET available_seats -> 1
DECR available_seats
```

two concurrent Java requests can both read 1 and both `DECR`, creating a negative value. `MULTI` alone does not fix this because the check occurred **outside** the queued commands. You can use `WATCH`:

```text
1. WATCH seats_key
2. GET seats_key
3. If seats <= 0: UNWATCH, return sold out
4. MULTI
5. DECR seats_key
6. SET enrollment_marker_key ...
7. EXEC
8. If EXEC returns nil: conflict occurred, backoff and return to step 1
9. If EXEC returns array: inspect EVERY reply, do not ignore runtime errors
```

Single-connection command example with no contention:

```redis
SET lab:tx:watch:counter 2
WATCH lab:tx:watch:counter
GET lab:tx:watch:counter
MULTI
DECR lab:tx:watch:counter
SET lab:tx:watch:flag "reserved"
EXEC
```

On a dedicated Redis instance with no other client modifying `counter`, `EXEC` returns an array containing the `DECR` result (1) and `SET` (`OK`). In a real application, the marker must be a specific reservation/learner identifier, and the seat condition must be governed alongside the authoritative data source.

**Retry loops must bound attempts and total duration.** Under high contention, immediate infinite retries can overload Redis; apply jittered backoff, timeouts, and appropriate error reporting. When `EXEC` returns **an array containing a runtime error**, do **not** automatically treat it as "WATCH conflict, retry the whole transaction," because partial changes may already have been applied.

## 11. What Is Guaranteed, and What Is Not?

| Property | Provided by MULTI/EXEC? | Details |
| --- | --- | --- |
| Sequential execution of queued commands | **Yes** | In transaction order |
| No interleaving by other clients during EXEC | **Yes** | Execution schedule isolation in Redis |
| Intermediate results of queued commands available before EXEC | **No** | Only `QUEUED` is returned during queuing |
| Abort entire transaction on queue-time error | **Yes** in modern Redis | `EXECABORT` |
| Rollback if the Nth command errors at runtime | **No** | Earlier/later commands may still succeed |
| Branching on read values inside the same queue | **No** automatically | Use `WATCH` + retry or appropriate server-side logic |
| Atomic transaction with PostgreSQL/MySQL | **No** | Two systems have independent commit lifecycles |
| Exactly-once across HTTP retries / network failure | **No** | Requires idempotency and business state |
| Data persisted on disk as soon as EXEC returns | **Not by default** | Depends on RDB/AOF, fsync, and replication config |

### A Misleading Statement

"`MULTI/EXEC` is atomic" is true in the sense that **commands run consecutively without interleaving**, but it must not be interpreted as "if the second command fails, Redis reverses the first command." For an application, asking "did the transaction error?" is not enough; you must ask **at which phase the error occurred and which changes were already applied**.

## 12. Designing to Avoid Half-Succeeded Business States

Suppose there are two keys:

```text
course:42:seats-available -> remaining seats
course:42:enrolled        -> Set of student IDs
```

The application wants to decrement seats and add a student, and writes:

```redis
MULTI
DECR course:42:seats-available
SADD course:42:enrolled student:7
EXEC
```

If `enrolled` happens to be a String due to a configuration bug, `SADD` will report **WRONGTYPE at EXEC**, while the earlier `DECR` **already reduced the seat count**. This creates inconsistent state in Redis, even though both commands were in the same transaction.

### How to Reduce Risk

1. **Design stable namespaces and data types.** A key must serve one intended data type; never reuse key names across String/Set haphazardly.
2. **Validate inputs and preconditions before side effects.** Check types, integers, seat limits, and student IDs. Remember that separate checks before a transaction still have race conditions if keys are modified by other clients.
3. **Combine WATCH or server-side logic.** If conditions depend on mutable Redis state, use optimistic locking or a Lua/Redis Function to read–check–write in a single execution turn.
4. **Do not expect Redis to automatically roll back a script.** A Lua script can also raise a runtime error **after making writes**, so place type/input checks **before** write commands.
5. **Protect external side effects.** When involving databases, emails, or payments, use outbox/event-driven workflows and proper idempotency; `EXEC` does not create a distributed transaction.
6. **Observe and reconcile.** If an `EXEC` reply contains partial errors, log and surface it for reconciliation rather than silently returning success.

### Conceptual Lua Example: Check First, Write After

A script illustrating seat handling **within Redis only**. It still requires proper permissions and hash-slot placement if running on Redis Cluster:

```lua
-- KEYS[1]: remaining seats (integer String)
-- KEYS[2]: Set of enrolled students
-- ARGV[1]: student ID member
-- Place checks before writes to avoid common data-type errors.

local seatType = redis.call('TYPE', KEYS[1]).ok
local setType  = redis.call('TYPE', KEYS[2]).ok
if seatType ~= 'string' or (setType ~= 'set' and setType ~= 'none') then
    return redis.error_reply('invalid key type')
end

local seats = tonumber(redis.call('GET', KEYS[1]))
if not seats or seats < 0 or seats ~= math.floor(seats) then
    return redis.error_reply('invalid seat count')
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return 0 -- already enrolled: do not decrement seats
end
if seats == 0 then
    return -1 -- sold out
end

redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1 -- newly enrolled
```

With properly typed data and no resource errors, the script evaluates conditions and writes without other commands interleaving. **Do not treat a script as an automatic-rollback transaction**: if an error occurs after a write command, Redis does not undo changes already performed. This script is an educational example only; it does not handle all resource errors, integer bounds, ACL limits, security, or schema compatibility, and must not be deployed verbatim for payment workflows.

## 13. Redis Cluster and Commands in Transactions

In Redis Cluster, every key belongs to a hash slot. Multiple commands in a transaction must be routed properly by the client and satisfy the cluster environment's slot constraints; multi-key transactions spanning different slots can be rejected or fail to execute as expected.

Example of keys sharing a hash tag:

```text
edu:v1:course:{42}:seats
edu:v1:course:{42}:students
edu:v1:course:{42}:marker:student7
```

Keys sharing `{42}` hash to the same slot, which works when transactions must touch them together. However, **do not put every course of every tenant under one tag**, as that can create a hotspot on a single shard.

In particular, if a transaction fails before running due to wrong slot, routing, or ACL permissions, classify errors **on the path to the cluster** separately from data errors during command execution. Clients can handle redirects/retries per library behavior, but must not assume every network error is simply `EXECABORT`.

`WATCH`, `MULTI`, and `EXEC` must still stay on the **same connection** during a transaction; Java pools must not inadvertently send commands across different connections.

## 14. Handling EXEC Results in Java

SDKs represent results differently:

- Jedis has transaction/response classes; some versions surface errors via exceptions when fetching individual results, while others expose errors in the `EXEC` list.
- Lettuce has sync/async/reactive APIs; queue state and returned results must be awaited according to its contract.
- Spring Data Redis may return a list from `exec()`, apply configured serializers, and wrap exceptions.

Because signatures vary across versions, the snippet below is **pseudocode**, not verbatim compilable Java:

```java
// Use ONE Redis connection across MULTI -> EXEC.
RedisConnection connection = pool.borrowDedicatedConnection();
try {
    connection.multi();
    connection.queueSet("lab:tx:java:state", "started");
    connection.queueListPush("lab:tx:java:state", "item"); // WRONGTYPE at runtime
    connection.queueSet("lab:tx:java:flag", "done");

    ExecResult result = connection.exec();

    if (result.isAbortedBeforeExecution()) {
        // Error before EXEC: no commands in the transaction ran.
        throw new QueuePhaseFailure(result.error());
    }
    if (result.isWatchConflict()) {
        // Nil: re-read data and perform bounded retry if safe.
        throw new OptimisticConflict();
    }

    // EXEC may return an array mixing successes + errors.
    for (int i = 0; i < result.size(); i++) {
        if (result.item(i).isError()) {
            metrics.recordPartialTransactionFailure(i, result.item(i).error());
            // DO NOT assume rollback; DO NOT blindly retry.
        }
    }
} finally {
    // If EXEC has not run, cancel queue/unwatch before returning connection to pool.
    pool.releaseSafely(connection);
}
```

**Classes `ExecResult`, `QueuePhaseFailure`, `OptimisticConflict`, and `RedisConnection` in the example are illustrative types**, not built-in Jedis/Lettuce APIs. In real code, inspect the exact methods and behaviors of your library, especially when Redis returns nil, `EXECABORT`, or a per-item error.

### Why Not Just Catch One Outer Exception?

Suppose `EXEC` runs `SET key1` (succeeds), `LPUSH key2` (errors), and `SET key3` (succeeds). If Java throws an exception as soon as it reads the second command's error and discards the rest, the software may **report "transaction failed, nothing written"** when `key1` and `key3` already changed.

A safe transaction handler should:

1. Distinguish **queue-time failure**, **WATCH conflict**, **execution-time item error**, and **network uncertainty**.
2. Know the command name and business meaning corresponding to each index in the result array.
3. Never reuse a connection with an unfinished transaction without safe cleanup.
4. Use a business-level idempotency token / transaction ID when retries are allowed.
5. Record metrics and alerts for transactions with **partial succeeded changes**.

### Note on Pipelining

Pipelining reduces round trips by sending multiple commands without waiting for each reply; it **does not automatically create a transaction**. A pipeline containing `MULTI`/`EXEC` must preserve order, connection affinity, and reply matching per the client contract. Do not equate "using a pipeline" with "having rollback" or "having contention locking."

## 15. Retries, Timeouts, and Uncertain Outcomes

Network failures can happen at multiple points:

```text
Client                Redis
  MULTI --------------> OK
  SET ... ------------> QUEUED
  SET ... ------------> QUEUED
  EXEC --------------->
     [Network drops while awaiting reply]
  ???                 Redis may have executed EXEC
```

If Java only sees a timeout, **it cannot conclude** "`EXEC` definitely did not run." Retrying the entire transaction can cause duplicate side effects such as `INCR` incrementing twice, `LPUSH` adding two items, or invalid state transitions.

| Operation Type | What Could Blind Retries Cause? | Handling Direction |
| --- | --- | --- |
| `SET key value` same value | Usually overwrites with same value | Still consider TTL, version, and write timing |
| `INCR key` | Increments again | Use idempotency token or check source state |
| `LPUSH key item` | May add duplicate element | Dedup mechanism by ID |
| `SADD set member` | Members are unique; Set-level repeat is often safe | Still assess other side effects in the transaction |
| `XADD stream * ...` | Generates new ID and adds duplicate event | Needs event ID / dedup logic |
| Write Redis then update database | Two systems can diverge | Outbox, durable retry, reconciliation |

**Distinction:** `WATCH` returning nil is a canceled transaction state that can be handled by re-reading and retrying; timing out while awaiting `EXEC` is a situation where **it is uncertain whether the transaction ran**. The retry procedures for the two cases are not the same.

## 16. Operational Observability and Error-Handling Checklist

When investigating a failed transaction, check both key states and related components:

```redis
TYPE lab:tx:exec:type
GET lab:tx:exec:marker
GET lab:tx:exec:state
EXISTS lab:tx:queue:before
EXISTS lab:tx:queue:after
INFO stats
INFO memory
```

`GET`/`TYPE`/`EXISTS` verify **current state**; they are not a complete log of previously executed transactions. If other clients write concurrently, post-`EXEC` reads may reflect newer modifications. Redis `MONITOR` can assist investigations in isolated environments, but carries high overhead and risks exposing sensitive data; do not enable it casually in production.

| Symptom | What to Check | Conclusion Not to Jump To |
| --- | --- | --- |
| `QUEUED` then `EXECABORT` | Queue-time error in the transaction | "QUEUED commands already succeeded" |
| `EXEC` has a `WRONGTYPE` element | Key type at execution time; remaining items | "Redis rolled everything back" |
| `EXEC` has an `INCR` arithmetic error | String value at runtime | "Only syntax errors occur during queuing" |
| `EXEC` returns nil | Was `WATCH` used and the key modified? | "Redis server crashed/errored" |
| `XACK`/`SET` outside Redis tx completed, DB failed | System boundaries and commit order | "MULTI rolled back PostgreSQL" |
| Timeout awaiting `EXEC` | Connection, request ID, and data state | "Definitely didn't commit so retry now" |
| `CROSSSLOT` in Cluster | Hash slot, routing, key naming | "Single-command runtime data error" |
| Slow transactions, rising p99 | Command count, payloads, hot keys, key contention | "MULTI automatically boosts throughput" |

**Useful metrics:** count of `EXECABORT` transactions, `WATCH` conflicts, `EXEC` replies with item errors, retries, uncertain-outcome timeouts, transaction length, and Java-side p95/p99 latency. Tag transactions with an application correlation ID to compare before/after state without logging sensitive information.

### Checklist Before Using MULTI/EXEC in Business Logic

- Know exactly **which cases can fail at queue time** and **which can fail at runtime**.
- Standardize the type and lifecycle of each Redis key.
- If conditions depend on current values, use `WATCH` or an appropriate server-side approach.
- Inspect every element of `EXEC`, not just the top-level reply.
- Maintain separate retry strategies for `EXECABORT`, `WATCH` nil, and ambiguous network errors.
- Determine whether transaction side effects are idempotent.
- Do not rely on Redis rollback for runtime errors; implement compensation/reconciliation where partial success is possible.
- Test against the exact Redis Cluster, persistence, and Java client versions used in deployment.

## 17. Comprehensive Lab: Predict Then Verify

Predict the replies first, then run them in the lab Redis environment from Section 3. Each block with `MULTI` must run on **the same connection**.

### Exercise A — Queue-Time Error

```redis
DEL lab:tx:lab:a lab:tx:lab:b
MULTI
SET lab:tx:lab:a 1
SET lab:tx:lab:broken
SET lab:tx:lab:b 2
EXEC
EXISTS lab:tx:lab:a
EXISTS lab:tx:lab:b
```

**Answer:** `SET ... broken` fails with wrong argument count **before `EXEC`**; `EXECABORT`; both `EXISTS` return **0**. Neither `SET` in the transaction executed.

### Exercise B — Runtime Error Between Two Succeeded Commands

```redis
DEL lab:tx:lab:state lab:tx:lab:done
MULTI
SET lab:tx:lab:state text
LPUSH lab:tx:lab:state item
SET lab:tx:lab:done yes
EXEC
GET lab:tx:lab:state
GET lab:tx:lab:done
```

**Answer:** `EXEC` returns **[OK, WRONGTYPE, OK]**. The two subsequent `GET`s return **text** and **yes**. This is a transaction with **partial failure**, with no rollback.

### Exercise C — DISCARD Drops the Queue

```redis
DEL lab:tx:lab:discarded
MULTI
SET lab:tx:lab:discarded 100
DISCARD
EXISTS lab:tx:lab:discarded
```

**Answer:** `EXISTS` returns **0**, because `SET` was only queued and never executed.

### Exercise D — EXEC Reply with Multiple Data Types

```redis
DEL lab:tx:lab:counter lab:tx:lab:value
MULTI
SET lab:tx:lab:counter 0
INCR lab:tx:lab:counter
GET lab:tx:lab:counter
SET lab:tx:lab:value abc
INCR lab:tx:lab:value
GET lab:tx:lab:value
EXEC
```

**Answer:** reply array in order **[OK, 1, "1", OK, non-integer value error, "abc"]**. The error on `INCR ... value` does not discard the results of the other commands.

### Exercise E — WATCH Detecting Conflict

Open **two connections** per Section 9. On A:

```redis
DEL lab:tx:lab:watched lab:tx:lab:watch-result
SET lab:tx:lab:watched 0
WATCH lab:tx:lab:watched
MULTI
SET lab:tx:lab:watched 100
SET lab:tx:lab:watch-result 1
```

Do not call `EXEC` yet. On B:

```redis
INCR lab:tx:lab:watched
```

Return to A:

```redis
EXEC
GET lab:tx:lab:watched
EXISTS lab:tx:lab:watch-result
```

**Answer:** `EXEC` returns **nil**, `GET watched` returns **1** (incremented by B), and `EXISTS watch-result` returns **0**. No queued commands in A's transaction ran.

### Cleaning Up Only the Keys Used

After transaction sessions have ended (no longer in `MULTI`), run in the lab Redis CLI:

```redis
UNLINK lab:tx:intro:name lab:tx:intro:views lab:tx:queue:before lab:tx:queue:after lab:tx:exec:type lab:tx:exec:marker lab:tx:exec:counter lab:tx:exec:state lab:tx:exec:finished lab:tx:watch:counter lab:tx:watch:flag lab:tx:discard:key lab:tx:lab:a lab:tx:lab:b lab:tx:lab:state lab:tx:lab:done lab:tx:lab:discarded lab:tx:lab:counter lab:tx:lab:value lab:tx:lab:watched lab:tx:lab:watch-result
```

`UNLINK` removes the specified keys. The returned count may be less than the number of names because some keys were not created. Do not use `FLUSHDB`/`FLUSHALL` on a shared Redis instance. Exit the CLI with `exit` and from the host terminal run `docker stop redis-tx-errors-lab` **only if you created that lab container**.

## 18. Self-Check Questions

1. In Redis `MULTI`, does a `QUEUED` reply prove a `SET` command modified the key? Why or why not?
2. A transaction has three commands: `SET a 1`, `SET b` (missing argument), `SET c 3`. How does `EXEC` handle the whole transaction?
3. Why can `LPUSH key item` queue successfully and only report `WRONGTYPE` inside `EXEC`?
4. `EXEC` returns the array `[OK, WRONGTYPE, OK]`. Are the two successful commands rolled back? How should Java record the outcome?
5. Does `INCR` on a key holding `abc` fail at queue time or at execution time? What can a subsequent `GET` inside the same transaction return?
6. Can `DISCARD` undo a transaction whose `EXEC` already ran successfully?
7. When `WATCH` detects a key modified by another connection, what does `EXEC` return? Is it the same as `EXECABORT`?
8. Does `WATCH` lock a key so Client B is blocked? If B modifies the key and then restores its old value, is A's transaction still canceled?
9. When a client times out waiting for an `EXEC` reply, why is blindly retrying all `INCR` commands unsafe?
10. With an operation `DECR seats` followed by `SADD student`, why can a `WRONGTYPE` error on `SADD` leave the seat count reduced without the student being added?
11. Does a Lua script guarantee rollback when a write command partway through the script fails? Why should checks run before write commands?
12. In Redis Cluster, what must a multi-key transaction pay attention to regarding hash slots and connections?
13. Does a Redis transaction replace a SQL transaction across Redis and PostgreSQL? If not, what mechanisms does the application need?
14. Distinguish **queue-time error**, **runtime error inside the EXEC array**, **WATCH conflict**, and **uncertain timeout** with one example each.

**Key takeaway:** Errors **before `EXEC`** during queuing (wrong argument count, unknown command, etc.) cause Redis to return **`EXECABORT`** and run none of the queued commands. **Per-command execution errors** (such as `WRONGTYPE` or `INCR` on a non-numeric string) appear in the **corresponding element of the `EXEC` reply**; other commands can still succeed and Redis **does not automatically roll back**. When `WATCH` detects contention before commit, `EXEC` returns **nil** and does not run the transaction. When integrating with Java, classify errors properly, inspect **every result**, avoid blind retries, and design idempotency/reconciliation for business mutations.

### Official References

- [Redis transactions — MULTI, EXEC, DISCARD, WATCH, and errors](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [MULTI — start a transaction](https://redis.io/docs/latest/commands/multi/).
- [EXEC — execute queued commands](https://redis.io/docs/latest/commands/exec/).
- [WATCH — optimistic locking](https://redis.io/docs/latest/commands/watch/).
- [DISCARD — discard an unexecuted transaction](https://redis.io/docs/latest/commands/discard/).
