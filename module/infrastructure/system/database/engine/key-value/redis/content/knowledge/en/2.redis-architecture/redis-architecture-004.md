# Single-Command Atomicity and Boundaries Across Multiple Commands

## 1. Why Is Atomicity Fundamental When Using Redis?

Redis is a key-value data store commonly used as a cache, counter, session store, queue, and coordinator for concurrent tasks. Many applications and processes can send commands to the same Redis server. When two applications update the same key, what matters is not only **which command runs faster**, but also **which unit of operation Redis guarantees to execute completely**.

**Atomicity** of an operation means that other clients cannot observe an intermediate state of that operation: according to the execution order on a single Redis server, the operation completes before the next operation can touch the relevant data. For ordinary commands like `INCR`, `HSET`, `LPUSH`, or `ZINCRBY`, Redis executes a single command as an atomic unit on the server.

This does **not** mean that a sequence of commands sent by an application is automatically atomic. For example, two commands—`GET` followed by `SET`—remain two independent operations; another client can update the key in between.

Lesson objectives:

- Distinguish single-command atomicity from coordinating **multiple commands**.
- Recognize data race bugs such as *lost updates*, *check-then-act*, and the gap between writing data and setting a TTL.
- Choose the right tool: built-in commands, `MULTI/EXEC`, `WATCH`, or Lua scripts.
- Understand guarantee boundaries with replication, Redis Cluster, persistence, and multiple Redis servers.

## 2. How Does Redis Execute Commands?

In the standard Redis model, command processing and data-structure mutations are primarily executed sequentially on the main execution thread of **a single Redis server**. Redis may use auxiliary threads for certain I/O or background tasks; that does not cause two commands modifying the same data to run concurrently in the main command execution path.

Suppose key `counter:views` currently holds `10`:

~~~text
Client A                  Redis server                 Client B
   |                           |                           |
   |------ INCR counter:views ->|                           |
   |                           | 10 -> 11 (single command) |
   |<------------ 11 ----------|                           |
   |                           |<--- INCR counter:views ---|
   |                           | 11 -> 12 (single command) |
   |                           |------------ 12 ---------->|
~~~

The final result is `12` regardless of whether Redis schedules A before B or B before A. Each `INCR` reads the current value, increments it, and writes it back within **a single Redis command**. The other client cannot insert a command between the internal read and write steps of `INCR`.

Scope to remember:

1. This guarantee applies to command processing on **one Redis server**; it does not automatically extend into a distributed transaction across multiple servers.
2. "Atomic" describes protection against interleaving by other operations; it is **distinct** from data being durably persisted to disk or present on replicas.
3. Waiting commands such as `BLPOP` or `XREAD BLOCK` can register a wait state and yield the server to process other clients. Do not interpret "one atomic command" as "every command occupies the server for its entire wait duration."

## 3. Classic Trap: `GET` Then `SET` Causes Lost Updates

Suppose `SET counter:orders 100` has been executed. Both application A and application B want to increment the counter by one, but write their own "read–compute–write" logic:

~~~text
Time         Client A                      Client B
t1           GET counter:orders -> 100
t2                                         GET counter:orders -> 100
t3           SET counter:orders 101
t4                                         SET counter:orders 101

Final value: 101. Expected value: 102.
~~~

Each `GET` and each `SET` is an atomic command, but **the overall `GET → add 1 → SET` sequence is not atomic**. B overwrites A's result. This is a *lost update* bug.

The right way to handle simply incrementing a counter:

~~~redis
SET counter:orders 100
INCR counter:orders
INCR counter:orders
GET counter:orders
# "102"
~~~

No application-side lock is needed because `INCR` expresses the exact intended update. For other data types, prefer built-in commands that perform the complete operation: `HINCRBY` for a Hash field, `ZINCRBY` for a Sorted Set score, `SADD` to add members to a Set, and `LPUSH` or `RPUSH` to add items to a List.

### Example in a Java Application

With Lettuce, multiple Java threads or instances can safely update a counter using a single `INCR` command:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class AtomicCounterDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            Long newValue = redis.incr("metrics:views:home");
            System.out.println("New views: " + newValue);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Replacing `redis.incr(...)` with two calls—`redis.get(...)` and `redis.set(...)`—reintroduces the race window, even if both commands are invoked from the same Java method. `synchronized` within one JVM also cannot protect against multiple application instances.

## 4. "Check-Then-Act" Can Also Fail

Consider an inventory item with 1 unit remaining. Two clients simultaneously execute:

~~~text
GET stock:sku-42         # each client sees 1
If quantity > 0:
    DECR stock:sku-42    # both can decrement together
