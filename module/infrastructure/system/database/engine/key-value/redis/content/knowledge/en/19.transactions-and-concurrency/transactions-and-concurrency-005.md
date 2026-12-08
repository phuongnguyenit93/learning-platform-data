# WATCH, UNWATCH, and Optimistic Concurrency Control in Redis

> **Chapter:** Transactions and Concurrency  
> **Scope:** Redis `WATCH`, `UNWATCH`, and optimistic concurrency control (OCC) alongside `MULTI`/`EXEC`/`DISCARD`; handling race conditions, conflicts, retries, timeouts, Redis Cluster, and Java Jedis.  
> **Context:** Module `DATABASE_ENGINE_KEY_VALUE_REDIS` examines Redis as a key-value system, from Strings, Hashes, Sets, Sorted Sets, and Streams to TTL, persistence, replication, clustering, and Java integration. This lesson focuses on **conditions for executing a group of commands safely when multiple clients modify data concurrently**.

Two requests arrive simultaneously and both read remaining inventory as 5. Both conclude "in stock" and write the new quantity as 2 after ordering 3 items. Without concurrency control, one update can **overwrite** the other; the system reports both orders succeeded, yet inventory only dropped by 3 instead of 6. This is an example of a **lost update**.

Redis executes each single command atomically, yet **a multi-command sequence from a client** such as `GET` → check condition → `SET` does not automatically become an atomic operation. `WATCH` provides a form of **optimistic locking**: the client watches one or more keys, reads data, and prepares changes; when calling `EXEC`, Redis executes the transaction only if **none of the watched keys changed** during the wait. If there is a conflict, Redis **aborts the entire transaction before executing any queued commands**; the application must re-read and decide whether to retry or report conflict.

`UNWATCH` **stops watching keys** when a transaction is no longer needed. It does not delete keys, does not release someone else's lock, and is not a command to undo executed writes.

After this lesson, you can:

- Distinguish an atomic command, a Redis transaction, and optimistic check-and-set (CAS).
- Write the exact sequence `WATCH → read → check → MULTI → queue writes → EXEC`.
- Understand when `EXEC` returns normal results versus null on conflict.
- Use `UNWATCH` when exiting an execution branch, avoiding stale WATCH state on reused connections.
- Analyze conflicts caused by other clients, the current client itself, key expiration/eviction, and Redis Cluster.
- Design bounded retries, backoff/jitter, and idempotency for client timeouts.
- Decide when to use `WATCH`, built-in atomic commands, Lua/Redis Functions, or source-database transactions.
- Write connection-safe Java Jedis code for transactions, error handling, and monitoring.
- Practice with two competing connections and verify correctness yourself.

## 1. The Problem: Single Redis Commands Are Atomic, Multi-Command Sequences Can Race

Suppose String `stock:sku17` stores remaining quantity:

```redis
SET lab:tx:005:stock 5
GET lab:tx:005:stock
```

A Java application wants to reserve 3 units:

```text
current = GET stock
if current >= 3:
    SET stock (current - 3)
    return SUCCESS
else:
    return OUT_OF_STOCK
```

This is a **read–check–write** operation. Even though `GET` and `SET` individually are processed atomically by Redis, they do not guarantee atomicity **when combined into a single business decision**.

### 1.1. Incorrect Execution Schedule with Two Clients

```text
Initial stock = 5

Client A                          Client B
--------                          --------
GET stock -> 5
                                  GET stock -> 5
check 5 >= 3 -> true
                                  check 5 >= 3 -> true
SET stock 2
                                  SET stock 2
return SUCCESS                    return SUCCESS

Final stock = 2, yet both reported reserving 3 items successfully!
```

Another case is two clients incrementing a counter using `GET` then `SET`. If both read 10 and write 11, one increment is lost.

### 1.2. Why Not Just Use MULTI/EXEC?

`MULTI`/`EXEC` runs **commands already placed in the transaction** in order, without allowing other clients' commands to interleave during `EXEC`. However, if the decision was computed from data read **before MULTI**, Redis needs to know whether those read values are still valid.

Unsafe example:

```redis
GET lab:tx:005:stock
MULTI
SET lab:tx:005:stock 2
EXEC
```

Another client can still modify stock between `GET` and `MULTI`, and `SET 2` inside the transaction will overwrite the new value. `WATCH` is the mechanism that adds a **key version/state precondition** to `EXEC`.

## 2. What Is Optimistic Concurrency Control (OCC)?

**Optimistic concurrency control** assumes conflicts happen infrequently. Instead of holding an exclusive lock throughout client processing, the system:

1. Marks the keys to monitor.
2. Reads current state.
3. Computes desired changes.
4. Requests a conditional write.
5. If any watched key changed, rejects the commit and lets the client retry using fresh data.

Redis provides the typical sequence:

```redis
WATCH key
GET key
MULTI
SET key newValue
EXEC
```

`EXEC` is the **point of conflict verification and transaction execution**, not `MULTI`. Commands between `MULTI` and `EXEC` are **queued** on the connection and return `QUEUED`, without modifying data when sent.

### 2.1. WATCH Monitors a Key, Not a Returned Value

`WATCH key` sets change-tracking state on the **current connection**. Redis does not ask the client to pass an expected value into `WATCH`; reading values and deciding what to compute remain the application's job.

`WATCH` can monitor:

- A String used as stock or a counter.
- A Hash used for order state.
- A Set containing members, or a Sorted Set containing scores.
- A non-existent key (creating the key can trigger a conflict).
- Multiple keys simultaneously if the transaction requires a multi-source condition.

Redis detects modifications to **the watched key**, not merely one Hash field that was read. If another client modifies a different field in the same Hash, a transaction watching that Hash can still be aborted even though the field of interest did not change.

### 2.2. WATCH Is Not a Mutex

`WATCH` **does not forbid** Client B from modifying a key A is watching. B can still execute `SET`, `HSET`, `INCR`, `DEL`, etc. normally. When A calls `EXEC`, Redis checks whether the watched keys are still intact.

