# MULTI, EXEC, and the Transaction Command Queue in Redis

Redis processes many data operations very quickly, but applications often need to perform **a group of business-related commands**: incrementing a counter and then writing history, adding a new event and then trimming a List to a fixed length, or updating multiple fields and publishing a consistent state. If commands are sent independently, another client may observe an **intermediate state**, or the second command might not be sent if the client fails.

Redis provides the **`MULTI`** and **`EXEC`** command pair to group a sequence of commands into a **Redis transaction**:

- `MULTI` starts transaction mode on the **current connection**.
- Subsequent commands sent are placed into the **transaction queue**, typically receiving a `QUEUED` reply instead of an execution result.
- `EXEC` instructs Redis to **execute the queued commands sequentially**, without allowing commands from other clients to interleave during that execution phase.
- `DISCARD` clears the queue and exits transaction mode without running the pending commands.

The most important point: **a Redis transaction provides atomicity with respect to the execution schedule of the command group, but it has no SQL-style rollback when a command raises an error at runtime**. Misunderstanding this easily leads to lost updates, half-written business data, or unsafe retry handling.

This lesson belongs to the **Transactions and Concurrency** chapter of the Redis module, connecting directly to String, Hash, Set, Sorted Set, Streams, TTL, caching, key design, replication, clustering, Java clients, and performance diagnostics. The content focuses on **MULTI, EXEC, and the transaction command queue**; `WATCH`, pipelining, and Lua are introduced to clarify their limits and how to apply them safely.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the lifecycle of a Redis transaction from `MULTI`, receiving `QUEUED`, to `EXEC` or `DISCARD`.
2. Explain the difference between **queuing commands**, **executing commands**, and **observing results**.
3. Correctly read the result structure of `EXEC` and map each reply element to each queued command.
4. Distinguish **errors when queuing a command** from **errors during EXEC**, and the consequences of each.
5. State the exact guarantee: commands run sequentially without commands from other clients interleaving, but **it does not automatically undo all changes already executed**.
6. Use `DISCARD` to cancel an unexecuted transaction and understand that the state is tied to **a single client connection**.
7. Recognize when `WATCH` is needed to perform optimistic-locking check-and-update instead of using `MULTI/EXEC` alone.
8. Distinguish transactions, pipelining, and Lua; choose the appropriate solution for data updates in a Java application.
9. Identify constraints related to Redis Cluster, TTL, persistence, replication, timeouts, and idempotency.
10. Perform hands-on labs on the Redis CLI and interpret concurrent multi-client write scenarios.

## 2. Why Group Commands into a Transaction?

Consider a List storing the three most recent activities, with new elements added on the left:

```text
LPUSH recent:activities:user:42 new-event
LTRIM recent:activities:user:42 0 2
```

If the two commands are sent independently:

1. `LPUSH` adds one element.
2. Another client might run `LRANGE` **right after LPUSH but before LTRIM** and see four elements.
3. If the writer loses its connection or the application crashes before `LTRIM`, the list may remain longer than the limit.

If placed inside a transaction:

```text
MULTI
LPUSH recent:activities:user:42 new-event
LTRIM recent:activities:user:42 0 2
EXEC
```

Redis executes the two update operations **consecutively** upon receiving `EXEC`; another client cannot read in between `LPUSH` and `LTRIM` within the same transaction execution.

This is the main value of a transaction: **grouping commands into an execution boundary with isolation**.

### 2.1. What a Transaction Does Not Do Automatically

- It does not execute commands immediately upon receiving `QUEUED`.
- It does not provide the ability to use the result of a pending command to decide the next command **within the same transaction** on the client side.
- It does not automatically roll back all previously succeeded commands if a later command fails at runtime.
- It does not prevent other clients from modifying data in the interval **after `MULTI` but before `EXEC`**, because the transaction's commands have not run yet.
- It does not automatically turn multiple steps across Redis and an external database into a distributed transaction.
- It does not guarantee that retrying after a lost response is safe for non-idempotent commands.

Therefore, transactions do not replace business-logic design, concurrency control, and error observation.

## 3. Syntax of `MULTI`, `EXEC`, `DISCARD`

| Command | Syntax | Role | Typical Reply |
| --- | --- | --- | --- |
| `MULTI` | `MULTI` | Starts a transaction on the connection | `OK` |
| A valid command in a transaction | e.g., `INCR key` | Enqueues the command without running it yet | `QUEUED` |
| `EXEC` | `EXEC` | Executes the queued commands | Array of results in command order |
| `DISCARD` | `DISCARD` | Cancels an unexecuted transaction | `OK` |
| `WATCH` | `WATCH key [key ...]` | Watches keys for optimistic locking, **called before MULTI** | `OK` |
| `UNWATCH` | `UNWATCH` | Clears key watching | `OK` |

How to send commands in an interactive `redis-cli` session:

```redis
MULTI
INCR demo:tx:counter
GET demo:tx:counter
EXEC
```

**All of the above commands must belong to the same connection.** Running `redis-cli MULTI` in a first CLI process and then `redis-cli INCR ...` in a second CLI process does **not** put the second command into the first transaction.

### 3.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> Normal: Connection ready
    Normal --> InMulti: MULTI -> OK
    InMulti --> InMulti: Valid command -> QUEUED
    InMulti --> AbortedQueue: Queue-time error
    InMulti --> Normal: DISCARD -> OK
    InMulti --> Executing: EXEC
    AbortedQueue --> Normal: EXEC -> EXECABORT
    AbortedQueue --> Normal: DISCARD
    Executing --> Normal: Return result array
    Normal --> [*]
