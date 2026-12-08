# DISCARD and Canceling an Unexecuted Transaction in Redis

A program may begin building a Redis transaction, enqueue several commands, and then discover that a business condition is no longer valid: the user canceled the order, input validation failed, or the worker cannot continue processing. If the commands **have not yet been executed**, the application needs a way to drop all prepared work without accidentally writing data. In Redis, the command for this situation is **`DISCARD`**.

This lesson belongs to the **Transactions and Concurrency** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Examples apply to Strings, Hashes, counters, TTL, caching systems, and Java applications, while clarifying limits around Redis Cluster, replication, persistence, and error handling. The focus is not merely memorizing the `DISCARD` syntax, but understanding the **boundary of when cancellation is possible**, and the relationship among `MULTI`, `EXEC`, `WATCH`, and Redis connection lifecycles.

**Learning objectives:**

1. Accurately describe the Redis transaction lifecycle: `MULTI` → `QUEUED` → `EXEC` or `DISCARD`.
2. Use `DISCARD` to drop all pending commands **on the right connection**, and understand how it clears `WATCH` state.
3. Distinguish canceling before `EXEC` from rolling back after commands have executed.
4. Analyze queue-time errors, execution-time errors inside `EXEC`, and optimistic locking conflict scenarios.
5. Write safe cancellation flows in Java, covering connection pools, timeouts, and uncertain commit states.
6. Verify with `redis-cli` and design applications with consistent idempotency, retries, monitoring, and error handling.

## 1. Redis Transaction Mechanism: Queue First, Execute Later

Redis supports transactions via:

```text
MULTI
<command 1>
<command 2>
...
EXEC
```

After `MULTI`, normal valid commands are **placed into a transaction queue** instead of executing immediately. In interactive `redis-cli`, they typically receive a `QUEUED` reply. When the client sends `EXEC`, Redis executes the queued commands in order, without letting other clients' commands interleave during that execution on the primary.

Example:

```redis
MULTI
SET lab:txn:002:state ready
INCR lab:txn:002:counter
EXEC
```

Typical replies (within **one interactive connection**):

```text
OK
QUEUED
QUEUED
1) OK
2) (integer) 1
```

The `SET` and `INCR` commands only affect data **after `EXEC`**. `EXEC` returns each command's result; the order in the reply corresponds to the queued order. With different Redis clients, RESP2/RESP3 display formatting may vary, but the semantics are the same.

### 1.1. Distinguishing States at Each Point in Time

| Point in Time | State | Has Data Changed from Pending Commands? |
| --- | --- | --- |
| Before `MULTI` | Connection in normal mode | Normal commands run immediately |
| Right after `MULTI` | In transaction mode | Not yet, if no transaction commands have executed |
| After one or more `QUEUED` replies | Commands recorded in queue | **Not yet** |
| After a successful `DISCARD` | Queue dropped, exited transaction | **No changes from the queue** |
| After `EXEC` | Queue executed | Changes may have occurred |

**Important point:** `MULTI` does not automatically create an immutable snapshot for queued GET commands, nor does it hold locks on keys while the client prepares the transaction. Other clients **can still write data before `EXEC` begins**.

## 2. What Is DISCARD and Its Exact Syntax

Syntax:

```text
DISCARD
```

`DISCARD` takes no arguments. When the connection is in transaction mode after `MULTI`:

1. Redis **drops all queued commands** of that transaction.
2. The connection **exits transaction mode**, returning to normal command processing.
3. Redis **stops watching any `WATCH`ed keys** on that connection.
4. The command returns `OK` if cancellation succeeds.

**Not a rollback:** `DISCARD` only cancels **unexecuted commands in the queue of the currently open transaction**. It does not undo commands run **before `MULTI`**, does not undo a transaction that already ran `EXEC`, and does not reverse changes made by other clients.

### 2.1. Visualizing the Lifecycle

```mermaid
flowchart TD
    A["Connection in normal mode"] -->|"MULTI"| B["Open transaction"]
    B -->|"Valid command"| Q["QUEUED: not yet executed"]
    Q -->|"Next command"| Q
    Q -->|"DISCARD"| D["Drop entire queue; clear WATCH"]
    D --> N["Return to normal mode"]
    Q -->|"EXEC"| E["Attempt transaction execution"]
    E --> R["Transaction ended; data may have been written"]
    R -->|"DISCARD"| Err["Error: no MULTI to discard"]
```

In some situations, a transaction may be opened with `MULTI` and immediately closed with `DISCARD` with no commands queued; cancellation is still valid and returns the connection to normal state.

## 3. Minimal Example: Canceling Two Unexecuted Write Commands

**Prepare data outside the transaction** (can be sent via individual `redis-cli` commands):

```bash
redis-cli DEL lab:txn:002:balance lab:txn:002:status
redis-cli SET lab:txn:002:balance 100
redis-cli SET lab:txn:002:status initial
```

Then open **one interactive `redis-cli` session**:

```bash
redis-cli
```

In that same session, send sequentially:

```redis
MULTI
DECRBY lab:txn:002:balance 30
SET lab:txn:002:status changed
DISCARD
GET lab:txn:002:balance
GET lab:txn:002:status
```

Conceptual output:

```text
OK
QUEUED
QUEUED
OK
"100"
"initial"
```

The results prove:

- `DECRBY` never ran; the balance is still `100`.
- `SET` never ran; the status is still `initial`.
- `DISCARD` dropped **both** commands; no need to cancel each command individually.
- The two `GET` commands after `DISCARD` run **normally**, without returning `QUEUED`.

**Why must the same Redis CLI session be used?** `MULTI`/`DISCARD` is **per-connection** state, not stored as a globally named transaction. Running `redis-cli MULTI`, then launching a separate `redis-cli SET ...` process, and finally a separate `redis-cli DISCARD` creates different connections per process; the example would not form the same transaction.

### 3.1. Verifying with a Second Client

Open Terminal B while Terminal A has sent the two write commands and has **not** yet sent `DISCARD`:

```bash
redis-cli GET lab:txn:002:balance
redis-cli GET lab:txn:002:status
```

Terminal B still sees `100` and `initial` if nothing else intervened, because Terminal A's write commands are still **QUEUED**. Sending `DISCARD` in A also produces no visible data change from B.

## 4. DISCARD Does Not Partially Execute the Queue

Suppose a transaction contains multiple commands:

```redis
MULTI
HSET lab:txn:002:order status paid
INCR lab:txn:002:processed-count
SET lab:txn:002:cache invalid
DISCARD
```

None of the three queued commands are executed. `DISCARD` has **no** syntax to "drop the second command while keeping the first," nor does it allow selecting a subset of the queue.

If you want to modify a transaction before committing:

1. Cancel the entire transaction with `DISCARD`.
2. Re-check the new business conditions in the application.
3. If still valid, open a **new** `MULTI`, and re-queue the appropriate commands.

Avoid trying to build an "undo" using inverse commands like `INCR` after `DECR`, because an unexecuted transaction has **nothing to undo**. Once executed, inverse commands do not automatically restore prior data in all cases and can conflict with other clients.

## 5. How Does DISCARD Differ from EXEC, WATCH, and UNWATCH?

| Command | When Used | Primary Effect |
| --- | --- | --- |
| `MULTI` | Starts a transaction on a connection | Subsequent valid commands are queued |
| `EXEC` | After `MULTI` | Executes queued commands in order, then ends the transaction |
| **`DISCARD`** | After `MULTI`, before `EXEC` | Drops the queue, ends the transaction, clears WATCH |
| `WATCH key ...` | **Before** `MULTI` | Watches keys so `EXEC` can abort if a key changes |
| `UNWATCH` | When stopping key watching | Clears the watched key set without canceling a queued transaction |

A few rules:

- `DISCARD` **only makes sense while the connection is in `MULTI`**. If `MULTI` has not been called, Redis returns `ERR DISCARD without MULTI`.
- `EXEC` and `DISCARD` are **two mutually exclusive ending branches**; they cannot be called sequentially to "commit then cancel."
- `UNWATCH` does not replace `DISCARD` for dropping an open transaction queue.
- `WATCH` must be used **before `MULTI`**; do not use `WATCH` as a new condition among already `QUEUED` commands.
- Either `EXEC` or `DISCARD` clears the `WATCH` state of the corresponding transaction.

### 5.1. Clearing WATCH Before MULTI

Example on an interactive connection:

```redis
WATCH lab:txn:002:balance
GET lab:txn:002:balance
UNWATCH
```

If **`MULTI` has not been called**, the right way to stop `WATCH` monitoring is `UNWATCH`. Calling `DISCARD` in that situation will **not** succeed because no transaction is open.

### 5.2. Canceling Both the Transaction and WATCH

```redis
WATCH lab:txn:002:balance
MULTI
SET lab:txn:002:balance 200
DISCARD
```

After `DISCARD`, Redis no longer holds the `SET` queue and no longer has active WATCH state on the connection. If you open a new transaction right afterward without calling `WATCH` again, the new transaction is **not** protected by the previous WATCH.

## 6. WATCH and Optimistic Locking: When Is DISCARD Useful?

`WATCH` is Redis's **optimistic locking** mechanism: instead of locking keys and blocking all clients from writing, Redis tracks changes and checks at `EXEC`. If a watched key changes before `EXEC`, the transaction will **not run** and `EXEC` returns a **null reply** (per RESP/client conventions).

Example buying one remaining ticket:

```text
WATCH tickets:remaining
GET tickets:remaining           # read outside MULTI to decide
<application validates condition>
MULTI
DECR tickets:remaining
EXEC
```

If the business condition **is no longer true before starting/committing**, the application has two cases:

1. **Before `MULTI`:** call `UNWATCH` to clear the optimistic lock.
2. **Already in `MULTI` with queued commands:** call `DISCARD` to drop the queue **and clear WATCH**.

### 6.1. Two Terminals Demonstrating a WATCH Conflict

Setup:

```bash
redis-cli SET lab:txn:002:watched 10
```