Advantage: no need to hold distributed locks and no worry about "forgetting to unlock" after a crash. Disadvantage: under heavy contention, clients repeatedly re-read and retry, increasing RTT and cost.

## 3. Syntax of WATCH, UNWATCH, MULTI, EXEC, and DISCARD

| Command | Syntax | Role |
| --- | --- | --- |
| `WATCH` | `WATCH key [key ...]` | Monitor changes to one or more keys before a transaction |
| `UNWATCH` | `UNWATCH` | Clear all watched keys on the current connection |
| `MULTI` | `MULTI` | Begin transaction command queue |
| `EXEC` | `EXEC` | Verify WATCH and execute queued commands if valid |
| `DISCARD` | `DISCARD` | Drop unexecuted transaction queue and end transaction |

### 3.1. Order to Remember

```text
WATCH <keys affecting the condition>
    |
    v
GET/HGET/... read current state
    |
    +-- Condition not met --> UNWATCH --> stop
    |
    v
Compute new values / command sequence
    |
    v
MULTI
    |
    +-- SET/HSET/DECRBY/... -> QUEUED
    |
    v
EXEC
    |
    +-- Transaction result: execution-level success
    |
    +-- Null: watched key changed -> discard transaction and re-read
```

**WATCH must occur before reading** the data to protect. If you read first and WATCH afterward, another client could modify the key right in the gap between the two steps, leaving the stale read unprotected.

### 3.2. Calling WATCH Multiple Times

`WATCH` can be called multiple times on the same connection:

```redis
WATCH lab:tx:005:stock
WATCH lab:tx:005:reserved
```

The effect is equivalent to watching both keys, though each command begins tracking its key at the moment called. For multi-key logic, WATCH **all relevant keys before reading** any of them to avoid building a combined snapshot from inconsistent points in time.

### 3.3. WATCH Is Not Used Inside MULTI

Do not queue `WATCH` between `MULTI` and `EXEC` expecting it to check previously read values. Redis only supports using WATCH properly before a transaction; misplacing it does not yield the intended optimistic locking.

Similarly, calling `GET` inside `MULTI` only returns `QUEUED` at submission time, providing no value for Java to use as a condition for later commands in the same transaction. To evaluate conditions **on the server in one atomic operation**, consider Lua scripts / Redis Functions covered later.

## 4. Single-Threaded Example: Incrementing a String with WATCH

To understand OCC, we intentionally build an increment manually, even though Redis already has `INCR`.

Initialize on test Redis:

```redis
SET lab:tx:005:counter 10
```

Run on **one connection**:

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
EXEC
GET lab:tx:005:counter
```

If nobody modified the key between WATCH and EXEC:

- `WATCH` returns `OK`.
- `GET` returns `"10"`.
- `MULTI` returns `OK`.
- `SET` inside the transaction returns `QUEUED`.
- `EXEC` returns an array containing `OK` for `SET`.
- Final `GET` returns `"11"`.

**Do not hardcode 11 in real code:** the new value must be calculated from the `GET` result of **the current attempt**. On retry, you must WATCH and GET again from the start.

### 4.1. Simpler Alternative: INCR

For increments without complex conditions:

```redis
INCR lab:tx:005:counter
```

`INCR` is already an atomic command and is generally superior to `WATCH + GET + MULTI + SET + EXEC`. Using WATCH is appropriate not because Redis cannot increment a counter, but because the application needs a **conditional read–modify–write** not fully expressed by a single built-in command.

Cases like "only increment quota if total has not reached limit" or "transition from DRAFT to PAID when both version and constraints hold" are better suited to OCC analysis.

## 5. Two-Client Experiment: WATCH Detects a Lost Update

On test Redis, open **two `redis-cli` windows** connected to the same Redis instance. Setup:

```redis
SET lab:tx:005:counter 10
```

**Terminal A** (stop before EXEC):

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
```

After A receives `QUEUED`, **Terminal B** runs:

```redis
INCR lab:tx:005:counter
GET lab:tx:005:counter
```

Terminal B increments from 10 to 11. Return to **Terminal A**:

```redis
EXEC
GET lab:tx:005:counter
```

Expected:

- A's `EXEC` returns a **null reply**/`(nil)` depending on RESP and redis-cli, not the `SET` result array.
- A's `SET ... 11` **is not executed**.
- The final value remains `11`, from B's `INCR`.
- To apply A's intended update, A must **WATCH and GET again starting from 11**, compute 12, and execute a new transaction.

### 5.1. Two-Client Timeline

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: WATCH counter
    A->>R: GET counter
    R-->>A: 10
    A->>R: MULTI; SET counter 11
    R-->>A: QUEUED
    B->>R: INCR counter
    R-->>B: 11
    A->>R: EXEC
    R-->>A: Null, transaction aborted
    Note over R: Final value is 11, B's change is not overwritten