```

This diagram is a **learning model**; it represents the core behavior. Closing a connection before `EXEC` also makes the unexecuted transaction queue on that connection unavailable for execution.

## 4. Lab 1: Observing `QUEUED` and `EXEC` for the First Time

Assume there is a dedicated standalone Redis instance for the lab at `127.0.0.1:6379`. The examples only operate on `demo:tx:*` keys.

### 4.1. Preparing the Key

From a regular terminal:

```bash
redis-cli SET demo:tx:counter 0
redis-cli GET demo:tx:counter
```

The `GET` result is `"0"`. Then open **an interactive CLI session**:

```bash
redis-cli
```

Enter sequentially:

```redis
MULTI
INCR demo:tx:counter
INCR demo:tx:counter
GET demo:tx:counter
EXEC
```

Semantic responses:

```text
MULTI                       -> OK
INCR demo:tx:counter        -> QUEUED
INCR demo:tx:counter        -> QUEUED
GET demo:tx:counter         -> QUEUED

EXEC ->
1) (integer) 1
2) (integer) 2
3) "2"
```

**Explanation:**

- Upon receiving `QUEUED`, Redis has **not** incremented the counter yet.
- `EXEC` runs the first command: `INCR` changes 0 to 1.
- Second command: `INCR` changes 1 to 2.
- Third command: `GET` reads the state after the two increments, which is `"2"`.
- Results are returned as an **array**, with positions 1, 2, and 3 corresponding to the order of the three queued commands.

In practice, RESP2/RESP3 output or Java library output may display differently, but **the result order still follows the order in which commands ran**.

### 4.2. Why Is `GET` Also Queued?

Between `MULTI` and `EXEC`, a normal `GET` command does not return data to the application immediately. It receives `QUEUED` and only has an actual result after `EXEC`.

Therefore, code like:

```text
MULTI
GET inventory:42 -> ?
if value > 0 then DECR inventory:42
EXEC
```

**is not a valid interactive program as many people imagine**: the return value of `GET` is not available when the application wants to decide the `if` branch.

If the logic must read a value and then **decide whether to write**, use `WATCH` before the transaction, or use a short Lua script / Redis Function so the check-and-update logic executes on the Redis side.

### 4.3. Empty `EXEC`

An interactive session:

```redis
MULTI
EXEC
```

If no commands were queued, `EXEC` returns an empty array and modifies no keys. This is valid behavior; do not confuse an empty array with a transaction aborted due to `WATCH`. A WATCH abort returns **null/nil**, which differs from an empty array.

## 5. How Does the Transaction Command Queue Work?

When a client calls `MULTI`, the connection switches to transaction mode. Valid commands sent afterward are **recorded in the exact order sent**, rather than executed immediately.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: MULTI
    R-->>A: OK
    A->>R: SET demo:tx:state processing
    R-->>A: QUEUED
    B->>R: GET demo:tx:state
    R-->>B: Value before transaction
    A->>R: SET demo:tx:flag 1
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Execute SET state then SET flag consecutively
    R-->>A: [OK, OK]
    B->>R: GET demo:tx:state
    R-->>B: processing
```

The diagram shows that **between `MULTI` and `EXEC`**, Redis continues serving commands from other connections, and Client A's queued commands **have not yet affected the data**.

### 5.1. The Queue Is Tied to the Connection, Not to a Key

Transaction state is the state of a **client connection**:

- Connection A calling `MULTI` queues subsequent commands from **A**.
- Connection B does not automatically join that transaction, even if operating on the same key.
- If the application uses a **connection pool**, it must not send `MULTI` on connection X and `EXEC` on connection Y.
- If multiple requests share a single connection that is accidentally left in transaction state, commands from other requests can be queued by mistake, causing very hard-to-trace bugs.

Some Java libraries provide transaction APIs that pin a connection or create a dedicated callback. Understand the **connection ownership scope** of that API rather than just calling three methods and assuming they share a session.

### 5.2. What Order Does Redis Execute In?

Commands **within an EXEC** are executed in the order they were queued. Redis does not reorder them for business optimization:

```text
MULTI
SET demo:tx:a 1
SET demo:tx:a 2
GET demo:tx:a
EXEC
```

`GET` in the `EXEC` result sees `"2"`. The two earlier `SET` commands are not collapsed into a single command from the transaction's perspective; they are executed in order.

### 5.3. Returning Results After Execution Completes

`EXEC` does not return all values immediately when you queue them. If a command returns an array, number, or error, the corresponding result element in the `EXEC` array preserves that command's type and semantics.

Applications should not merely check that `EXEC` returned "a non-empty array" and conclude **every command succeeded**: an element of the array may be a **runtime error**.

## 6. Execution Schedule Atomicity Guarantee

In a Redis transaction, once `EXEC` begins running, **commands from other clients do not interleave between the commands belonging to that transaction** on the executing node. This is the basis for keeping related states consistent with respect to other clients.

For example, a key with two Hash fields:

```redis
MULTI
HSET demo:tx:order:1001 status shipped
HSET demo:tx:order:1001 updatedBy worker-a
EXEC
```

Another client reading the Hash between those two commands **will not execute in the middle** of the transaction. Once the transaction finishes, both updates succeed if both are valid.

**However**, this does not mean reading two fields using **two independent requests at different times** always produces a consistent business snapshot. If a consumer needs to read a point-in-time snapshot, use a single command such as `HMGET`/`HGETALL` within an appropriate scope, or design a read transaction with clear interpretation.

### 6.1. Properties to Distinguish

| Desired Property | Provided by `MULTI/EXEC`? | Notes |
| --- | --- | --- |
| Run queued commands in order | **Yes** | Commands run only after `EXEC` |
| Other clients interleaving commands during EXEC | **No** | This is execution-time isolation |
| Conditionally check based on a queued GET value | **No** | Must use WATCH / script for read-modify-write |
| Roll back all succeeded updates if a later command fails | **No** | Distinguish queue-time and runtime errors |
| Transaction spanning Redis and an external database | **No** | Requires idempotency/outbox/saga design as needed |
| Transaction across keys in different slots in Cluster | **No** | Generally must share hash slot and node |
| Guarantee no data loss on power/server failure | **Not by MULTI/EXEC alone** | Depends on persistence/replication/backup |
| Automatically prevent duplicate effects on retry | **No** | Requires application-level idempotency |