**Terminal A**, inside one `redis-cli` session:

```redis
WATCH lab:txn:002:watched
GET lab:txn:002:watched
MULTI
SET lab:txn:002:watched 9
```

**Terminal B**, sent before A calls `EXEC`:

```bash
redis-cli SET lab:txn:002:watched 20
```

**Terminal A** continues:

```redis
EXEC
```

`EXEC` returns null because the watched key was modified. A's `SET ... 9` **is not executed**; the current value written by B is `20`, assuming no other operations. After `EXEC`, the transaction has ended; if A calls `DISCARD`, it receives an error like "without MULTI" rather than an extra cancellation.

**Distinction:** this is an **abort due to WATCH at `EXEC`**, not an explicit `DISCARD` by the client. Both paths result in "queued commands were not executed," but the outcome classification and retry decision differ.

### 6.2. Condition Already False from the Start

If A calls `WATCH` and reads `tickets:remaining = 0`, it is best **not to open MULTI**, call `UNWATCH`, and return "sold out." If logic already opened MULTI before detecting a failed constraint, `DISCARD` is the appropriate cancellation operation.

Do not use `WATCH` alone to replace database transactions or guarantee correctness across multiple systems. It only applies to watched Redis keys and **on a specific connection**.

## 7. Key Boundary: QUEUED Commands vs. Executed Commands

Consider two operation sequences:

**A. Cancel before EXEC:**

```redis
MULTI
SET lab:txn:002:flag active
DISCARD
```

Redis **does not write** `flag=active` from the queue.

**B. EXEC first, then cancel:**

```redis
MULTI
SET lab:txn:002:flag active
EXEC
DISCARD
```

`EXEC` already executed `SET`. The subsequent `DISCARD` returns an error because there is no `MULTI`; `flag` remains `active`.

### 7.1. Commands Before MULTI Are Not Undone

```redis
SET lab:txn:002:outside committed
MULTI
SET lab:txn:002:inside pending
DISCARD
GET lab:txn:002:outside
GET lab:txn:002:inside
```

Results:

- `outside` keeps the value `committed` because that `SET` ran **before `MULTI`**.
- `inside` does not have the new value from the canceled `SET`.

This matters if a Java application has already written logs, sent HTTP requests, charged money in another system, or updated a DB **before calling `DISCARD`**. `DISCARD` has no power to reverse effects outside Redis.

## 8. Errors During Queuing: Transactions Can Abort at EXEC

A common mistake is confusing **a `QUEUED` command** with **a command that is invalid immediately upon submission**.

After `MULTI`, Redis checks certain errors—such as syntax or argument count—as soon as the client sends the command. Example:

```redis
MULTI
SET lab:txn:002:good queued
SET lab:txn:002:missing-value
EXEC
```

The `SET` missing a value can return an argument-count error **immediately at queue time**, instead of `QUEUED`. In modern Redis, the transaction is flagged as errored and `EXEC` reports **`EXECABORT`**, executing none of the commands queued in that transaction.

### 8.1. Proactively Calling DISCARD on a Queue-Time Error

If the application detects a queue-time error response **before sending EXEC**, it can proactively cancel:

```redis
MULTI
SET lab:txn:002:good queued
SET lab:txn:002:missing-value
DISCARD
```

`DISCARD` cleans up the queue and transaction state without trying to `EXEC` a transaction already known to be invalid.

**Client note:** libraries may convert queue-time errors into exceptions. Some clients still hold the same connection in transaction state. Application code needs a clear cleanup path to avoid returning a connection still in `MULTI` to the pool.

### 8.2. Does Not Mean "Redis Partially Executed Before Erroring"

A queue-time error does not mean earlier `QUEUED` commands ran. They remain an unexecuted queue. `DISCARD` does not perform a rollback; it drops the queue and resets state.

## 9. Runtime Errors in EXEC: Why DISCARD Does Not Roll Back

A command can be **valid when queued** yet fail **only at execution time**, such as a List operation on a key currently holding a String. Redis transactions **do not have general SQL-style rollback** for these runtime errors.

Example:

```redis
MULTI
SET lab:txn:002:marker written
LPUSH lab:txn:002:marker item
EXEC
```

Conceptual output:

```text
OK
QUEUED
QUEUED
1) OK
2) (error) WRONGTYPE Operation against a key holding the wrong kind of value
```

`SET` succeeded and the key `marker` now holds the String value `written`. `LPUSH` failed because it requires a List. Redis **does not automatically delete `SET`'s change** when another command in `EXEC` fails.

After `EXEC` finishes:

- `DISCARD` **cannot** restore the pre-`EXEC` state.
- The application must inspect **each command's result** instead of treating an `EXEC` response as "all succeeded."
- To maintain complex business invariants, validate beforehand, use specialized Redis commands, Lua/Redis Functions, or appropriate DB/transaction designs rather than expecting rollback from `MULTI`.