```

**Conflicts are not infrastructure failures:** Redis did its job protecting the condition. Applications should classify this as `CONFLICT/RETRYABLE`, separate from `WRONGTYPE`, command errors, timeouts, or connection drops.

## 6. What Does EXEC Returning Null Mean?

This is easily misinterpreted in code.

| `EXEC` Reply | Meaning |
| --- | --- |
| Array containing results of queued commands | WATCH detected no conflict; commands entered execution phase |
| Null array in RESP2 / null in RESP3 | One or more watched keys were modified before EXEC; **queued commands were not executed** |
| Command error before EXEC (at queue time) | Transaction may be marked invalid, `EXEC` refuses execution |
| Array containing a runtime error for one command | Transaction **was executed**; one failing command does not roll back others |
| Client timeout / connection reset when sending EXEC | May be **uncertain** whether EXEC ran; do not automatically assume canceled |

### 6.1. Null Is Not an Empty Success Array

When `EXEC` aborts due to WATCH, Redis returns null to indicate **no commands in the transaction were executed**. This is normal behavior on conflict.

Do not write:

```text
if (execResult == null) {
    return success; // WRONG: transaction was not applied
}
```

Better:

```text
if (execResult == null) {
    retryFromWatchAndRead(); // or return CONFLICT when retries exhausted
}
```

For empty transactions or other replies, follow the driver's contract. In common Java Jedis usage, `Transaction.exec()` returns `List<Object>` and returns `null` when a watched transaction aborts due to conflict.

### 6.2. Redis Transactions Do Not Roll Back Runtime Errors

Example:

```redis
SET lab:tx:005:wrongtype text
MULTI
INCR lab:tx:005:wrongtype
SET lab:tx:005:marker done
EXEC
GET lab:tx:005:marker
```

`INCR` on a non-integer String raises a runtime error; the subsequent `SET marker done` can still execute in the same transaction. Redis does not provide rollback like a full SQL database.

**Must distinguish:**
- WATCH conflict: **no queued commands run**.
- Syntax/queue error aborting transaction before EXEC: **not executed**.
- Runtime error on one command after EXEC begins: other commands **can still run**, no rollback.

Therefore, when `EXEC` returns an array, **inspect each reply element** if commands can fail at runtime, rather than treating non-null array as meaning every step succeeded.

## 7. What Changes Trigger a WATCH Conflict?

Redis tracks key modifications rather than comparing final text values using client-defined rules.

### 7.1. Another Client Writes Data

Simple example:

```redis
WATCH lab:tx:005:key
```

If another client subsequently runs `SET key ...`, `INCR key`, `DEL key`, `HSET`, or modifies that key's structure, the later `EXEC` can be aborted.

**Modifying and then restoring the old value does not clear the conflict flag.** WATCH checks whether the key was modified during the observation window, not merely "does the final value equal the initial value?"

### 7.2. A WATCHing Client Modifying Its Own Key Can Also Cause an Abort

```redis
SET lab:tx:005:self 10
WATCH lab:tx:005:self
SET lab:tx:005:self 11
MULTI
SET lab:tx:005:self 12
EXEC
```

`SET self 11` ran **outside MULTI** after WATCH; this same connection modified the watched key, so `EXEC` aborts. This is a common bug if a service shares one connection for read/prep steps and out-of-transaction writes.

Conversely, commands **queued inside MULTI** do not cause a self-conflict with that transaction because they only execute after the condition check at EXEC.

### 7.3. Key Expiry and Eviction

Watch can also abort if Redis modifies a watched key via:

- **Expiration**: a watched key's TTL expires.
- **Eviction**: Redis evicts the key due to memory policy.
- Data mutations performed by other commands/logic.

According to Redis documentation, **from Redis 6.0.9** onward, a key expiring during WATCH can cause `EXEC` to abort. Prior to Redis 6.0.9, expired watched keys behaved differently; do not ignore version differences if maintaining older deployments.

### 7.4. WATCHing a Non-Existent Key Is Still Useful

```redis
DEL lab:tx:005:initially-absent
WATCH lab:tx:005:initially-absent
EXISTS lab:tx:005:initially-absent
```

If absent initially, the application can plan to create the key. If another client creates the key before `EXEC`, WATCH can abort creation by the first application.

However, when the problem is simply "create key only if it does not exist," **`SET key value NX`** already expresses that atomic condition in a single command, usually simpler and more efficient than WATCH.

## 8. UNWATCH: Proactively Stopping Watching When No Commit Is Needed

Syntax:

```redis
UNWATCH
```

`UNWATCH` **takes no key names**; it clears **all watched keys** on the current connection. This is useful when, after reading, the application decides not to proceed with a transaction.

Example:

```redis
WATCH lab:tx:005:stock
GET lab:tx:005:stock
UNWATCH
```

If stock is insufficient, the worker should `UNWATCH` and return `OUT_OF_STOCK` instead of leaving WATCH state active on the connection.

### 8.1. When Does UNWATCH Happen Automatically?

| Event | Do Watched Keys Remain? |
| --- | --- |
| `UNWATCH` | No; clears all watches |
| `EXEC` succeeds | No; Redis automatically unwatches |
| `EXEC` aborts via WATCH | No; Redis also automatically unwatches |
| `DISCARD` | No; ends transaction and unwatches |
| Connection closes | No; connection-bound watches are gone |
| Normal `GET` | Yes; read commands do not clear watches |
| Calling `WATCH` on more keys | Yes; expands watch scope |

**You do not need `UNWATCH` after every `EXEC`**, but you must clean up when you called WATCH and then exited **without calling EXEC or DISCARD**.

### 8.2. UNWATCH Does Not Replace DISCARD

If you already entered `MULTI` and queued commands but decide not to run them, use `DISCARD`:

```redis
MULTI
SET lab:tx:005:discard-demo should-not-exist
DISCARD
EXISTS lab:tx:005:discard-demo
```

The result is `EXISTS = 0` if the key did not previously exist. Calling `UNWATCH` alone is not how to "cancel an already-started transaction queue": that is `DISCARD`'s job.

### 8.3. Connection Pools and WATCH State

Redis WATCH state is **per-connection**, not per HTTP request or logical Java thread. If an application borrows a Jedis connection, calls WATCH, and returns the connection to the pool without cleanup, another request reusing that connection can be affected by leftover state depending on client/pool handling.

**Safety rule:** the entire `WATCH → read → MULTI → EXEC/UNWATCH/DISCARD` sequence must run on **the same dedicated borrowed connection**, with explicit cleanup branches. Never send WATCH through one Jedis instance and EXEC through another.

## 9. Business Example: Placing an Order When Inventory Is Sufficient

Suppose we need to reserve `quantity=3` if `stock >= 3`. Upon success, decrement `available` and increment `reserved` in the same transaction.

Initialization:

```redis
SET lab:tx:005:stock 5
SET lab:tx:005:reserved 0
```

**Execution steps for one request (value 5 was read in this attempt):**

```redis
WATCH lab:tx:005:stock
GET lab:tx:005:stock
MULTI
DECRBY lab:tx:005:stock 3
INCRBY lab:tx:005:reserved 3
EXEC
```

If nobody modified `stock` before EXEC:

```text
stock:    5 -> 2
reserved: 0 -> 3
```

If another client reduced `stock` to 2 before EXEC, this request's transaction aborts via WATCH and **does not** decrement further into negative values.

### 9.1. Why Read and Check Before MULTI?

Consider the wrong approach:

```redis
MULTI
DECRBY lab:tx:005:stock 3
EXEC
```

`DECRBY` is atomic, yet it **does not check whether stock is sufficient**. With `stock=2`, it can return `-1` and inventory becomes negative. WATCH does not replace the application-side `current >= quantity` check.

A correct processing loop:

```text
WATCH stock
current = GET stock
if current is invalid:
    UNWATCH; fail with DATA_ERROR