### 6.2. Execution Atomicity Does Not Mean Rollback

In relational databases, learners often expect a transaction to be "either all succeed or all are undone." Redis **does not support rolling back commands already executed inside `EXEC`** in this way.

For valid commands and correctly typed data, consecutive execution can meet application needs. However, when a **runtime error** occurs, the post-`EXEC` state may contain **some succeeded changes** alongside failed commands.

This is a distinction to remember before using transactions for money transfers, inventory deductions, or critical operations.

## 7. Two Types of Errors: Queue-Time and EXEC-Time

This is the most frequently misunderstood part of `MULTI/EXEC`.

### 7.1. Errors **When Queuing a Command**

Some errors can be determined by Redis **before executing the command**, such as syntax errors, wrong number of arguments, non-existent command names, or conditions where Redis cannot queue the command due to resource protection mechanisms.

Example in an interactive `redis-cli` session:

```bash
redis-cli UNLINK demo:tx:queue-error
redis-cli
```

```redis
MULTI
SET demo:tx:queue-error created
SET demo:tx:queue-error
EXEC
```

Result interpretation:

```text
MULTI                            -> OK
SET demo:tx:queue-error created  -> QUEUED
SET demo:tx:queue-error          -> ERR wrong number of arguments ...
EXEC                             -> EXECABORT Transaction discarded ...
```

Redis flags the transaction as having a queue-time error. Upon `EXEC`, **the entire transaction is not executed and is discarded**. Even the valid queued command `SET ... created` **does not run**.

Therefore:

```bash
redis-cli GET demo:tx:queue-error
```

will return nil if the prepared key did not exist and no other client wrote to it.

**Do not interpret `QUEUED` on earlier valid commands as data having been written.**

### 7.2. Errors **During EXEC Execution**

A command may have valid syntax, yet when run encounter **wrong-type data** or a value invalid for the operation. Redis does not necessarily know the key type at queue time, because data can change before `EXEC`.

Example:

```bash
redis-cli SET demo:tx:wrongtype "this-is-string"
redis-cli UNLINK demo:tx:marker
redis-cli
```

In the interactive CLI:

```redis
MULTI
LPUSH demo:tx:wrongtype item-1
SET demo:tx:marker done
EXEC
```

Conceptual response:

```text
LPUSH ...  -> QUEUED
SET ...    -> QUEUED

EXEC ->
1) (error) WRONGTYPE Operation against a key holding the wrong kind of value
2) OK
```

`LPUSH` fails because `demo:tx:wrongtype` is currently a **String**, not a List. However, `SET demo:tx:marker done` **still runs and succeeds**. Afterward:

```bash
redis-cli GET demo:tx:marker
redis-cli TYPE demo:tx:wrongtype
```

Expect `marker` to be `"done"` and the first key to remain type `string`.

**This is not a Redis bug.** It is intentional: Redis does not roll back other commands because one command failed at runtime.

### 7.3. Table Distinguishing `EXEC` Outcomes

| Scenario | State After `EXEC` | Result |
| --- | --- | --- |
| All queued commands valid, no runtime errors | All commands executed in order | Array of success results |
| One command **fails at queue time** | Transaction discarded, no commands run | `EXECABORT` |
| One command **fails at runtime** inside `EXEC` | Some succeeded commands retain their changes | Array containing error element(s) and success element(s) |
| `WATCH` detects a key modified before `EXEC` | Queued commands are not executed | Null/nil instead of a result array |
| Client called `DISCARD` before `EXEC` | No transaction left to run | `DISCARD` returns OK; `EXEC` outside transaction errors |

A Java application must distinguish **an error of the entire EXEC call** from **an error inside individual result elements**. Do not treat a transaction as successful simply because the connection was not closed.

## 8. `DISCARD`: Canceling the Queue Before Execution

`DISCARD` is used when a transaction that has not yet called `EXEC` must be abandoned:

```bash
redis-cli SET demo:tx:discard original
redis-cli
```

In an interactive session:

```redis
MULTI
SET demo:tx:discard changed
INCR demo:tx:counter
DISCARD
GET demo:tx:discard
```

Expected behavior:

- The two commands `SET` and `INCR` in the transaction return `QUEUED`.
- `DISCARD` returns `OK`.
- `GET demo:tx:discard` runs **normally outside the transaction** and still reads `"original"`.
- The counter is not incremented by the discarded `INCR`.

If you call `EXEC` immediately after `DISCARD`, Redis returns an error like **EXEC without MULTI**, because the connection has already exited transaction mode.

### 8.1. DISCARD Is Not Rollback After EXEC

`DISCARD` only cancels **an unexecuted queue**. It cannot undo changes from a transaction that has already completed.

If work has already partially run at the business level, you need a **compensating action**, result inspection, or recovery from another data source. Do not try to call `DISCARD` as a SQL `ROLLBACK` after `EXEC`.

### 8.2. Canceling on Application Errors

If a service builds a transaction and detects an error **before EXEC**, it should call `DISCARD` or close the connection properly so transaction state does not linger for a subsequent request. However, distinguish between "definitely has not called EXEC" and "sent EXEC but lost the response"; the latter has an **indeterminate** outcome on the client side and cannot be resolved with DISCARD.

## 9. Concurrency: Why `MULTI/EXEC` Alone Does Not Solve Read-Modify-Write

Suppose two services both want to place an order by decrementing inventory if stock remains:

```text
stock:item:42 = 1

Client A: GET stock:item:42 -> 1
Client B: GET stock:item:42 -> 1

Client A: MULTI
          DECR stock:item:42
          EXEC           -> 0

Client B: MULTI
          DECR stock:item:42
          EXEC           -> -1
```