| Error | When Does It Happen? | Typical Outcome | Can Proactively DISCARD Before EXEC? |
| --- | --- | --- | --- |
| Wrong argument count, invalid command name | When sent to queue | Immediate error; `EXECABORT` if EXEC still sent | **Yes**, while MULTI is still open |
| `WATCH` conflict | At `EXEC` | Null reply, queue not executed | Can cancel before EXEC, unnecessary after EXEC |
| `WRONGTYPE` on a valid command | When commands run in `EXEC` | Error in one reply element; other commands may have run | **No**, because EXEC already ran |
| Client disconnects after sending `EXEC` | Execution timing unclear | Outcome may be uncertain | Cannot treat DISCARD as rollback |

## 10. Queued GET Does Not Return Data for Client Decisions

Example:

```redis
MULTI
GET lab:txn:002:balance
SET lab:txn:002:balance 0
EXEC
```

The `GET` command in the transaction returns **`QUEUED` immediately when sent**. The actual value of `GET` only appears in the `EXEC` result array. Hence the application **cannot** use a queued `GET`'s result to compute the next `SET` value **on the client side inside the same MULTI**.

If you need "read value, compute, then decide whether to write":

- For pure increments/decrements, use atomic commands `INCR`/`DECR`/`HINCRBY` instead of splitting `GET` and `SET`.
- For version checks in Redis, use `WATCH` + read before `MULTI` + `EXEC`; on conflict, retry within a budget.
- For complex conditions that must check and write **on the server** in one shot, use Lua or an appropriate Redis Function, avoiding overly long scripts.
- Across multiple independent data systems, design transactions and idempotency tied to the respective source of truth.

### 10.1. Why Do WATCH and DISCARD Often Appear Together?

A pre-commit decision flow:

```text
WATCH inventory:sku42
stock = GET inventory:sku42
if stock <= 0:
    UNWATCH                  # not MULTI yet: only clear WATCH
    return OUT_OF_STOCK

MULTI
DECR inventory:sku42
HSET reservations:<id> status reserved
if applicationPreCommitCheckFails:
    DISCARD                  # already MULTI: drop queue and WATCH
    return CANCELED

reply = EXEC
if reply is null:
    return CONFLICT_RETRYABLE
return inspectReplies(reply)
```

This is **pseudocode**, not a directly runnable Redis script. It illustrates the boundary: the application must decide to cancel **before `EXEC`**, and `WATCH` protects against conflicts at commit. In Redis Cluster, keys participating in a multi-key transaction must share the same hash slot.

## 11. DISCARD Is Connection-Scoped, Not Transaction-Name-Scoped

Redis does not accept syntax such as:

```text
DISCARD transactionId
DISCARD order:42
```

`DISCARD` only affects **the open transaction on the exact connection sending the command**. Every other client has its own transaction state.

### 11.1. Two-Client Independent Example

**Client A:**

```redis
MULTI
SET lab:txn:002:a pending
```

**Client B:**

```redis
MULTI
SET lab:txn:002:b pending
DISCARD
```

If Client A proceeds with `EXEC`, A's `SET ... a` still executes. B's `DISCARD` **cannot cancel A's transaction**, even though both clients are connected to the same Redis server.

### 11.2. Impact on Connection Pooling

In Java, a pool can hand out multiple Redis connections. If an application calls:

```text
connection-1: MULTI
connection-1: SET key value  -> QUEUED
connection-2: DISCARD        -> ERR DISCARD without MULTI
```

The transaction on `connection-1` **is still open**. Therefore, library/application code must **pin the transaction to the same connection** or use an appropriate transaction/session API; never send steps through independent calls without connection-affinity guarantees.

Never let a connection still in `MULTI` state return to the pool: a later request could mysteriously receive `QUEUED`, or queue data into the wrong transaction. The client/driver must perform cleanup and evict broken connections if it cannot verify they returned to normal state.

## 12. When a Client Disconnects While a Transaction Is Open

Distinguish **before** and **after** sending `EXEC`:

### 12.1. Connection Closed Before EXEC

If the client ran `MULTI` and queued commands but **had not sent `EXEC`**, when the server sees the connection closed, the transaction state tied to that connection is discarded. Queued commands are not committed merely because the client disappeared.

```mermaid
sequenceDiagram
    participant A as Java client
    participant R as Redis primary
    A->>R: MULTI
    R-->>A: OK
    A->>R: SET k v
    R-->>A: QUEUED
    A-xR: Disconnect before EXEC
    Note over R: Discard transaction state on closed connection
    Note over R: SET k v did not run
```

However, applications should not treat **disconnecting** as the preferred cancellation mechanism. If the connection stays alive but times out at the client and is improperly returned to the pool, lingering state can cause further errors. Whenever possible, proactively call `DISCARD` and verify the reply.

### 12.2. Connection Lost During or After Sending EXEC

```mermaid
sequenceDiagram
    participant A as Java client
    participant R as Redis
    A->>R: MULTI
    A->>R: SET order:42 paid
    R-->>A: QUEUED
    A->>R: EXEC
    R->>R: May have executed transaction
    R-xA: Reply lost on network
    Note over A: Uncertain whether EXEC ran or not
```