if current < quantity:
    UNWATCH; return OUT_OF_STOCK
MULTI
DECRBY stock quantity
INCRBY reserved quantity
replies = EXEC
if replies == null:
    retry from WATCH
else:
    verify command results and report success
```

### 9.2. Which Keys Should Be WATCHed?

If the condition is solely `stock >= quantity` and `reserved` is updated via atomic `INCRBY`, watching `stock` may suffice to protect the stock condition in this example. However, if business rules also check a **reserved cap** or **price-table version** in other keys, all keys influencing the decision must be WATCHed before reading:

```redis
WATCH lab:tx:005:stock lab:tx:005:reserved lab:tx:005:price-version
```

If an important key is omitted, the transaction can still EXEC successfully on **an outdated assumption** because Redis does not track keys you did not WATCH.

### 9.3. Do Not Forget Order Idempotency

WATCH protects against concurrency **when the same key is modified**, yet does not automatically stop an HTTP request from being resent after the previous attempt already succeeded. If the client loses the reply after EXEC, retrying from scratch can **deduct inventory a second time**.

An ordering system needs an idempotency key—such as `reservation:<orderId>`—and a durable state source. If the Redis transaction itself should check and record the marker, the idempotency key must also be inside the WATCH set, read and written atomically alongside the reservation step; updating order state in another database still requires an outbox/transaction or reconciliation mechanism.

## 10. Redis Cluster: All Involved Keys Must Share the Same Hash Slot

In standard Redis Cluster, multi-key commands inside a transaction and `WATCH` are bound by hash slot constraints. Each Redis key belongs to one of **16,384 slots**; sharing a common prefix does not guarantee sharing a slot.

Example not guaranteed valid on a cluster:

```text
stock:sku17
reserved:sku17
reservation:order1001
```

Hash-tag design for a business scope requiring atomic transactions:

```text
stock:{sku17}
reserved:{sku17}
reservation:{sku17}:order1001
```

Keys with the same `{sku17}` substring inside braces map to the same slot, enabling WATCH and MULTI/EXEC on the same shard as required.

### 10.1. Hash Tag Trade-Offs

Putting all products under `{inventory}` concentrates them into **one slot**, even if the cluster has many nodes. This can turn a popular checkout flow into a hot slot / hot node.

Shard by SKU, tenant, or the domain unit needing atomicity; if a single order must deduct **multiple SKUs across different slots**, `WATCH + MULTI/EXEC` **does not create a cluster-wide transaction**. You must design a saga with per-item reservations and compensation, or use an appropriate transactional system such as the source database.

### 10.2. Slot Migration and Failover During WATCH

Redis Cluster can reshard or fail over. If the client encounters `MOVED`/`ASK`, connection reset, or timeout between WATCH and EXEC, do not automatically resume the transaction on a new node while keeping data read from the old node. Cancel the current attempt, obtain a connection to the right node, and re-read. If **it is uncertain whether EXEC was sent or executed**, do not treat it merely as a WATCH conflict; check business/idempotency state.

## 11. Bounded Retries: OCC Is Not an Infinite Loop

When `EXEC` aborts due to WATCH, the usual response is to **retry from the beginning**. Never write:

```text
while true:
    WATCH; GET; MULTI; SET; EXEC
```

because under high contention, workers can loop endlessly, saturating CPU, network, and connection pools and causing cascading congestion.

### 11.1. A Sensible Retry Policy

An illustrative policy:

1. Maximum **5 attempts** per request.
2. Each attempt borrows a connection and properly terminates WATCH.
3. When `EXEC` returns null, increment metric `optimistic_conflict`.
4. Pause briefly with **exponential backoff + jitter** so workers do not retry in lockstep.
5. Stop if the request is canceled, the HTTP deadline expires, or attempts are exhausted.
6. Return business error `CONFLICT_RETRY_LATER`/HTTP 409 or 503 per API contract; never pretend the order succeeded.

The value of 5 attempts is illustrative only. In practice, calibrate against conflict rate, latency budget, and key hotness.

### 11.2. Do Not Retry All Redis Errors Identically

| Error Type | Safe to Retry Immediately? | Things to Note |
| --- | --- | --- |
| `EXEC` returns null due to WATCH | Can retry from WATCH and re-read | Recognized OCC conflict |
| `WRONGTYPE` | Usually no | Schema/key-ownership bug |
| `GET` data is non-numeric | No, unless data is repaired | Integrity error |
| Insufficient stock from read data | Not a conflict | Return OUT_OF_STOCK; UNWATCH |
| Syntax/queue error | Do not blindly retry | Fix code/driver |
| Timeout while sending EXEC | **Uncertain** | Reconcile/idempotency; may have executed |
| Failover/redirect while WATCH open | Retry on new connection after verifying | Do not reuse old snapshot |
| Request deadline exceeded | No | Stop instead of holding connections indefinitely |

### 11.3. Measuring Conflict Rate

A system should track metrics:

```text
transactions.attempts
transactions.exec_success
transactions.watch_conflicts
transactions.retries
transactions.retry_exhausted
transactions.exec_ambiguous
transactions.duration_ms
```

Conflict rate can be estimated as `watch_conflicts / attempts` over a time window. A high ratio signals an overly hot key, too long a gap between WATCH and EXEC, or watching too many unrelated keys.

## 12. Java Jedis: Inventory CAS with MULTI/EXEC

The example below illustrates the synchronous Jedis API. Depending on Jedis version, transactions may be represented by `Transaction`/`AbstractTransaction`; verify exact dependency signatures, while **Redis command order and interpretation of EXEC replies remain the same**.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.AbstractTransaction;

public final class InventoryReservation {
    private static final String STOCK = "stock:{sku17}";
    private static final String RESERVED = "reserved:{sku17}";
    private static final int MAX_ATTEMPTS = 5;

    private final JedisPool pool;

    public InventoryReservation(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean reserve(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (Jedis jedis = pool.getResource()) {
                // WATCH and EXEC must use the same Jedis connection.
                jedis.watch(STOCK);

                String stockText = jedis.get(STOCK);
                if (stockText == null) {
                    jedis.unwatch();
                    throw new IllegalStateException("Missing stock key");
                }

                long available;
                try {
                    available = Long.parseLong(stockText);
                } catch (NumberFormatException invalid) {
                    jedis.unwatch();
                    throw new IllegalStateException("Invalid stock value", invalid);
                }

                if (available < quantity) {
                    jedis.unwatch(); // Do not enter MULTI/EXEC.
                    return false;
                }

                try (AbstractTransaction tx = jedis.multi()) {
                    tx.decrBy(STOCK, quantity);
                    tx.incrBy(RESERVED, quantity);

                    List<Object> replies = tx.exec();
                    if (replies == null) {
                        // A WATCHed key changed: no queued command ran.
                        // Retry must re-read stock on the next attempt.
                        continue;
                    }

                    if (replies.size() != 2) {
                        throw new IllegalStateException("Unexpected EXEC reply");
                    }
                    // Production: also check for runtime error elements in EXEC,
                    // do not treat every non-null array as success.
                    return true;
                }
            }
        }

        throw new IllegalStateException("Too much contention; retry later");
    }
}
```