~~~

`DECR` alone is atomic, but the condition "decrement only if stock remains" sits **outside** the command. Consequently, both clients can pass the initial check and ultimately drive inventory down to `-1`. An atomic increment/decrement does not automatically enforce surrounding business constraints.

Variants of this bug are very common:

- Reading a balance and deducting funds with `SET` without re-verifying the balance.
- Calling `EXISTS` on a key and then `SET` on it, assuming no one else creates the key in between.
- Calling `GET` on the current value and then deciding to `DEL`, while another client may replace the value in the meantime.
- Reading multiple keys with separate commands to build a report, assuming all values reflect the exact same point in time.

Design principle: **combine the check and state change into a single Redis-guaranteed unit**, or use a conflict-detection mechanism with retries.

## 5. When Is a Single Redis Command Enough?

Redis already provides many commands expressive enough to solve common problems without transactions:

| Need | Error-Prone Sequence | Appropriate Choice |
|---|---|---|
| Increment a counter | `GET` → add → `SET` | `INCR` / `INCRBY` |
| Increment a Hash field | `HGET` → add → `HSET` | `HINCRBY` |
| Add to a leaderboard score | `ZSCORE` → add → `ZADD` | `ZINCRBY` |
| Create a key only if absent | `EXISTS` → `SET` | `SET key value NX` |
| Write a value and set TTL together | `SET` → `EXPIRE` | `SET key value EX seconds` or `PX milliseconds` |
| Swap a value and get the old one | `GET` → `SET` | `GETSET` or the `GET` option on `SET` |
| Add a unique element | `SISMEMBER` → `SADD` | `SADD` (returns count of newly added elements) |

Example of setting a cached value with a TTL in one command:

~~~redis
SET cache:product:42 "{ \"name\": \"Pen\", \"price\": 15000 }" EX 60
~~~

Redis sets the value **and** expiration time as a single operation. If you use `SET` followed by `EXPIRE`, the application could crash or lose connection after `SET`; the key would then persist without a TTL. Other clients could also read the key in the gap between the two commands.

**Note:** A more expressive command does not automatically enforce complex business rules. `DECR` guarantees an atomic subtraction, yet still allows negative numbers. If you need "decrement only when stock > 0," you must combine the condition with the update using the approaches in the following sections.

## 6. Pipelining Reduces Latency, Not Create Transactions

When **pipelining**, a client sends multiple commands back-to-back without waiting for each command's individual reply; this reduces network *round trips*. However, pipelining is a command-transmission optimization and **does not provide atomicity guarantees for the group of commands**.

~~~text
Client A pipeline: GET k; SET k 11
Client B:          SET k 99
~~~

Correctness must not depend on assuming all commands inside the same pipeline are always treated as an uninterruptible transaction. Actual execution order depends on how the server receives and processes data from connections. Within a single connection, commands are still processed in send order, but that does not prevent interference from other connections between independent commands.

A pipeline of `GET` followed by `SET` therefore **does not fix** lost updates. If the requirement is "increment by 1," send a single `INCR` command; if conditional updates are needed, consider `WATCH` or Lua.

## 7. `MULTI/EXEC`: Executing a Group of Commands Back-to-Back

Redis supports transactions using:

- `MULTI`: enters command-queuing mode.
- Commands after `MULTI`: receive `QUEUED` and do not execute immediately.
- `EXEC`: executes the queued commands in order, **preventing commands from other clients from interleaving inside this group** on the same Redis server.
- `DISCARD`: cancels the queued commands before `EXEC`.

~~~redis
MULTI
INCR metrics:orders
INCR metrics:orders:today
EXPIRE metrics:orders:today 86400
EXEC
~~~

While `EXEC` runs, other clients cannot observe the state after the first `INCR` and before the second `INCR`. This property is useful when updating multiple keys on the same server.

However, **`MULTI/EXEC` cannot protect a decision made from a value read before `MULTI`**. If a client runs `GET stock:sku-42` and only then runs `MULTI`/`DECR`/`EXEC`, another client can still change inventory after `GET` and before `EXEC`. Putting `GET` between `MULTI` and `EXEC` also does not enable conditional branching in the application: `GET`'s reply at queue time is merely `QUEUED`; the actual value only arrives after `EXEC` finishes.

### No Relational-Database-Style Rollback

A commonly misunderstood trait: Redis **does not roll back previously succeeded commands** if a later command encounters an error at execution time.

~~~redis
SET demo:kind "hello"
MULTI
SET demo:a 1
LPUSH demo:kind x
SET demo:b 2
EXEC
~~~