**Both transactions executed atomically**, yet the business rule "do not oversell inventory" was violated. The reason: the condition `stock > 0` was checked **outside** the transactions at different points in time.

**Conclusion:** `MULTI/EXEC` guarantees no command interleaving **while EXEC runs**, but **it does not automatically verify whether a value read before the transaction is still valid at EXEC time**.

### 9.1. When Only Incrementing a Counter, Prefer Single Atomic Commands

For a counter without complex conditions, use:

```bash
redis-cli INCR demo:tx:counter
redis-cli DECR demo:tx:counter
redis-cli HINCRBY demo:tx:metrics hits 1
```

Each command updates a Redis value atomically at the command level, avoiding lost updates from `GET → compute in Java → SET`.

**Do not wrap every single `INCR` in MULTI/EXEC if there are no dependent commands.** A transaction does not make a single increment command "more atomic."

## 10. `WATCH`: Optimistic Locking Before MULTI

`WATCH` lets an application monitor one or more keys. If any watched key is modified by another client (or by a change event Redis counts as a modification) **before EXEC**, Redis can reject the transaction with a null/nil result.

**Required conceptual order:**

```text
WATCH key
GET key                 # read value outside MULTI
check condition
MULTI
update commands
EXEC                    # runs or returns null if WATCH failed
```

`WATCH` is an **optimistic concurrency** mechanism; it does not lock keys and does not make other writers wait.

### 10.1. Two-Client Lab: Observing a WATCH Abort

Setup:

```bash
redis-cli SET demo:tx:watched 10
```

Open **two separate interactive `redis-cli` sessions**.

**Client A:**

```redis
WATCH demo:tx:watched
GET demo:tx:watched
```

A sees `10`. Do not call MULTI yet.

**Client B:**

```redis
INCR demo:tx:watched
```

B changes the value to `11`.

**Client A continues:**

```redis
MULTI
SET demo:tx:watched 9
EXEC
```

Because the watched key was modified by B, A's `EXEC` returns **nil/null** and **does not execute `SET ... 9`**.

Afterward:

```redis
GET demo:tx:watched
```

The value remains `11` in this example, assuming no other writers.

### 10.2. WATCH Works Like a Conditional Retry Loop

Pseudocode for an inventory reservation algorithm:

```text
reserveOne(key):
    loop with retry limit:
        WATCH key
        current = GET key

        if current is missing or current <= 0:
            UNWATCH
            return OUT_OF_STOCK

        MULTI
        DECR key
        result = EXEC

        if result == null:       # optimistic conflict
            backoff()
            continue

        validate every EXEC result
        return RESERVED

    return CONFLICT_RETRY_EXHAUSTED
```

Things to do in production code:

- **Read with GET outside MULTI** to know the current value.
- Check value type, magnitude, and quantity to deduct.
- Call `UNWATCH` if not proceeding with a transaction after the check step.
- After a successful `EXEC` or `DISCARD`, WATCH state is cleared by Redis.
- Limit retries, apply backoff, and measure conflict rate; do not spin indefinitely on a hot key.
- If multiple keys are involved, ensure you WATCH all keys that must be controlled and comply with Redis Cluster rules.

### 10.3. WATCH Is Not a Solution for Every Business Case

`WATCH` prevents stale-read overwrites when conditions are checked properly; it does **not**:

- Provide transactions across external databases.
- Undo a side effect already executed before EXEC.
- Deduplicate requests when a client retries after a timeout.
- Conveniently handle complex logic with hundreds of check loops on a very hot key.

For short conditions—such as **reading stock, checking, and deducting if sufficient**—a Lua script or Redis Function can combine the logic into a single call, avoiding repeated WATCH conflict loops. However, long scripts also have costs and **lack general rollback for all runtime errors**.

## 11. `WATCH` and `UNWATCH`: Timing, Expiration, and Connections

### 11.1. WATCH Must Be Placed Before MULTI

**Conceptually correct** example:

```redis
WATCH demo:tx:balance
GET demo:tx:balance
MULTI
SET demo:tx:balance 80
EXEC
```

If within the same session you try calling `WATCH` after `MULTI`, Redis will not provide the same watch-before-transaction semantics. Use `WATCH` before starting to queue commands.

### 11.2. What Operations Cause WATCH to Fail?

A watched key can be modified by another writer via `SET`, `DEL`, `INCR`, Hash field edits, or other changes recognized by Redis's watch tracking. **Key expiration or eviction** can also invalidate WATCH, depending on the deployed Redis version's behavior (notably, Redis 6.0.9 and later treat key expiration as a modification for WATCH).

When working with TTL, do not assume "no client wrote to it, so WATCH must still be valid." Automatic key deletion events and eviction policies can also participate.

### 11.3. Use UNWATCH When Not Proceeding to Commit

```redis
WATCH demo:tx:balance
GET demo:tx:balance
UNWATCH
```

`UNWATCH` removes all watched keys. If the application decides not to transact because data is invalid or balance is insufficient, clean up the connection state before returning it to the pool.

`EXEC` and `DISCARD` also clear the corresponding WATCH state, whether EXEC succeeds or the transaction is canceled. With connection pools, always account for exception, timeout, and cancellation branches so a connection with an open transaction is never returned to another request.

## 12. How Do Transactions Differ from Pipelining?

**Pipelining** optimizes **how commands are sent over the network**: the client sends multiple commands without waiting for each individual reply. **MULTI/EXEC** is a mechanism to **group commands so Redis executes them consecutively**.

| Criterion | Pipelining | MULTI/EXEC |
| --- | --- | --- |
| Primary goal | Reduce round trips / network latency | Prevent other clients' commands from interleaving during group execution |
| Send multiple commands before reading responses | **Yes** | Possible, though commands receive QUEUED before EXEC |
| Guarantee commands are not interleaved by other clients | **Not from pipelining alone** | **Yes, during the EXEC phase** |
| Can the first command's result immediately decide the next command at the client? | No, if the client has not read the response | No, inside the transaction queue |
| Does one command error roll back other commands? | No | No, for runtime errors during EXEC |
| Usable with WATCH? | Can be combined via proper client API sequencing | WATCH is a complementary mechanism for transactions |
| Must hold a single connection? | Usually yes, to preserve pipeline ordering | **Mandatory** for MULTI/EXEC state |
| Combinable together? | **Yes** | MULTI, commands, and EXEC can be pipelined if the client supports it |