**Example scope:** illustrates OCC and retrying with fresh reads, not yet production-ready: lacks orderId idempotency, backoff/jitter, metrics, retry budget/deadline, ambiguous EXEC timeout detection, and external database transaction coordination. The distinct exception/return paths intentionally emphasize that **conflict** is not **out-of-stock**.

### 12.1. Why Not GET Then WATCH?

Wrong:

```java
String old = jedis.get(STOCK); // read first
jedis.watch(STOCK);           // WATCH too late
```

Another writer can modify stock between those two lines. Placing WATCH **after** the read does not protect the snapshot the application is using.

Right:

```java
jedis.watch(STOCK);
String old = jedis.get(STOCK);
```

### 12.2. When Out of Stock, Call UNWATCH

```java
if (available < quantity) {
    jedis.unwatch();
    return false;
}
```

If there is no transaction to commit, calling UNWATCH clarifies intent and clears watch state on the connection. When multiple requests share a pool, never let early-exit logic leak WATCH state.

### 12.3. Using Multiple Keys in One Transaction

Ensure keys in `tx.decrBy` and `tx.incrBy` share a slot when running Redis Cluster; the sample keys share hash tag `{sku17}`. If you also want to ensure `reserved` does not exceed a separate limit, you must WATCH/read and validate the key(s) holding reserved/limit at the start of the attempt.

### 12.4. Connection Loses EXEC Result

Example:

```text
tx.exec() reached the server and stock was decremented
network drops before Java receives List<Object>
application sees timeout
```

Do not retry `reserve(quantity)` as a brand-new request without idempotency; it could deduct stock twice. Attach an `orderId` and store reservation outcomes at an authoritative store or inside the same Redis transaction, then look up/reconcile before retrying.

## 13. Transaction Errors and Safe Cleanup

In a Jedis connection lifecycle, three branch types must be managed:

```mermaid
flowchart TD
    A[WATCH key] --> B[GET and validate]
    B --> C{Continue?}
    C -->|No| D[UNWATCH, return result]
    C -->|Yes| E[MULTI, queue commands]
    E --> F{EXEC}
    F -->|Null from WATCH| G[Exit transaction, retry from start]
    F -->|Result array| H[Inspect each command reply]
    F -->|Ambiguous timeout| I[Do not blindly retry; reconcile]
```

### 13.1. DISCARD Is for Already-Started Transactions

```redis
MULTI
SET lab:tx:005:discard-test value
DISCARD
EXISTS lab:tx:005:discard-test
```

If the key did not previously exist, `EXISTS` returns `0`. `DISCARD` drops queued commands without executing them. It also clears WATCH state on the connection.

After `EXEC` or `DISCARD`, calling `UNWATCH` is normally unnecessary. However, if the application stops after WATCH before entering MULTI, call `UNWATCH`.

### 13.2. Do Not Hide Runtime Errors Inside `List<Object>`

A transaction can return an array containing command errors. With invalid numeric data, a failing `INCR` can still allow other queued commands to run. If business rules require "both commands succeed or nothing changes," **`MULTI/EXEC` alone is insufficient if runtime errors are possible**. You need to:

- Validate data and types before MULTI, WATCHing all input keys.
- Avoid commands that can fail due to unverified runtime conditions.
- Check every reply from EXEC.
- Consider Lua scripts / Functions that validate conditions before writing; note scripts also do not auto-roll back if they fail after writing.
- For multi-system transactions, use appropriate database transactions/sagas.

### 13.3. Avoid External Side Effects Between WATCH and EXEC

Do not call a payment API or send an email during:

```text
WATCH stock
GET stock
CALL external payment API
MULTI
...
EXEC
```

If Redis aborts due to a WATCH conflict, **the external side effect already happened** and is not automatically undone. Furthermore, a long WATCH→EXEC window creates additional conflicts.

Design should separate committing the reservation/transaction cleanly, then execute side effects via an outbox/idempotent workflow. Never hold a WATCHing Redis connection open across a multi-second HTTP call without a very clear reason.

## 14. Comparing WATCH with Other Options