`LPUSH demo:kind x` fails with `WRONGTYPE` because `demo:kind` is a String, not a List; yet `SET demo:a 1` and `SET demo:b 2` can still succeed. A Redis transaction guarantees **the group of commands is not interleaved during `EXEC`**, rather than providing full rollback like many SQL databases.

Distinguish two error phases:

| Phase | Example | Outcome |
|---|---|---|
| Error at queue time | Syntax error or wrong argument count before `EXEC` | Transaction is marked as errored; `EXEC` refuses to execute the group (modern Redis) |
| Error at execution time | `WRONGTYPE`, operation on an invalid value | The failing command returns an error; other commands in the group still execute |

Only use `MULTI/EXEC` when operations do not depend on the return value of a preceding command, or when conflict conditions are handled via `WATCH`.

## 8. `WATCH`: Conflict Detection and Retries

`WATCH` provides **optimistic locking**: it monitors one or more keys before starting `MULTI`. If a watched key is modified by another operation before `EXEC`, the transaction is aborted; the client receives a *nil/null* `EXEC` response and can retry from the beginning.

Conditional inventory-decrement flow:

~~~text
Loop until success or max retries reached:
    WATCH stock:sku-42
    current = GET stock:sku-42
    if current is invalid or current <= 0:
        UNWATCH
        return "out of stock"

    MULTI
    DECR stock:sku-42
    result = EXEC

    if result is nil:
        # conflict occurred between WATCH and EXEC
        # re-read data and retry
        continue loop
    else:
        return "order succeeded"
~~~

Suppose two clients both read stock as `1`:

1. Both A and B `WATCH` the key and read `1`.
2. A runs `MULTI`, `DECR`, `EXEC` and succeeds; stock becomes `0`.
3. B calls `EXEC`: Redis detects the key changed and **does not execute B's `DECR`**.
4. B re-reads `0` and finishes with an out-of-stock result.

Implementation notes:

- `WATCH`, `GET`, `MULTI`, and `EXEC` must run on **the same Redis connection**. When using a Java connection pool, do not let these steps scatter across different connections.
- `WATCH` only detects conflicts; it does not automatically re-run application logic. Cap retry counts, consider backoff under high contention, and re-verify business conditions after each conflict.
- A successful `EXEC` means the command group executed on the server; it does not mean every command in the group succeeded without runtime errors or that data is already durable on replicas/disk.
- A key can be updated, deleted, expired, or evicted during the watch window. Expiration changes can also cause `EXEC` to abort (since Redis 6.0.9).
- After `EXEC`, `DISCARD`, or `UNWATCH`, watch state is cleared accordingly; you must re-establish `WATCH` for the next retry attempt.

`WATCH` fits cases where business logic must read values to decide and contention is moderate. When a short condition needs fast handling, Lua is often cleaner because it avoids retry loops across multiple network round trips.

## 9. Lua Scripts: Check and Update in One Server Turn

Redis allows executing Lua scripts with `EVAL`; Redis operations inside a script execute as an atomic unit from the viewpoint of other clients on the same server. Thus, an application can read stock, compare it, and decrement it with no gap between check and write.

~~~redis
SET stock:sku-42 1

EVAL "
local available = tonumber(redis.call('GET', KEYS[1]) or '0')
if available <= 0 then
    return 0
end
return redis.call('DECR', KEYS[1])
" 1 stock:sku-42
~~~

In this example, the script returns `0` when out of stock and returns the new stock count when decremented. However, going from `1` down to `0` also returns `0`, so **the return value alone cannot distinguish those two cases**. Design an explicit return contract, for example:

~~~redis
SET stock:sku-42 1

EVAL "
local available = tonumber(redis.call('GET', KEYS[1]) or '0')
if available <= 0 then
    return {0, available}
end
local remaining = redis.call('DECR', KEYS[1])
return {1, remaining}
" 1 stock:sku-42
# {1, 0}: succeeded, 0 remaining
# {0, 0}: rejected, out of stock
~~~

`EVAL` snippets are formatted across lines for readability. When running with `redis-cli`, you can write the script on one line or save it to a `.lua` file and use `redis-cli --eval`.

`KEYS[1]` is a key name passed to the script, while `ARGV[...]` holds regular parameters. In Redis Cluster, scripts touching multiple keys must satisfy cluster partitioning/slot constraints.

**Lua limitations:**

- Long-running scripts or scanning overly large datasets can slow down other commands on the server. Keep logic short, bound operation counts, and avoid scanning large collections.
- Atomicity **does not mean rollback**. If a script performs a mutation and then hits a runtime error, earlier mutations are not automatically rolled back. Validate data types/conditions before write operations that might fail.
- Scripts do not turn operations across multiple Redis servers into a distributed transaction.
- Logic with side effects outside Redis (sending emails, HTTP calls, SQL updates) does not become atomic with a Redis script; coordination must be designed at the application level.