### 12.1. Pipelining Is Not a "Silent Transaction"

Suppose Java sends via a pipeline:

```text
LPUSH recent:list event-A
LTRIM recent:list 0 99
```

This reduces round trips compared to two sequential request-wait cycles, but Redis is **not instructed** to execute them as a transaction; another client's command could interleave if data arrives or is processed in separate turns.

If the application requires readers never to see the List exceed the limit, use:

```text
MULTI
LPUSH recent:list event-A
LTRIM recent:list 0 99
EXEC
```

**Warning:** Using connection pools and async APIs changes how responses are received, not atomic semantics. Verify that the client/library actually emits `MULTI` and `EXEC`.

## 13. Transaction or Lua for Check-Then-Write Logic?

When updating multiple commands **without depending on intermediate results**, MULTI/EXEC is usually simpler:

```redis
MULTI
LPUSH recent:list new-event
LTRIM recent:list 0 99
EXEC
```

When a condition depends on current data, you have two typical options:

1. **`WATCH` + `MULTI/EXEC`:** read and compute on the client, catch conflicts before commit, and retry.
2. **Lua script / Redis Function:** run the check and update in Redis in a single atomic call, avoiding the gap between reading and sending write commands.

### 13.1. Lua Example: Deducting Stock When Sufficient

Script illustrating a non-negative integer stock key:

```lua
local key = KEYS[1]
local amount = tonumber(ARGV[1])

if not amount or amount < 1 or amount ~= math.floor(amount) then
    return redis.error_reply("invalid amount")
end

local raw = redis.call("GET", key)
if not raw then
    return redis.error_reply("stock key is missing")
end

local current = tonumber(raw)
if not current or current < 0 or current ~= math.floor(current) then
    return redis.error_reply("invalid stock value")
end

if current < amount then
    return 0
end

redis.call("DECRBY", key, amount)
return 1
```

A lab invocation example using `EVAL` (compact script):

```bash
redis-cli SET demo:tx:stock 2
redis-cli EVAL 'local n=tonumber(ARGV[1]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("bad amount") end; local s=tonumber(redis.call("GET",KEYS[1])); if not s or s<n then return 0 end; redis.call("DECRBY",KEYS[1],n); return 1' 1 demo:tx:stock 1
redis-cli GET demo:tx:stock
```

In this example, if initial stock is 2, `EVAL` returns `1` and 1 unit remains. This is a demonstration only; it does not include reservations with TTL, idempotency by order ID, or compensation on payment failure.

**Benefits:** checking and deducting run consecutively in Redis without another client interleaving. **Limits:** scripts must be short to avoid blocking the server; runtime errors after some write commands can still leave changes behind, so validate before side effects.

### 13.2. Do Not Turn Lua into Giant Business Logic

Redis executes a Lua script atomically with respect to other clients while the script runs. A script scanning millions of members or running large loops can keep Redis busy and increase latency for all other requests.

Choose MULTI/EXEC for short, clear command groups; use WATCH or scripts when logic requires conditions, and prefer built-in single Redis commands like `INCR`/`HINCRBY` when they directly solve the problem.

## 14. TTL and Transactions: Keeping State with a Lifecycle

A common case is writing cache data and setting a TTL:

```redis
MULTI
SET demo:tx:cache:42 '{"status":"ready"}'
EXPIRE demo:tx:cache:42 300
EXEC
```

If both commands succeed, the key gets the new value and a 300-second TTL in execution order. Other clients do not see a state where SET ran without EXPIRE **while EXEC is running**.

However:

- A plain String `SET` can **clear an old TTL** if appropriate options are not used; check `KEEPTTL`, `EX`, or `PX` policies.
- If you only need **one String value with a TTL**, a single `SET key value EX 300` sets both value and expiry **atomically at the command level**, simpler than MULTI.
- `EXPIRE` returns its success/failure result in the EXEC array; the application must check it when TTL matters.
- Expiration/eviction can affect WATCH logic when keys are watched.
- TTL applies **to the key**, not individually to Hash fields or List elements.

### 14.1. Do Not Use Transactions to "Delay" Expiration

`EXEC` executes when sent, not at a scheduled timestamp. If you need to run a task at a future time, use a scheduler with Sorted Sets, Streams, or an appropriate job mechanism; `MULTI/EXEC` is not a time-delayed execution queue.

## 15. Redis Cluster: Multiple Keys in a Transaction Must Share the Same Hash Slot

In Redis Cluster, keys are distributed across **16,384 hash slots**. Multi-key transactions must obey multi-key operation limits—commonly, **all keys belong to the same hash slot** and are routed to the right primary owning that slot.

Example of related key design:

```text
order:{1001}:state
order:{1001}:history
order:{1001}:metrics
```

The three keys share the **hash tag `{1001}`**, so they map to the same slot. A transaction updating state and history for the same order can be designed on that slot.

Out-of-scope example:

```text
user:{42}:balance
user:{43}:balance
```

Two different hash tags **do not guarantee the same slot**, so transferring money between two users cannot be treated as an ordinary cross-shard MULTI/EXEC transaction.

### 15.1. Same Node Is Not Enough If Slots Differ

In Cluster, one primary can manage **multiple slots**, but the validity condition for multi-key operations is not merely that two keys happen to sit on the same host. Two keys in different slots can still trigger a `CROSSSLOT` error.

Verify the design beforehand:

```bash
# Works only on a Redis Cluster lab that supports CLUSTER KEYSLOT.
redis-cli -c -p 7000 CLUSTER KEYSLOT 'order:{1001}:state'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'order:{1001}:history'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{42}:balance'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{43}:balance'
```

Do not assume keys with the same `order:` prefix share a slot; the valid hash tag or slot calculation determines that.

### 15.2. Hash Tags Have Trade-Offs

Forcing all keys into a tag like `{global}` so every transaction "shares a slot" can create a **hot slot / hot primary**, defeating Cluster's scaling benefits. Choose tags by **the entity or data group that genuinely needs joint updates**, not system-wide.

If a business workflow requires modifying multiple shards and separate databases, design an application-layer consistency protocol (e.g., outbox, idempotency, compensating steps) rather than trusting MULTI/EXEC to solve distributed transactions automatically.

## 16. Client Disconnects, Timeouts, and "Did EXEC Run?"

There is a different case from `DISCARD`:

```text
Client sends MULTI
Client sends INCR + LPUSH -> QUEUED
Client sends EXEC
Network drops before client receives EXEC reply
```

The application **cannot be certain solely from the lost response** whether `EXEC`:

- Never reached Redis, and thus did not run; **or**
- Reached Redis and ran successfully, but the response was lost.

**Do not blindly retry a transaction containing `INCR`, `LPUSH`, or non-idempotent side effects.** If EXEC already ran, retrying can double-count or write duplicate events.

### 16.1. Designing Idempotency

For example, updating reward points for an order ID. Instead of running `INCRBY points 10` on every retry, store a marker or event ID indicating "order-1001 already applied" and only perform the update if it does not yet exist, within an appropriate atomic update unit.

One approach is to use:

- A Set/Hash storing processed transaction IDs, combining check and write atomically.
- A Lua script that reads the idempotency key and checks/writes within the same operation.
- A unique constraint or conditional update in the source-of-truth database.
- Outbox/idempotent consumer patterns if the work spans multiple systems.

Choose the specific approach based on retention, TTL, and consistency requirements; a dedup key that expires too early can still allow an old retry to cause duplicates after expiration.

### 16.2. Client Errors and In-EXEC Errors Are Two Different Classes

| Error | What Does the Client Know for Certain? | Handling Approach |
| --- | --- | --- |
| `EXECABORT` from queue-time error | The command group did not execute | Fix syntax/schema and retry if valid |
| EXEC array has a `WRONGTYPE` element | Some commands already ran; must inspect each element | Reconcile state and fix data/logic |
| WATCH abort (null/nil) | The queued transaction did not run | Re-read and perform bounded retry |
| Timeout **before sending EXEC**, confirmed not sent | Commands were only queued, no effect occurred | Discard/close connection properly |
| Timeout / lost reply **after sending EXEC** | Outcome may be unknown to client | Reconcile by business ID, idempotent retry |
| Redis restart/failover | Must check persistence/replication and retained state | Recover/reconcile from a reliable source |

Do not catch a single `Exception` and assume every case can retry through the same branch.

## 17. Persistence, Replication, and Durability Levels

`MULTI/EXEC` ensures commands are organized and executed within Redis's transaction boundary. However, **durability after a crash** is a separate issue:

- With **RDB**, recovered data depends on when the snapshot was taken.
- With **AOF**, durability depends on the logging mechanism, `appendfsync`, file state, and recovery process.
- **Replication** is usually asynchronous; a replica may not have received the latest changes when the primary fails.
- **Failover** may require the client to reconnect, evaluate the EXEC outcome state, and handle retries.

Do not conclude that "MULTI guarantees transactions are never lost" without verifying persistence settings and system RPO/RTO.

### 17.1. Choose Rebuildable Business Units

If a transaction updates a Redis cache while the primary source of truth lives in a database, ensure you can **rebuild the cache** after data loss. If Redis is a critical data store, evaluate backup/restore and appropriate durability guarantees.

In event/order systems, a **transaction/event ID** independent of Redis is often needed for reconciliation and controlled reprocessing, especially when the transaction involves side effects outside Redis.

## 18. Java Lettuce: Transactions on the Same Connection

This Java 17 example uses `lettuce-core` with standalone Redis. It demonstrates the principle of **one `StatefulRedisConnection`** for `MULTI`, queued commands, and `EXEC`.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class MultiExecExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:tx:java:recent:42";
            String newEvent = "order-created:1001";

            // These commands must share the same connection.
            redis.multi();
            redis.lpush(key, newEvent);  // queued
            redis.ltrim(key, 0, 99);     // queued

            TransactionResult result = redis.exec();

            if (result == null || result.wasDiscarded()) {
                throw new IllegalStateException("Transaction was discarded");
            }

            // Each command has its own result; do not ignore errors during EXEC.
            System.out.println("EXEC results = " + result);
            System.out.println("List length = " + redis.llen(key));
        } finally {
            client.shutdown();
        }
    }
}
```

**Explanation:**

- `redis.multi()` starts a transaction on the open connection.
- `lpush` and `ltrim` are queued; do not rely on their return values **at call time** to determine the update result.
- `redis.exec()` returns a `TransactionResult` per the compatible Lettuce API, representing execution results.
- `result.wasDiscarded()` helps identify cases where the transaction was canceled, such as a WATCH conflict per client/library behavior.
- **A non-discarded EXEC result does not prove every command succeeded**: production code must handle per-result errors and client-provided exceptions.
- `llen` runs **after EXEC**, outside the transaction, to observe the state at a separate time.

API names/reply types depend on the Lettuce version. Test against the project's actual dependency; the example focuses on Redis semantics and connection scope, and does not replace integration testing.

### 18.1. Errors While Building a Transaction in Java

In real service applications, an exception may occur before sending `EXEC`. Once a transaction is open, properly release the state:

```java
// Supplementary pseudocode for client transaction API:
beginMultiOnConnection();