| Scenario | Typically Appropriate Choice | Why? |
| --- | --- | --- |
| Simple counter increment | `INCR`, `INCRBY`, `HINCRBY` | Already atomic, fewer round trips |
| Create key only if absent | `SET key value NX` | Condition checked in a single command |
| Pop item from List/Set | `LPOP`, `LMOVE`, `SPOP` | Built-in atomic operations |
| Read–check–write with no built-in command | `WATCH + MULTI/EXEC` | Easy-to-understand OCC, logic can live on client |
| Complex conditions needing check and write in Redis | Lua script or Redis Function | Combine logic into one server-side execution |
| Extremely high contention on one key | Dedicated command or script; change data model | WATCH retries suffer continuous conflicts |
| ACID transaction across multiple tables/services | Database transaction, saga/outbox | Redis WATCH does not cover external systems |
| Compare-then-SET String on recent Redis versions | Conditional SET like `IFEQ`/`IFNE` in Redis 8.4+ | Dedicated commands for certain simple CAS cases |

According to Redis documentation, starting with **Redis 8.4**, compare-and-set `SET` options such as `IFEQ`, `IFNE`, `IFDEQ`, `IFDNE`, and `DELEX` are available for conditional String comparison/deletion. Verify version and semantics before replacing WATCH flows; they **do not automatically replace all multi-key transactions**.

### 14.1. Lua Script as a Server-Side Option

Example capping stock in one key:

```lua
-- KEYS[1] is the stock key (integer-formatted String)
-- ARGV[1] is quantity > 0
local quantity = tonumber(ARGV[1])
if not quantity or quantity <= 0 or quantity ~= math.floor(quantity) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', KEYS[1])
if not raw then
    return redis.error_reply('MISSING_STOCK')
end

local available = tonumber(raw)
if not available or available < 0 or available ~= math.floor(available) then
    return redis.error_reply('INVALID_STOCK')
end

if available < quantity then
    return 0
end

redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Redis executes the script as a server-side operation without other clients' commands interleaving. This is a good option when avoiding multiple `WATCH → GET → MULTI → EXEC` round trips. Scripts must validate **before write commands**; Redis does not automatically roll back writes already performed by a script if it raises an error afterward.

**Do not copy a script into a payment mechanism claiming exactly-once**: you still must handle retries on lost responses, business IDs, persistence, and effects in external systems.

## 15. Designing OCC with Hashes and Data Versioning

Many applications have a Hash `order:<id>`:

```redis
HSET lab:tx:005:order:100 status DRAFT version 1
```

Requirement: transition `DRAFT → CONFIRMED` only when expected version is 1.

Approach:

```text
WATCH order:100
HGETALL order:100
if status != DRAFT or version != 1:
    UNWATCH; return PRECONDITION_FAILED