Redis Functions (if used) also encapsulate server-side execution logic; the same principles regarding runtime duration, single-server scope, and partitioning constraints still apply.

## 10. TTL: A Deceptively Small Multi-Command Example That Can Break

Suppose a rate limiter increments a counter and sets a TTL only when the key is newly created. The naive approach has a failure window:

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60
~~~

If the application crashes after `INCR` and before `EXPIRE`, the counter can remain forever without expiring. Calling `EXPIRE` after **every** increment extends the expiration on each request instead, changing the semantics of a "fixed window."

A script can combine the entire operation:

~~~redis
EVAL "
local isNew = redis.call('EXISTS', KEYS[1]) == 0
local count = redis.call('INCR', KEYS[1])
if isNew then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
" 1 rate:user:42 60
~~~

The script checks whether the key is absent, increments the counter, and assigns the TTL within the same execution. Checking `EXISTS` before `INCR` also avoids confusing "post-increment value equals 1" with "key was just created" (for example, if the key already existed with value `0`).

This example demonstrates **atomicity of updating together with TTL**; a complete rate limiter still needs to define window boundaries, allowed limits, behavior on key deletion/eviction, and responses when limits are exceeded.

## 11. Conditional Key Updates and the Distributed Lock Problem

A single `SET` command can check existence and set a TTL atomically:

~~~redis
SET lock:job:daily "request-7f3" NX PX 30000
~~~

- `NX`: write only if the key does not already exist.
- `PX 30000`: set a 30,000-millisecond TTL simultaneously with the write.
- Returns `OK` if the lock was acquired, or nil if the key already existed.

Do not blindly release the lock with `DEL lock:job:daily`. Client A could hold the lock past expiration; B then acquires a new lock; finally A accidentally deletes B's lock. You must compare the ownership token before deleting, in **a single atomic operation**:

~~~redis
EVAL "
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
" 1 lock:job:daily "request-7f3"
~~~

Tokens should be sufficiently collision-resistant and uniquely generated per lock acquisition. This mechanism is suitable for introducing locking on **a single Redis instance**; correctness in a distributed system also depends on TTL sizing, job duration, process pauses, failover, and fencing/protection on the target resource. A single Redis key must never be treated as an absolute guarantee that a job executes exactly once.

## 12. Other Boundaries That Must Be Separated from Atomicity

### 12.1. One Command Does Not Mean Data Is Durable

Redis typically acknowledges a command after executing it on the current server. Writing to RDB/AOF and replicating to replicas are separate mechanisms, depending on configuration and system state.

| Property | Question to Ask | Example |
|---|---|---|
| **Atomicity** | Can other clients see an intermediate state? | `INCR` increments a counter cleanly in one step |
| **Command-group isolation** | Can other commands interleave between commands in the group? | `MULTI/EXEC` prevents interleaving while `EXEC` runs |
| **Durability** | Does the write survive a crash/restart safely? | Depends on AOF/RDB and fsync policies |
| **Replication/failover** | Have replicas received the write and will a primary promotion retain it? | Redis replication is typically asynchronous |
| **Business invariants** | Does data always obey application rules? | `DECR` still allows negative inventory if checks are missing |

`WAIT` can wait for replicas to acknowledge receiving prior writes, yet it neither turns Redis into a strongly consistent consensus system nor guarantees every replica has durably fsynced to disk or cannot lose data during failover.

### 12.2. Redis Cluster Has No Transactions Across Arbitrary Shards

In Redis Cluster, keys are distributed across **hash slots**. Multi-key commands, `MULTI/EXEC`, and Lua scripts must obey slot/routing rules; typically related keys must share the same slot to operate on them atomically.

For example, two keys sharing a hash tag:

~~~text
stock:{sku-42}
reserved:{sku-42}
~~~

The `{sku-42}` part ensures both keys map to the same slot. This enables designing related operation groups on the same shard when Redis Cluster rules are met. It **does not** create atomic transactions across different shards, nor does it guarantee simultaneous commits with an external database.

### 12.3. Multiple Reads Are Not Necessarily a Snapshot

Suppose a report reads `GET total:orders` at 10:00:00 and then `GET total:revenue` at 10:00:01. Each `GET` is atomic, yet the two values may reflect different points in time. Similarly, a sequence of `SCAN` calls does not produce an immutable snapshot when keys are added or deleted during traversal.