try {
    queueCommandA();
    queueCommandB();
    execAndInspectEachResult();
} catch (Exception ex) {
    if (execWasDefinitelyNotSent()) {
        discardOrCloseConnection();
    } else {
        // Do not assume the transaction has not run.
        reconcileTransactionByBusinessId();
    }
    throw ex;
}
```

This is **pseudocode**, not a Lettuce API with those exact method names. When using a pool, ensure a connection is never returned while still in an unfinished MULTI mode. With async commands, `QUEUED` futures do not substitute for checking the final `EXEC` result.

### 18.2. WATCH with Java

An optimistic locking flow in Java requires:

```text
same connection:
  WATCH key
  current = GET key
  if invalid:
      UNWATCH
      return

  MULTI
  SET/DECRBY/other queued updates
  result = EXEC

  if result == null/discarded:
      retry read from WATCH with backoff
  else:
      inspect all results
      return
```

Do not use different connections across WATCH, GET, MULTI, and EXEC. Do not loop infinitely when thousands of writers contend on a key; measure conflicts and consider scripts or less contended key designs.

## 19. Performance and Transaction Observability

A transaction eliminates interleaving among commands inside `EXEC`, but **it does not make the work inside free**.

Example:

```text
MULTI
SMEMBERS very:large:set
LRANGE huge:list 0 -1
HGETALL huge:hash
EXEC
```

If these commands return very large datasets, Redis still has to process them when EXEC runs, allocate the result array, and transmit it back to the client. Wrapping them in a transaction does not shrink the response size; it can even extend how long other clients must wait.

### 19.1. Signals to Monitor

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

- `INFO commandstats` and `SLOWLOG` help detect heavy commands; inspect commands inside EXEC as well as metrics for your Redis version.
- `INFO cpu` and `INFO memory` show server health as request volume rises.
- `INFO clients` helps observe connections and client states.
- `LATENCY` is useful when corresponding latency event monitoring is enabled.
- Measure p95/p99 in Java: from transaction start to receiving the EXEC result, and separately track **WATCH abort/retry rate** when using optimistic locking.

### 19.2. Limiting Transaction Size

Avoid queuing **hundreds of thousands of commands** in one transaction just to save round trips. They can consume queue memory, keep the Redis execution thread busy for a long time during `EXEC`, grow output buffers, and increase latency for other clients.

A sensible operational rule:

- Only group commands that **truly require the same execution boundary**.
- Split large batch tasks into smaller groups when business rules permit.
- Avoid commands that return entire giant keys.
- Monitor execution time and response bytes, not just command count.
- Use short scripts when conditional logic is needed; do not move heavy batch logic entirely into scripts.

## 20. Comprehensive Practice Scenarios

### Exercise A — List Keeping the Three Most Recent Activities

Prepare the key:

```bash
redis-cli UNLINK demo:tx:recent:exercise
redis-cli LPUSH demo:tx:recent:exercise event-1 event-2 event-3
redis-cli LRANGE demo:tx:recent:exercise 0 -1
```

Since `LPUSH` prepends on the left, the initial order is:

```text
[event-3, event-2, event-1]
```

In **one interactive redis-cli session**, run:

```redis
MULTI
LPUSH demo:tx:recent:exercise event-4
LTRIM demo:tx:recent:exercise 0 2
LRANGE demo:tx:recent:exercise 0 -1
EXEC
```

**Answer:**

- `LPUSH` returns length `4` in the EXEC array.
- `LTRIM` returns `OK`.
- `LRANGE` in the same transaction returns `[event-4, event-3, event-2]`.
- No other client can read between LPUSH and LTRIM **while EXEC is executing**.

### Exercise B — Queue-Time or Runtime Error?

**Scenario 1:**

```redis
MULTI
SET demo:tx:x 1
SET demo:tx:x
EXEC
```

**Answer:** The second `SET` has the wrong number of arguments, producing a **queue-time** error; `EXEC` reports `EXECABORT`, and the first `SET` does not run.

**Scenario 2:** `demo:tx:y` is currently a String.

```redis
MULTI
LPUSH demo:tx:y abc
SET demo:tx:flag yes
EXEC
```

**Answer:** `LPUSH` is syntactically valid so it is queued, but at runtime it raises `WRONGTYPE`. `SET demo:tx:flag yes` still succeeds. There is no rollback.

### Exercise C — Identifying Replies Before and After EXEC

**Question:** Why does a `GET` between `MULTI` and `EXEC` not immediately return `"100"` even if the key already exists?

**Answer:** Redis places `GET` in the queue and returns `QUEUED`. The read result is only returned inside the `EXEC` result array, reflecting the state at the moment the GET command actually runs inside the batch.

### Exercise D — Two Clients Placing Orders Simultaneously

**Question:** Stock = 1. Both clients read stock outside their transactions, then each runs `MULTI; DECR; EXEC`. Why does overselling still happen?

**Answer:** The condition was checked before the transactions and was not protected. `MULTI/EXEC` only isolates commands inside each EXEC; it does not verify that the stale `GET` value is still valid. Use `WATCH`/CAS or an atomic check-and-deduct script.

### Exercise E — DISCARD

**Question:** After `MULTI`, two `INCR` commands return `QUEUED`, and then the client calls `DISCARD`. Does the counter change?

**Answer:** Not from those two queued commands. `DISCARD` cancels the queue before the commands run. `DISCARD` does not undo previously executed `EXEC` transactions.

### Exercise F — Redis Cluster

**Question:** Is a transaction updating `account:{u1}:balance` and `account:{u2}:balance` guaranteed valid in Redis Cluster?

**Answer:** No. Two different hash tags do not guarantee the same slot. Multi-key transactions must satisfy the same-hash-slot requirement; cross-shard transfers require application-layer consistency design.

### Exercise G — Lost Response

**Question:** Java sends `EXEC` and times out. Should it automatically call `INCR` again as if nothing happened?

**Answer:** No. The transaction may have run while the response was lost. A business ID, state reconciliation, and idempotent retry are required—not blind re-incrementing.

### Exercise H — Choosing the Right Tool

**Question:** For the following three needs, what should be used?

1. Simply increment page views.
2. Record an event and keep the 100 most recent events.
3. Deduct inventory if stock is available.

**Answer:** (1) Single `INCR`; (2) `MULTI/EXEC` containing `LPUSH + LTRIM`, or a short script; (3) `WATCH + MULTI/EXEC` or an atomic check-and-deduct Lua/Redis Function, with idempotency if business requirements demand it.

## 21. Common Mistakes and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `EXEC without MULTI` | No active transaction on the current connection | Keep MULTI/EXEC in the same session; avoid calling EXEC after DISCARD |
| All commands return `QUEUED` but data has not changed | `EXEC` has not been called | Explicitly EXEC or DISCARD; do not treat QUEUED as a final result |
| `EXECABORT` | A command failed at queue time | Fix syntax/argument count; check errors before EXEC |
| EXEC array has one `WRONGTYPE` while other data changed | Runtime error; Redis does not roll back | Check each element; validate data types/schema |
| WATCH repeatedly aborts | Another writer modifies key or key expires/evicts | Bounded retry with backoff; optimize hot key or use script |
| WATCH inside MULTI does not work | WATCH must come before MULTI | Fix order to WATCH → GET → MULTI → EXEC |
| Two clients still drive stock negative | Using DECR in MULTI without protecting the condition | WATCH or atomic check-and-write Lua script |
| Queue leaks into another request | Reusing a connection still in MULTI | DISCARD/close connection and manage pool properly |
| One retry increments counter twice | EXEC ran but client lost the response | Idempotency key and state reconciliation |
| Pipelining mistaken for a transaction | Pipelining does not prevent interleaving | Use MULTI/EXEC if an execution boundary is needed |
| Huge transaction slows Redis down | Too many heavy commands or large responses | Limit batch size, measure latency, split workload |
| Cross-slot MULTI error | Keys do not share a hash slot in Cluster | Design scoped hash tags, verify with KEYSLOT |
| Using `{global}` to avoid all CROSSSLOT errors | Hot slot, prevents horizontal scaling | Scope hash tags to entities needing joint operations |
| SET inside transaction drops old TTL | SET can overwrite TTL | Use SET EX/KEEPTTL or EXPIRE per policy |
| Checking only "EXEC is not null" | Ignores runtime errors inside the array | Inspect every result element and handle errors |
| Redis restart after EXEC loses updates | Insufficient persistence/replication | Review AOF/RDB/replica, backups, and RPO |
| Long script stalls Redis | Lua is atomic but blocks while running | Keep scripts short; avoid large loops |
| Calling DISCARD to "roll back" after EXEC | DISCARD only cancels unexecuted transactions | Build separate compensation/reconciliation logic |

## 22. Safe Implementation Checklist

Before using `MULTI/EXEC` in a Java service, verify:

1. **Purpose:** Do you really need to group multiple commands, or is a single atomic command sufficient?
2. **Connection:** All steps—MULTI → queued commands → EXEC/DISCARD—execute on the exact same connection.
3. **Results:** The application distinguishes `QUEUED`, the `EXEC` array, `EXECABORT`, WATCH abort, and runtime errors.
4. **Atomicity:** You understand there is no runtime rollback and no interleaving during EXEC execution.
5. **Conditions:** If performing read-check-write, you use WATCH or a script instead of a stale GET.
6. **Key types:** Prefixes/types are consistent to avoid WRONGTYPE or invalid schema data at EXEC.
7. **TTL:** `SET`, `EXPIRE`, and key lifecycles follow a clear policy.
8. **Concurrent writers:** Tested with two connections and realistic conflict scenarios.
9. **Retries:** Transactions with `INCR`/`LPUSH` are never blindly retried after a timeout.
10. **Redis Cluster:** Multi-key operations share a valid hash slot without creating a global hot tag.
11. **Performance:** Batches are short, responses bounded, and p95/p99 plus WATCH retry rates are monitored.
12. **Durability:** Persistence, replication, failover, and recovery sources meet business requirements.
13. **Resource cleanup:** Exception/cancellation handling never returns a connection still in MULTI state to the pool.
14. **Integration tests:** Tests verify transaction execution against the real client version, including queue-time errors, runtime errors, and WATCH conflicts.

## 23. Key Takeaways

- **`MULTI` starts queuing, not executing.** Every valid command in the transaction receives `QUEUED`; `EXEC` is what executes them.
- **`EXEC` returns an array of results in queued order**, which may include runtime error elements.
- **During EXEC, no commands from other clients interleave between the transaction's commands** on the executing node.
- **Queue-time errors** cause `EXECABORT` and run no commands; **runtime errors** do not roll back previously succeeded commands.
- **`DISCARD` only cancels an unexecuted queue**, and does not roll back a completed EXEC.
- **WATCH is optimistic locking before MULTI**; when a watched key changes before EXEC, the transaction aborts with null/nil and the application decides whether to retry.
- **Pipelining reduces round trips without providing atomicity**; Lua/Redis Functions suit conditional atomic check-and-updates, but must stay short and handle errors.
- **Transactions belong to one connection.** In Cluster, multiple keys must share a hash slot; there is no cross-shard distributed transaction.
- **Timeouts after sending EXEC produce an outcome that may be unknown to the client.** Idempotency and business reconciliation are needed before retrying.
- **MULTI/EXEC does not replace persistence configuration or guarantee zero data loss**; backups, replication, and RPO/RTO still require design and verification.

Mastering `MULTI`, `EXEC`, and `QUEUED` semantics is foundational to designing safe concurrent updates with Redis. What matters most is not merely "having a transaction," but **placing the execution boundary in the right spot, inspecting results properly, protecting business invariants, and recovering cleanly when failures happen**.