MULTI
HSET order:100 status CONFIRMED
HINCRBY order:100 version 1
EXEC
```

In Redis CLI:

```redis
WATCH lab:tx:005:order:100
HGETALL lab:tx:005:order:100
MULTI
HSET lab:tx:005:order:100 status CONFIRMED
HINCRBY lab:tx:005:order:100 version 1
EXEC
```

**Must-check conditions sit on the client before MULTI.** Redis WATCH detects any modification to the key in the interval. However, if the requirement enforces versioned updates in another write system (PostgreSQL), Redis cannot replace that system's constraints/transactions.

### 15.1. WATCHing an Entire Hash Can Cause Business-Level False Conflicts

If another service updates `last_viewed_at` on the same Hash, a transaction watching that Hash can abort even though `status` and `version` never changed. When unnecessary conflicts grow too high, consider:

- Separating critical state keys from fast-changing metadata.
- Using commands/scripts that check only the relevant fields.
- Consolidating conditional updates in a database with suitable transactional locking.
- Never reducing conflicts by **omitting WATCH on a key the condition actually depends on**.

### 15.2. Lost Updates Can Happen When WATCH Is Incomplete

If a client reads `order status` from Redis and reads `limit` from another key without WATCHing `limit`, the transaction can EXEC after `limit` has been lowered. Hence OCC only protects **the exact set of keys declared**, and does not automatically enforce conditions from external databases or HTTP services.

## 16. WATCH, Key Expiration, and TTL Races

### 16.1. Example of an Expiring/Deleted Key

On a modern test Redis instance:

**Terminal A:**

```redis
SET lab:tx:005:ttl 10 EX 30
WATCH lab:tx:005:ttl
GET lab:tx:005:ttl
```

**Terminal B** (while A is still WATCHing):

```redis
DEL lab:tx:005:ttl
```

**Terminal A:**

```redis
MULTI
SET lab:tx:005:ttl 11
EXEC
```

Because B deleted the watched key, A's EXEC aborts. A key **expiring naturally via TTL** after WATCH can also cause an abort on Redis 6.0.9+.

### 16.2. WATCH Does Not Extend TTL

`WATCH` and `GET` do not extend a key's TTL. If a key has 200 ms left and the transaction spends 1 second preparing, the key may expire before EXEC. A Redis server under eviction pressure can also modify/remove keys.

For session/lease problems, explicitly define `EXPIRE`/`PEXPIRE`, version, and TTL rules; never use WATCH as a keep-alive mechanism for sessions.

### 16.3. Redis Transactions Do Not Protect Keys from Expiration Indefinitely

A `MULTI`/`EXEC` transaction does not hold a lock while the application computes; data is protected by checking WATCH at EXEC time. Key expiration timing relative to queued commands and transaction execution must be understood per Redis behavior, not conflated with relational snapshot isolation.

## 17. Complexity, Contention, and Network Cost

`WATCH` has roughly `O(1)` complexity per watched key, and `UNWATCH` is roughly `O(1)`. However, the total cost of an attempt includes:

```text
WATCH round-trip
+ GET/HGET round-trip(s)
+ client-side computation
+ MULTI round-trip
+ sending queued commands
+ EXEC round-trip
+ risk of repeating the entire flow
```

Proper pipelining can eliminate some client-side RTTs once queued commands are known, but **never pipeline conditional read commands and then use not-yet-received values to plan** as if they had already returned. Pipelining also does not replace WATCH.

### 17.1. Conflict Rate Grows with the WATCH→EXEC Window

Holding a watched key for 20 ms generally has a lower conflict probability than holding it for 2 seconds, especially on a hot key. Therefore:

- WATCH only keys that genuinely affect the decision.
- Minimize Redis round trips and heavy processing between WATCH and EXEC.
- Never call external APIs inside the WATCH window.
- Avoid one giant continuously mutated Hash when each request cares about only one field.
- For simple hot counters, replace `GET+WATCH+SET` with `INCRBY`.
- If conflicts persist, consider scripts or data partitioning.

### 17.2. Do Not Increase Retries Infinitely to "Improve Reliability"

Adding retries can improve success rates under mild contention, but under heavy contention, retries increase traffic and pressure on the very same hot key. Bound request deadlines, use backoff/jitter, queue work, or change the concurrency model.

## 18. Monitoring and Operations

| Metric / Tool | Meaning | Notes |
| --- | --- | --- |
| `transaction_attempts` | Count of `WATCH→EXEC` attempts | Count attempts, not just requests |
| `watch_conflicts` | Count of `EXEC` returning null due to WATCH | Application metric; Redis does not tag business keys |
| `retry_exhausted` | Requests exhausting retry budget | Sign of contention / hot key |
| `ambiguous_exec` | Timeout/disconnect around EXEC | Not the same as WATCH conflict |
| `transaction_latency_ms` | Duration from WATCH to completion | Separate client wait time from server time |
| `INFO commandstats` | Command counts/CPU per command | Does not know business reasons for conflicts |
| `SLOWLOG GET 10` | Slow server-side commands | Excludes RTT / client processing |
| `INFO clients` | Connections and pool pressure | Multiple attempts may hold multiple connections |
| `INFO memory` | Memory, eviction, pressure | Eviction of watched keys can trigger aborts |
| `ACL LOG` (when permitted) | Redis permission errors | Not end-user authorization |

Example diagnostic commands on test Redis:

```redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
```

### 18.1. Classifying Errors Accurately

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `EXEC` returns `(nil)` | Watched key changed | Retry from WATCH or return conflict |
| `EXEC` returns array with an error element | Runtime command error | Do not assume rollback; evaluate partial effects |
| `UNWATCH` modifies no data | Expected semantics | UNWATCH only stops watching |
| WATCH on connection A, EXEC on B | Broken connection design | Keep the same Jedis connection |
| Every stock reservation conflicts | Hot key / long watch window | Measure key contention, shorten window, use script |
| After timeout, inventory drops twice | Ambiguous EXEC + non-idempotent retry | Use reservation ID and reconcile |
| `CROSSSLOT` | Multiple keys in different slots | Hash tag or redesign architecture |
| Insufficient stock yet transaction runs | Missing client-side check | Validate after WATCH, before MULTI |
| `WRONGTYPE` | Key written with wrong type | Schema/namespace discipline and write ownership |
| TTL expiry aborts transaction | WATCH noticed expiry | Check TTL and version rules |
| Count mismatch across multiple services | External state outside transaction | Database source of truth / outbox / saga |

## 19. Lab Exercises: Verifying WATCH and UNWATCH Yourself

**Prerequisites:** use a dedicated test Redis instance, all keys prefixed with `lab:tx:005:`. Never use `FLUSHDB`/`FLUSHALL` or touch another application's namespace. To verify conflicts, you need **two separate redis-cli windows with different connections**.

### 19.1. WATCH Succeeds Without Contention

```redis
SET lab:tx:005:counter 10
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
EXEC
GET lab:tx:005:counter
```

Expect `EXEC` to return an array containing `OK`, and final `GET` to be 11.

### 19.2. WATCH Aborts When Key Is Modified by Another Client

**Terminal A:**

```redis
SET lab:tx:005:counter 10
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
```

**Terminal B (run before A calls EXEC):**

```redis
INCR lab:tx:005:counter
```

**Terminal A:**

```redis
EXEC
GET lab:tx:005:counter
```

Expect A's `EXEC` to return nil; counter remains 11 from B. If A wants to increment further, A must start a **new attempt**:

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 12
EXEC
```

The new attempt succeeds if no other conflict occurs.

### 19.3. UNWATCH When No Commit Is Needed

```redis
SET lab:tx:005:stock 2
WATCH lab:tx:005:stock
GET lab:tx:005:stock
UNWATCH
```

Assume we want 3 items; since `stock=2`, we must not enter MULTI. The goal is to verify `UNWATCH` returns `OK` and leaves stock unchanged.

### 19.4. DISCARD Drops the Command Queue

```redis
MULTI
SET lab:tx:005:discard-test should-not-exist
DISCARD
EXISTS lab:tx:005:discard-test
```

Expect `EXISTS=0`, provided the key did not exist from a previous run.

### 19.5. Self-Conflict from the Same Connection After WATCH

```redis
SET lab:tx:005:self 10
WATCH lab:tx:005:self
SET lab:tx:005:self 11
MULTI
SET lab:tx:005:self 12
EXEC
GET lab:tx:005:self
```

Expect `EXEC` to return nil because the `SET` outside `MULTI` modified the watched key; final value is 11. This is a common bug when applications issue write commands before starting the transaction.

### 19.6. Multiple Watched Keys

**Terminal A:**

```redis
SET lab:tx:005:stock 5
SET lab:tx:005:reserved 0
WATCH lab:tx:005:stock lab:tx:005:reserved
GET lab:tx:005:stock
GET lab:tx:005:reserved
MULTI
DECRBY lab:tx:005:stock 3
INCRBY lab:tx:005:reserved 3
```

**Terminal B:**

```redis
INCR lab:tx:005:reserved
```

**Terminal A:**

```redis
EXEC
GET lab:tx:005:stock
GET lab:tx:005:reserved
```

Expect A's `EXEC` to abort even though only `reserved` changed, because A WATCHed both keys. Afterward `stock=5` and `reserved=1`, barring external interference.

### 19.7. Difference Between Runtime Error and WATCH Conflict

```redis
SET lab:tx:005:wrongtype hello
MULTI
INCR lab:tx:005:wrongtype
SET lab:tx:005:marker updated
EXEC
GET lab:tx:005:marker
```