If a timeout occurs after sending `EXEC`, the transaction **may already have committed** even though Java never received the reply. Do not send `DISCARD` on a new connection and conclude "it rolled back." In this situation, **reconcile** from a reliable state source and use idempotency/event IDs to reduce the risk of duplicate effects on retry.

### 12.3. Relationship to Timeouts and Retries

| Scenario | Appropriate Decision |
| --- | --- |
| Application detects error before `MULTI` | Do not open transaction |
| Commands are `QUEUED` and connection is healthy | `DISCARD`, verify `OK` |
| Connection closed before sending `EXEC` | Transaction unexecuted, clean up connection |
| `EXEC` sent but response uncertain | Mark outcome **UNKNOWN**, reconcile/idempotency |
| `EXEC` succeeded but one element has a runtime error | Do not roll back with DISCARD; handle each command result |

## 13. Spring Data Redis: Canceling on the Same RedisConnection

In Java, you can use Lettuce, Jedis, or Spring Data Redis. To make connection binding explicit, the following example uses `StringRedisTemplate` and `RedisCallback` operating directly on the **same `RedisConnection`** supplied to the callback.

```java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisTransactionDemo {
    private final StringRedisTemplate redis;

    public RedisTransactionDemo(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    public List<Object> commitOrCancel(boolean approved) {
        return redis.execute((RedisCallback<List<Object>>) connection -> {
            boolean multiStarted = false;
            boolean execAttempted = false;
            try {
                connection.multi();
                multiStarted = true;

                // While MULTI is open, commands are queued.
                connection.stringCommands().set(
                    utf8("lab:txn:002:java-state"), utf8("ready"));
                connection.stringCommands().incr(
                    utf8("lab:txn:002:java-count"));

                if (!approved) {
                    connection.discard();
                    multiStarted = false;
                    return null; // Canceled by application decision.
                }

                execAttempted = true;
                List<Object> replies = connection.exec();
                multiStarted = false;
                return replies;
            } catch (RuntimeException ex) {
                if (multiStarted) {
                    try {
                        // Best-effort cleanup only. If EXEC was already sent,
                        // DISCARD cannot be treated as a rollback.
                        connection.discard();
                    } catch (RuntimeException cleanupFailure) {
                        ex.addSuppressed(cleanupFailure);
                    }
                }
                if (execAttempted) {
                    // Outside this example: mark commit state UNKNOWN
                    // and reconcile; do not blindly retry.
                }
                throw ex;
            }
        });
    }
}
```

**Limitations of this illustrative snippet:**

- Returning `null` in the example **is a local convention to represent "canceled"**; in real systems, use an explicit enum or `TransactionOutcome` type to avoid confusing it with null from a `WATCH` abort or pipeline.
- `connection.stringCommands().set(...)` and `incr(...)` send commands over the connection; the queue-time return value is **not the final value**.
- After `connection.exec()`, you must inspect **the elements of `replies`** to detect runtime errors. Non-null `replies` does not mean every business step succeeded.
- If `EXEC` was already sent and the connection dropped, calling `discard()` in `catch` is only **best-effort cleanup** if the connection is still usable; **it does not prove rollback**.
- In production, use your client's dedicated transaction API, manage connection pooling/exceptions per version, and close/evict connections with indeterminate state instead of trying to reuse them.

### 13.1. SessionCallback and Connection Affinity

With `RedisTemplate`'s higher-level API, `SessionCallback` is commonly used to group `multi()`, queued commands, and `exec()` or `discard()` inside one connection session.

```java
// Structural pseudocode; replace with the exact generic API
// of your Spring Data Redis version.
redisTemplate.execute(sessionCallback(operations -> {
    operations.multi();
    try {
        operations.opsForValue().set("key1", "value1");
        if (!businessCheck()) {
            operations.discard();
            return Cancelled;
        }
        return inspectExec(operations.exec());
    } catch (Exception ex) {
        cleanupOpenTransactionIfPossible();
        throw ex;
    }
}));
```

This example is **pseudocode**, not copy-paste compilable Java: `sessionCallback`, `Cancelled`, `businessCheck`, `inspectExec`, and `cleanupOpenTransactionIfPossible` are components the application must implement.

**Do not misunderstand Spring `@Transactional`:** a JDBC or JPA transaction **does not automatically turn** Redis `MULTI`/`EXEC` and a SQL transaction into a distributed transaction with shared rollback. If operations touch both DB and Redis, design coordination using outbox, idempotency, compensation, or an appropriate consistency model.

## 14. Connection Protection and Cleanup Failures in Applications

A transaction may be opened, yet code encounters an exception **before `DISCARD` or `EXEC`**:

```text
MULTI
SET key1 value1  -> QUEUED
Java exception   -> method exits early
(no DISCARD, no EXEC)
```

If the connection is reused without being reset, subsequent commands can be queued unintentionally. Therefore the application must enforce a policy:

1. **Bind the transaction to a single connection/session** from start to finish.
2. On the cancel branch, send `DISCARD` and verify success.
3. On an error branch before `EXEC`, attempt cleanup with `DISCARD`; if the connection state cannot be confirmed, **evict the connection from the pool** per the client's mechanism.
4. On the branch where `EXEC` was already sent, handle uncertain outcomes separately from cleanup.
5. Never resend an important transaction without idempotency.
6. Record metrics for successful `EXEC`, proactive `DISCARD`, WATCH aborts, EXECABORTs, and runtime errors.

### 14.1. Avoid Holding MULTI Open Too Long

A transaction can remain in queue mode for a long time, but doing so is poor strategy:

- Redis retains state and queued commands on the connection, consuming resources.
- `WATCH` is more likely to conflict when a client waits too long before `EXEC`.
- Occupying the connection reduces pool capacity for other requests.
- Other clients still modify keys during the wait, so there is no exclusivity or snapshot.

Complete heavy computations, authorization checks, and payload preparation **before** opening `MULTI` whenever possible; then queue and finish quickly.

### 14.2. Do Not Use a Redis Transaction as a Multi-Minute Workflow

A business workflow such as order intake → payment → awaiting user confirmation → shipping typically spans minutes or hours. You cannot keep `MULTI` open across that entire span and expect `DISCARD` to cancel the entire workflow. Use a **state machine**, outbox, saga/compensation, and per-step idempotency; a Redis transaction only protects **a brief Redis update boundary**.

## 15. Redis Cluster, Lua, and Atomicity Scope

In Redis Cluster, multi-key commands/transactions must satisfy hash slot constraints per Cluster architecture. For applications queuing multi-key transactions, design key namespaces and test against the actual topology.

Example sharing a hash tag:

```text
order:{tenant42}:42:status
order:{tenant42}:42:version
order:{tenant42}:42:events
```

The `{tenant42}` hash tag places those keys on the same slot so compatible multi-key operations can be used. However, putting an entire tenant in one slot can create a **hot slot**; choose a practical tag scope like `{tenant42:order42}` when transactions only need to span a single order.

### 15.1. DISCARD Does Not Make a Multi-Slot Transaction Valid

If a transaction needs to update keys in two different slots, you cannot "solve" it by queuing and calling `DISCARD` on failure. Choose the appropriate architecture instead:

- Place keys that **genuinely need** transactions in the same slot.
- Split the process into independent transactions with business-level coordination.
- Move operations needing complex conditions to a primary DB/data source if Redis is not suitable.

### 15.2. Comparison with Lua and Redis Functions

Lua/Redis Functions allow checking conditions and modifying data **on the server** within supported constraints, useful when both condition checks and mutations across one or more keys are needed without moving read/modify/write to the client.

Lua example for a counter that only decrements if sufficient quantity exists:

```lua
-- KEYS[1] = product stock key
-- ARGV[1] = quantity to deduct (> 0)
local requested = tonumber(ARGV[1])
if not requested or requested <= 0 then
    return redis.error_reply('invalid quantity')
end

local current = tonumber(redis.call('GET', KEYS[1]) or '0')
if not current then
    return redis.error_reply('invalid stock value')
end

if current < requested then
    return 0 -- do not write because stock is insufficient
end

redis.call('DECRBY', KEYS[1], requested)
return 1
```

The script demonstrates **checking and writing in a single execution**. It has no `DISCARD` operation because it does not use a client-side `MULTI` queue; cancellation is expressed by **not issuing write commands when the condition is false**. Scripts must also be kept short, validate inputs, handle errors, and respect Redis Cluster constraints.

**Do not assume Lua is a full-rollback SQL transaction.** If a script has already executed write commands and then hits a runtime error, do not assume Redis restores prior changes.

## 16. Persistence, Replication, and the Meaning of "Successful Transaction"

Redis `MULTI`/`EXEC` guarantees that commands in a transaction run sequentially without other clients' commands interleaving on the primary. That **does not automatically equal** all guarantees:

- **Durability:** an `EXEC` reply does not by itself prove data has been fsynced to disk under every AOF/RDB configuration.
- **Replication:** replicas may lag behind the primary; replication lag and failover must be understood.
- **External atomicity:** SQL, HTTP, and message brokers do not automatically join a Redis transaction.
- **Exactly-once:** retrying after a lost reply can duplicate side effects if the application lacks idempotency.
- **All-or-nothing on runtime errors:** Redis can still leave changes from executed commands behind even if another command errors inside `EXEC`.

When canceling with `DISCARD` **before `EXEC`**, queued commands never ran, so there are **no changes from those commands** to persist or replicate. However, `DISCARD` has no effect on normal Redis commands sent before `MULTI` or on other clients' transactions.

Commands like `WAIT` or related synchronization mechanisms (where supported) can help observe/wait for replicas to reach a write point within certain limits, but **they do not automatically turn Redis into an absolutely durable synchronous commit system** and do not provide rollback after `EXEC`.

## 17. Monitoring and Diagnosing Transaction Issues

Distinguish the completion types:

| Event | Business Status | Useful Observability |
| --- | --- | --- |
| `DISCARD` due to validation failure | **CanceledBeforeCommit** | Log cancellation reason; do not count as a Redis error |
| `EXEC` fully succeeded | **Committed** (after inspecting replies) | Record event/trace and latency |
| `EXEC` null due to WATCH | **OptimisticConflict** | Count retries/conflicts; watch contention |
| `EXECABORT` due to queue-time error | **InvalidTransaction** | Log failing command/schema; typically do not retry unchanged |
| `EXEC` result mixes runtime errors | **PartiallyApplied** | Reconcile invariants and alert |
| Lost response after `EXEC` | **UnknownCommitOutcome** | Reconcile state and eventId |
| Unable to clean up connection | **UnsafeConnectionState** | Destroy/evict connection; review pool handling |

### 17.1. Do Not Log Sensitive Data

Do not log full passwords, tokens, session secrets, or personal data inside transaction command payloads. Log:

- Request ID / trace ID / business operation ID.
- Transaction type and number of queued commands.
- Decision: `DISCARD`, `EXEC`, WATCH abort, or runtime error.
- Latency and standardized error code.
- Key prefix or entity type if permitted by security policy; avoid logging full sensitive keys.

### 17.2. Diagnostics in a Lab Environment

```bash
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli INFO memory
```

`SLOWLOG` helps observe commands that executed slowly on the Redis side (above the configured threshold), but does not record all queued application steps or business cancellation intent. Metrics in the Java client remain necessary to track proactive `DISCARD` rates, `WATCH` contention, and uncertain commits.

## 18. Hands-On Lab: Pre-Commit Cancellation Scenarios

The examples below use the prefix `lab:txn:002:`. **Run only on a dedicated test Redis instance**; do not use `FLUSHDB`, `FLUSHALL`, or keys of a live application.

### Exercise A — Canceling a Transaction with SET and INCR

Prepare from the shell:

```bash
redis-cli DEL lab:txn:002:lab-counter lab:txn:002:lab-flag
redis-cli SET lab:txn:002:lab-counter 10
redis-cli SET lab:txn:002:lab-flag old
```

In one interactive `redis-cli` session:

```redis
MULTI
INCR lab:txn:002:lab-counter
SET lab:txn:002:lab-flag new
DISCARD
GET lab:txn:002:lab-counter
GET lab:txn:002:lab-flag
```

Expected: `DISCARD` replies `OK`, counter remains `10`, and flag remains `old`.

### Exercise B — DISCARD When MULTI Has No Commands

```redis
MULTI
DISCARD
GET lab:txn:002:lab-counter
```

Both `MULTI` and `DISCARD` return `OK`, and `GET` runs normally. Try issuing `DISCARD` one more time to observe the `ERR DISCARD without MULTI` error.

### Exercise C — WATCH Before MULTI, DISCARD Clears WATCH Too

```redis
WATCH lab:txn:002:lab-counter
MULTI
SET lab:txn:002:lab-counter 777
DISCARD
GET lab:txn:002:lab-counter
```

The value remains `10` if no other command wrote to the key. Then open a new `MULTI` and observe that the old WATCH is **gone**, so if optimistic locking is needed you must call `WATCH` again before the new transaction.

### Exercise D — Queue-Time Error vs. Runtime Error

**Argument-count error at queue time:**

```redis
MULTI
SET lab:txn:002:lab-flag pending
SET lab:txn:002:missing-value
EXEC
```

Expect `EXECABORT`, with `lab-flag` unchanged by the transaction commands.

**Runtime error after EXEC:**

```redis
MULTI
SET lab:txn:002:runtime-flag saved
LPUSH lab:txn:002:runtime-flag x
EXEC
GET lab:txn:002:runtime-flag
```

Expect: `SET` runs; `LPUSH` returns `WRONGTYPE`; `GET` after `EXEC` reads `saved`. Try `DISCARD` afterward and explain why it cannot undo.

### Exercise E — Two Terminals and Optimistic Conflict

Setup:

```bash
redis-cli SET lab:txn:002:stock 1
```

Terminal A (same session):

```redis
WATCH lab:txn:002:stock
GET lab:txn:002:stock
MULTI
DECR lab:txn:002:stock
```

Terminal B:

```bash
redis-cli SET lab:txn:002:stock 0
```

Terminal A:

```redis
EXEC
```

`EXEC` returns null due to a WATCH conflict; it does not decrement to `-1`. This is an **abort at EXEC**, not an explicit `DISCARD`. Explain how the application should retry/re-read if it wants to continue processing.

### Exercise F — DISCARD Does Not Affect Data Outside the Transaction

In one session:

```redis
SET lab:txn:002:outside already-written
MULTI
SET lab:txn:002:inside still-pending
DISCARD
GET lab:txn:002:outside
GET lab:txn:002:inside
```

Conclusion: the key outside the transaction keeps its value, while the key only queued inside the transaction was never written.

### Exercise G — Designing a Safe Java Application Flow

For an "order placement" API, model:

1. Receive order creation command, validate and check inputs **before MULTI**.
2. Modify two Redis keys inside a single transaction.
3. If `preCommitApproved=false`, call `DISCARD` on the **same connection**.
4. If `EXEC` was sent but timed out, record outcome `UNKNOWN`, check status by `operationId`, and do not blindly retry.
5. If Redis reports a runtime error in the EXEC array, inspect which commands ran and propose a reconciliation path.

Design an interface returning `CANCELED`, `COMMITTED`, `CONFLICT`, `FAILED`, `UNKNOWN` instead of using a single boolean for all states.

## 19. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| "DISCARD undoes all previous Redis commands." | Only drops **QUEUED** commands of the currently open transaction |
| "MULTI starts writing data immediately." | After MULTI, commands normally return `QUEUED` |
| "DISCARD erases a transaction after EXEC." | After EXEC there is no open transaction left to DISCARD |
| "DISCARD doesn't need the same connection as MULTI." | Transaction state is bound to the **connection** |
| "UNWATCH and DISCARD are the same." | UNWATCH only clears watches; DISCARD also cancels a queued transaction |
| "WATCH can be called after MULTI right before EXEC." | WATCH must be set **before MULTI** |
| "EXEC null from WATCH means commands ran then rolled back." | Queued commands **were never executed** |
| "A command missing arguments gets QUEUED as normal." | It can error immediately at queue time, causing EXECABORT |
| "WRONGTYPE in EXEC makes Redis roll back prior commands." | Other commands may have executed and kept their changes |
| "GET inside MULTI returns data immediately for Java to compute." | GET returns QUEUED; the value appears after EXEC |
| "Disconnect after sending EXEC means transaction canceled." | Outcome may be **UNKNOWN** |
| "Client A's DISCARD cancels Client B's MULTI." | Each connection has independent state |
| "@Transactional JDBC rolls back Redis simultaneously." | Does not automatically create a distributed transaction |
| "Waiting longer between MULTI and EXEC is safer." | Increases contention and connection pressure |
| "MULTI/EXEC is a SQL transaction with runtime rollback." | No general rollback for errors during EXEC |
| "Successful EXEC means all replicas have fsynced." | Durability/replication is a separate concern |
| "Inverse commands are needed to undo after DISCARD." | Before EXEC, queued commands wrote nothing to undo |

## 20. Self-Check Questions and Design Scenarios

1. What do `MULTI`, `EXEC`, and `DISCARD` do? Clearly state the differences among queue, commit, and cancel.
2. What does `SET k v` returning `QUEUED` tell you about the state of key `k` at that moment?
3. If `MULTI; INCR k; DISCARD`, does `k` change? What if `INCR` occurred before `MULTI`?
4. Why can't you run `redis-cli MULTI` and `redis-cli DISCARD` in two separate processes to cancel the same transaction?
5. What reply do you get if you call `DISCARD` when no transaction is open?
6. When `WATCH` is set before `MULTI` and a condition fails **before MULTI**, should you use `UNWATCH` or `DISCARD`?
7. When `WATCH` was set and the transaction entered `MULTI`/queued commands, how does `DISCARD` affect the watched keys?
8. Client B writes to Client A's watched key before A calls `EXEC`. What does A receive, and why is `DISCARD` not needed afterward?
9. How does a command with the wrong argument count at queue time differ from a valid command returning `WRONGTYPE` during `EXEC`?
10. If `EXEC` has three commands and the second fails at runtime, can you assume the other two were rolled back?
11. Why can't a `GET` inside `MULTI` help the client compute the next `SET` value before `EXEC`?
12. A Java worker uses a connection pool. What is the risk if `MULTI` runs on connection A and `DISCARD` is sent on connection B?
13. An application just sent `EXEC` and lost the network. When can the transaction be considered canceled, and when must the outcome be marked UNKNOWN?
14. Can `DISCARD` stop an HTTP request already sent earlier or a SQL transaction already committed?
15. Why are idempotency/operation IDs needed when retrying after network errors?
16. A Redis Cluster transaction needs two keys in different slots. How would you redesign the keys/tags or workflow?
17. For inventory reservation, compare `WATCH` + `MULTI`/`EXEC` with an atomic check-and-deduct Lua script.
18. A connection throws an exception after `MULTI` before `EXEC`. What is the proper cleanup and pool-management procedure?
19. Draw a state diagram containing `OPEN/QUEUED/CANCELED/COMMITTED/CONFLICT/UNKNOWN`, indicating clearly when `DISCARD` is still meaningful.
20. Design metrics distinguishing proactive cancellations, optimistic conflicts, EXECABORTs, runtime errors, and uncertain commits.

**Key takeaway:** `DISCARD` is the command that **cancels all `QUEUED` commands in an unexecuted Redis transaction**, while ending `MULTI` mode and clearing `WATCH` state on that connection. It is **not a rollback** for already executed commands, committed transactions, or effects outside Redis. In Java, you must ensure single-connection/session affinity, clean up on errors, and never return a connection with unknown state to the pool. If `EXEC` was sent and the reply lost, reconcile and enforce idempotency; if `EXEC` has runtime errors, handle each result individually. Use `WATCH`, atomic commands, Lua, or other business transaction models when complex check-and-write behavior is required.