If you need a consistent multi-key read on the same Redis server, consider an appropriate multi-key command, `MULTI/EXEC`, or Lua depending on semantics; define precisely what "consistent" means for the business requirement.

### 12.4. TTL and Eviction Can Change Data Between Commands

Between a `GET` and a `SET`, a key may expire or be evicted due to memory-limit policies (*eviction*). Important decisions should not rely on previously read data without revalidating at write time. This is another reason to prefer atomic conditional operations or `WATCH`.

## 13. Choosing the Right Tool for the Problem

| Problem | Preferred Solution | Conditions and Limitations |
|---|---|---|
| Increment counter, edit a field, add an element | Built-in commands (`INCR`, `HINCRBY`, `SADD`, …) | Concise, clear semantics, no client-side read-write cycle |
| Write cache entry and TTL together | `SET ... EX/PX` | Single key, single command |
| Run consecutive writes without branching on intermediate results | `MULTI/EXEC` | No interleaving during `EXEC`; no rollback on runtime errors |
| Read, check, then write under moderate contention | `WATCH` + `MULTI/EXEC` + retry | Same connection; must handle aborted transactions and limit retries |
| Short check-and-update needing a single execution turn | Lua `EVAL` or Redis Function | Logic runs on server; avoid long scripts; no rollback |
| Send many commands quickly without needing an atomic group | Pipelining | Reduces RTT, does not replace transactions |
| Coordinate multiple Redis shards or Redis with SQL/APIs | Application-level coordination/transaction design | Must handle conflicts, retries, idempotency, and compensation as needed |

A simple rule of thumb: **if Redis already has a single command expressing the entire mutation, use that command first**. Only when business logic requires conditions or multiple operations should you reach for additional mechanisms.

## 14. Verification Exercises

The examples below can be run on a local Redis instance using `redis-cli`. Use dedicated test keys to avoid affecting other data.

### Exercise A: Testing an Atomic Counter

Initialize:

~~~redis
SET lab:counter 0
~~~

Open two terminals and run `INCR lab:counter` many times concurrently in each (you can use a client script sending 100 commands). If A sends 100 commands and B sends 100 commands, after all complete:

~~~redis
GET lab:counter
# "200"
~~~

Explain why starting from the same initial value does not cause `INCR` commands to lose updates.

### Exercise B: Creating a Race Scenario with `WATCH`

Terminal A:

~~~redis
SET lab:stock 1
WATCH lab:stock
GET lab:stock
# "1"
~~~

Terminal B:

~~~redis
DECR lab:stock
# (integer) 0
~~~

Return to Terminal A:

~~~redis
MULTI
DECR lab:stock
EXEC
# (nil): transaction aborted because the key changed
GET lab:stock
# "0"
~~~

What to observe: `EXEC` was aborted because a mutation occurred after `WATCH`; therefore `lab:stock` did not drop to `-1`. In production systems, the application must handle the nil result and retry or terminate based on the new check.

### Exercise C: Comparing Two Ways of Setting TTL

~~~redis
SET lab:cache "value" EX 30
TTL lab:cache
# Remaining seconds, within 0..30 if not yet expired
~~~

Discuss: if split into `SET` then `EXPIRE` and the application loses connectivity between the two commands, what can happen? Why does a single `SET ... EX` eliminate this gap?

### Exercise D: Checking Runtime Errors Inside a Transaction

Run the `MULTI/EXEC` example from Section 7, then inspect:

~~~redis
GET demo:a
GET demo:b
TYPE demo:kind
~~~

Both `demo:a` and `demo:b` were created even though `LPUSH` errored. Use this to explain why you must never assume `EXEC` rolls back on error.

## 15. Takeaways for System Design

Atomic commands only prevent interleaving **inside a single Redis operation on one server**. Bugs usually appear at boundaries: between `GET` and `SET`, between writing a value and assigning a TTL, between checking stock and decrementing stock, between primary and replica, or between Redis and another system.

When evaluating a design, ask yourself:

1. **Where does the actual atomicity boundary lie?** One command, one `EXEC`, one Lua script, or just separate calls in Java?
2. **Can another client alter the data between reading and writing?** If so, you need conditional commands, `WATCH`, or Lua.
3. **If a command mid-group fails, is the resulting state still valid?** `MULTI/EXEC` and Lua do not provide automatic rollback.
4. **If the server crashes or fails over, what guarantees must hold?** Command atomicity differs from durability and replication.
5. **If data spans multiple shards or systems, where does coordination live?** Redis does not automatically guarantee a transaction across systems.

Understanding these boundaries accurately helps prevent lost updates, negative inventory, keys missing TTLs, and false consistency assumptions when building Java applications with Redis.