Expect `EXEC` to return an array containing an error for `INCR` and success for `SET`; `marker` becomes `updated`. This is **not** a WATCH abort, and Redis transactions **do not roll back** other commands.

### 19.8. Cleaning Up Only This Lesson's Keys

```redis
UNLINK lab:tx:005:stock lab:tx:005:reserved lab:tx:005:counter
UNLINK lab:tx:005:self lab:tx:005:wrongtype lab:tx:005:marker
UNLINK lab:tx:005:discard-test lab:tx:005:discard-demo
UNLINK lab:tx:005:ttl lab:tx:005:initially-absent
UNLINK lab:tx:005:key lab:tx:005:order:100
```

Delete only keys **you own** on the test Redis instance. Do not run overwriting examples on a production system serving users.

## 20. Self-Check Questions

**Question 1.** Why can `GET counter` followed by `SET counter old+1` suffer lost updates even though each Redis command is atomic?

**Question 2.** What does `MULTI/EXEC` guarantee, and why is `WATCH` still needed when business conditions depend on previously read data?

**Question 3.** Write the correct command order to decrement stock only if `stock ≥ 3` while preventing two clients from using the same stale read.

**Question 4.** A client calls `WATCH key` then `GET key`. Another client modifies the key, then restores the original value. Is the first client's `EXEC` guaranteed to commit?

**Question 5.** What does `EXEC` returning null in RESP2/RESP3 mean? Did the queued commands of that attempt run?

**Question 6.** `EXEC` returns an array containing a runtime error from `INCR`. Can you assume commands after it were rolled back?

**Question 7.** When should `UNWATCH` be used? How does `UNWATCH` differ from `DISCARD`?

**Question 8.** After an `EXEC` aborts because a watched key changed, must the application call `UNWATCH` before `WATCH`ing again?

**Question 9.** Why must `WATCH` and `EXEC` run on the same connection? What is the risk of borrowing Jedis from a pool and returning it before `EXEC`?

**Question 10.** From Redis 6.0.9, what can an expiring watched key cause? Does `WATCH` automatically extend TTL?

**Question 11.** Why is `INCRBY` usually better than `WATCH + GET + MULTI + SET` for a simple counter?

**Question 12.** An order reservation succeeded in Redis EXEC, but Java timed out before receiving the reply. May it retry unconditionally? What mechanism is needed?

**Question 13.** Redis Cluster holds `stock:sku17` and `reserved:sku17` in two different hash slots. Can WATCH and a multi-key transaction treat them as a single cluster-wide transaction?

**Question 14.** Why can WATCHing a Hash with many frequently updated fields cause conflicts even when the key business state has not changed?

**Question 15.** What are bounded retries and backoff/jitter, and why do they matter when stock is a hot key?

**Question 16.** What advantage do Lua/Redis Functions have when conditions and writes belong on the server? Does a Lua script roll back writes executed before a runtime error?

**Question 17.** If an application needs a monetary transaction spanning PostgreSQL and Redis in one step, does WATCH solve distributed transactions?

**Question 18.** Name two OCC scenarios where retrying makes sense and two scenarios where you should stop and fix data/logic rather than retrying infinitely.

**Suggested answers:** (1) Interleaved commands let two clients read the same stale value. (2) MULTI/EXEC prevents interleaving during EXEC but does not validate prior snapshots; WATCH aborts when watched keys change. (3) WATCH stock → GET → check → MULTI → DECRBY → EXEC → handle null. (4) No; WATCH tracks modifications, not just final value equality. (5) Transaction aborted, no queued commands ran. (6) No; Redis does not roll back runtime errors. (7) UNWATCH when exiting before transaction, DISCARD drops an already-MULTIed queue. (8) Not required; EXEC clears watches automatically. (9) Watch is connection-bound; different connections lose the precondition. (10) Can abort; WATCH does not extend TTL. (11) Single atomic command uses fewer RTTs. (12) No; needs idempotency/reconciliation. (13) No; use the same hash slot or change architecture. (14) Conflicts occur at the Hash key level. (15) Limit load under heavy contention. (16) Atomic server-side check-and-write; scripts lack general rollback. (17) No, use DB transactions/outbox/saga. (18) WATCH conflict/resharding can retry after re-read; WRONGTYPE/malformed data require fixing the source.

## References

- [Redis Transactions — MULTI, EXEC, DISCARD, WATCH, and optimistic locking](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis WATCH — watching keys in a transaction](https://redis.io/docs/latest/commands/watch/)
- [Redis UNWATCH — clearing watch state](https://redis.io/docs/latest/commands/unwatch/)
- [Redis MULTI — starting a transaction](https://redis.io/docs/latest/commands/multi/)
- [Redis EXEC — results and WATCH aborts](https://redis.io/docs/latest/commands/exec/)
- [Redis DISCARD — discarding queued commands](https://redis.io/docs/latest/commands/discard/)
- [Redis EXPIRE — TTL and watched key modifications](https://redis.io/docs/latest/commands/expire/)
- [Redis FAQ — key expiration within a MULTI/EXEC transaction](https://redis.io/faq/doc/11ed4zroc6/can-a-key-expire-within-a-multi-exec-transaction)
- [Redis Jedis — Pipelines and transactions](https://redis.io/docs/latest/develop/clients/jedis/transpipe/)
- [Redis scripting — server-side atomicity and script errors](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis SET — NX and versioned CAS options](https://redis.io/docs/latest/commands/set/)
- [Redis Cluster specification — hash slots and multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — AOF, RDB, replication, and durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Key takeaway:** `WATCH` is an **optimistic concurrency control** mechanism: watch keys **before reading**, evaluate conditions on the client, and call `EXEC` to commit only if watched keys have not changed. `EXEC` returns null on conflict and queued commands **have not run**; `UNWATCH` proactively stops watching if not proceeding. WATCH is not a mutex, does not replace transactions in external databases, does not prevent duplicate requests, and does not provide runtime rollback. Practical designs require bounded retries, ambiguous-timeout handling, idempotency, and contention monitoring; when built-in atomic commands or Lua/Functions fit, consider them to cut round trips and shrink conflict windows.
