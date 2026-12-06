# Atomicity of a Single Command vs. Consecutive Command Sequences

Suppose a Java application manages a customer's remaining request quota in Redis. Two concurrent requests both run `GET quota`, read `4`, and then both execute `SET quota 5`. Each individual `GET` or `SET` executes atomically within the processing Redis node, yet **the sequence of two commands** does not automatically become atomic. The final result is `5` despite two increments occurring, whereas business rules expected `6`.

This is a core distinction in the **Redis Storage** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module teaches Java access across NoSQL document, key–value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, evaluating reads/writes, indexes, consistency, transactions, scaling, and error handling. Specific to Redis, **a command executing without interleaving from other commands on the same execution context** does not mean consecutive commands, multiple keys, multiple shards, or multiple datastores are protected together.

After this lesson, learners will be able to:

- Distinguish **atomic commands**, **read–modify–write**, **pipelining**, **MULTI/EXEC**, **WATCH**, **Lua scripts/Redis Functions**, and **business transactions**.
- Identify lost updates, check-then-act races, incomplete TTL creation, duplicate side effects, and errors when clients lose responses.
- Reach for `INCR`, `HINCRBY`, `SET NX PX`, or dedicated atomic commands before combining `GET` and `SET`.
- Design Java examples with Lettuce to coordinate concurrent updates and run Lua scripts, understanding Redis Cluster, replication/failover, and durability limits.
- Structure retries/idempotency, test concurrency/fault injection, and accurately classify succeeded, rejected, and uncertain outcomes.

## 1. "Atomic" Within Which Scope?

In concurrent programming, an **atomic** operation is observed as an indivisible unit relative to competing operations within a defined guarantee boundary. In Redis, standard commands like `SET`, `INCR`, `HSET`, and `SADD` execute as command units on the serving instance. Other clients cannot interleave a command **between internal steps of a single atomic command**.

However, you must specify the scope:

| Concept | Right Question | What Must Not Be Inferred |
| --- | --- | --- |
| **Atomic command** | Can another command interleave while this single command mutates a key? | Two consecutive commands from one client cannot be interleaved |
| **Atomic multi-key operation** | Does a specialized command mutate multiple keys on the same node/slot? | Keys across different shards commit together |
| **Atomic execution of transaction/script** | Can other commands interleave while the group runs? | All succeeded commands roll back on a runtime error |
| **Isolation across clients** | Can client B change data between client A's read and write? | Pipelines isolate automatically |
| **Durability** | Does ACKed data survive a crash/failover? | Atomicity guarantees replication/persistence |
| **Business idempotency** | Does retrying the same request twice apply the effect once? | `INCR` is atomic so retries never double-count |

### An Interleaved Execution Schedule

Suppose `counter=4`:

```text
Client A                      Redis                    Client B
   |                            |                         |
   |-------- GET counter ------>|                         |
   |<-------- 4 ---------------|                         |
   |                            |<------- GET counter ----|
   |                            |-------- 4 ------------->|
   |------ SET counter 5 ------>|                         |
   |<-------- OK --------------|                         |
   |                            |<------- SET counter 5 --|
   |                            |-------- OK ------------>|
   |                            |                         |
   |                    counter = 5 (expected 6)
```

No Redis command executed "halfway"; the bug happens because **the application workflow has two commands with a time gap in between**. Both requests observed an old snapshot and overwrote each other's update.

Redis typically serves commands on one main command-execution loop per instance, while modern deployments also include I/O threads, background tasks, modules, and replication. Therefore, the accurate phrasing is **the atomicity guarantee Redis specifies per command**, rather than relying on an absolute implementation claim that "Redis has strictly one thread."

## 2. Choose One Atomic Command Before Chaining Multiple Commands

Redis provides numerous commands encapsulating common read–modify–write patterns into one unit.

| Problem | Error-Prone Sequence | Better Command / Approach |
| --- | --- | --- |
| Increment a counter | `GET` then `SET value+1` | `INCR`, `INCRBY` |
| Increment numeric Hash field | `HGET` then `HSET` | `HINCRBY` |
| Create key only if absent | `EXISTS` then `SET` | `SET key value NX` |
| Create lock with TTL | `SETNX` then `EXPIRE` | `SET key token NX PX ttlMs` |
| Fetch and delete a key together | `GET` then `DEL` | `GETDEL` on supporting Redis versions |
| Move an item between lists | `LPOP` then `RPUSH` | `LMOVE`/`BLMOVE` where appropriate |
| Add unique element | `SISMEMBER` then `SADD` | `SADD` natively enforces set uniqueness |
| Write multiple keys on same node | Multiple `SET`s hoping for all-or-nothing | `MSET`/`MSETNX` within supported scope |

Example:

```text
SET page:views 4
INCR page:views
INCR page:views
GET page:views
# -> "6"
```

Two `INCR` calls apply sequentially on the server without the lost update of separate `GET` + `SET` sequences. **Yet** if a client sends `INCR`, the server increments successfully, and the reply is lost, retrying `INCR` can increment a second time. Command atomicity does not automatically yield business-level exactly-once semantics.

### `SET NX PX` Closes One Gap, Not Every Locking Problem

```text
SET lock:order:O-17 request-token-123 NX PX 10000
```

A single command checks key absence (`NX`), writes the token, and attaches a 10-second TTL (`PX`). This avoids the gap between `SETNX` and `PEXPIRE`, where a crash between steps leaves an immortal lock.

Still, a TTL lock is only a **time-bounded lease**. If a worker stalls past 10 seconds, the lock expires and another worker acquires it; the old worker may still write to a database outside Redis. For critical resources, add **fencing tokens**, version checks at the source, or an appropriate coordinator. Asynchronous Redis replication also means a lock can disappear on failover; **never treat `SET NX PX` on a primary as an unconditionally linearizable distributed lock across all topologies**.

## 3. Why Is a Pipeline Not a Transaction?

**Pipelining** lets a client send multiple commands without waiting for each reply individually. Its main goal is **cutting round-trips and boosting throughput**, not turning a batch into a transaction.

Suppose a client sends:

```text
SET cart:1:status OPEN
HSET cart:1:item:SKU-A quantity 2
INCR metrics:cart-updates
EXPIRE cart:1:status 600
```

Even when sent back-to-back, Redis can process other clients' commands between them whenever scheduling allows. If one command fails, others may have succeeded. If the connection drops after the server receives part of the batch, the client lacks replies on their status.

| Property | Send One Command, Wait for Reply | Pipeline |
| --- | --- | --- |
| Round-trip waits | Many | Fewer |
| Per-command atomicity | Yes | Yes |
| All-or-nothing group | No | **No** |
| Other clients can see intermediate state | Yes | Possibly |
| Runtime error auto-rolls back others | No | **No** |
| Full replies guaranteed after network drop | No | **No** |

### Lettuce Async for Independent Commands

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.concurrent.TimeUnit;

public final class LettuceIndependentCommands {
    public static void updateCache(RedisClient client) throws Exception {
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisAsyncCommands<String, String> commands = connection.async();

            RedisFuture<String> a = commands.set("cache:order:O-17", "PAID");
            RedisFuture<Long> b = commands.incr("metrics:order-cache-write");

            // Await individual results and preserve per-command status.
            String setResult = a.get(2, TimeUnit.SECONDS);
            long counter = b.get(2, TimeUnit.SECONDS);

            System.out.println(setResult + " / " + counter);
        }
    }
}
```

Sending async commands without waiting between them acts as pipelining on a Lettuce connection. It is **not** a transaction and does not commit `SET` and `INCR` together. This illustrates two test keys; never use it expecting a business write and a financial counter to update all-or-nothing.

Real apps must bound in-flight commands, overall timeouts, and individual futures. If `a.get(...)` throws, `b` may already have executed on the server; never infer from one future failing that the entire batch failed. Lettuce's `autoFlushCommands` alters batch flushing for throughput, yet flushing commands together does not make them group-atomic either.

## 4. `MULTI/EXEC`: No Interleaving During Execution, Yet No Runtime-Error Rollback

Redis offers `MULTI` and `EXEC`:

```text
MULTI
SET order:O-17:status PAID
INCR order:paid:2026-11-29
EXEC
```

Commands queue after `MULTI`; when `EXEC` runs, Redis executes them sequentially **without interleaving ordinary commands from other clients** on that instance. Other clients observe state either before or after the group, not intermediate states mid-`EXEC`.

**Major limitation:** Redis transactions do not roll back previously succeeded commands if a command **fails at runtime during `EXEC`**.

### Distinguishing Pre-EXEC vs. In-EXEC Errors

```text
SET example:counter not-a-number

MULTI
INCR example:counter
SET example:status DONE
EXEC
```

Here `INCR` returns an error because the key holds a non-integer string, yet `SET example:status DONE` still succeeds. The `EXEC` reply contains each command's individual response, including the error reply.

There are two error classes:

1. **Queue-time errors** (such as invalid syntax): Redis marks the transaction invalid and `EXEC` aborts the group per error semantics.
2. **Execution-time errors** (such as `INCR` on an incompatible value): remaining commands can still run; **prior writes are not rolled back**.

Thus "commands are not interleaved" is one sense of atomic execution, **not an ACID transaction with full error rollback**.

### `DISCARD` and Ambiguous Commit Status

`DISCARD` drops queued commands before `EXEC` on that connection. It does not "undo" an `EXEC` that already ran.

If a client sends `EXEC` and the connection resets before receiving the reply, the outcome is **uncertain from the client's perspective**: the server may have executed the whole group. Never blindly retry batches containing `INCR`, `LPUSH`, or notifications without idempotency.

## 5. `WATCH`: Optimistic Concurrency for Read–Compute–Write Sequences

When a new value depends on data just read, `WATCH` supports optimistic locking.

Flow:

```text
Client A                              Redis
  |
  |---- WATCH balance:U-9 ---------->|
  |---- GET balance:U-9 ------------>|       -> "100"
  |      (app computes new balance)
  |---- MULTI ---------------------->|
  |---- SET balance:U-9 75 --------->|       -> QUEUED
  |---- EXEC ----------------------->|       -> COMMIT or ABORT
```

Between `WATCH` and `EXEC`, if another client modifies a watched key per Redis semantics, `EXEC` declines to execute and returns an indication that **the transaction was aborted due to conflict**. The client must re-read and recompute from fresh state rather than simply re-issuing the old `EXEC`.

### Example of Two Contending Clients

Suppose `balance=100`. A and B both `WATCH balance` and `GET` 100. A wants to subtract 25; B wants to subtract 40.

- A executes `MULTI; SET balance 75; EXEC` successfully.
- Because the key changed, B's `EXEC` built on 100 aborts.
- B starts a fresh cycle: `WATCH`, `GET` sees 75, computes 35, and tries committing.
- Neither A nor B overwrites based on stale reads if retry logic obeys `WATCH` properly.

**Condition:** every read/`WATCH`/`MULTI`/`EXEC` in one attempt must share **the same logical connection** within Redis scope. Never run transactions across a pool that hands out different connections per step.

### Java Lettuce Using `WATCH/MULTI/EXEC`

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceWatchIncrement {
    public static boolean tryIncrement(
            RedisClient client, String key) {
        // Dedicated connection for this transaction cycle.
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.watch(key);
            String raw = redis.get(key);
            long current = raw == null ? 0L : Long.parseLong(raw);

            redis.multi();
            redis.set(key, Long.toString(Math.addExact(current, 1)));

            TransactionResult result = redis.exec();
            return result != null && !result.wasDiscarded();
        }
    }
}
```

This example assumes the key is absent or holds a valid integer string, and must not manage production money/inventory without validation and idempotency. If `result.wasDiscarded()` is true, callers must retry starting from a fresh **`WATCH` and `GET`**, with a retry budget and backoff. If an exception occurs after `EXEC` was sent, commit outcome is uncertain; **never** infer solely from the exception that the increment did not run. For pure numeric increments, `INCR` is far simpler and faster than `WATCH`.

### `WATCH` Does Not Replace Business Invariants

Checking `balance >= amount` with `WATCH` prevents lost updates on that key, yet if the operation deducts balance in Redis **and** calls a payment gateway, `WATCH` creates no transaction across the gateway. Also, with TTL keys or Redis failovers, workers must account for expiration/deletion and replication loss. Financial invariants still need canonical sources, idempotency keys, and reconciliation.

## 6. Lua Scripts: Combining Check-Then-Act Into One Execution

Lua scripts via `EVAL`/`EVALSHA` run multiple Redis commands as a **unit uninterrupted by other client commands** within a single Redis execution node. This is the common choice when checking conditions and updating multiple fields/keys without a built-in Redis command.

### Case: Limiting Requests to at Most N per Window

Race-prone approach:

```text
GET rate:tenant:T-1:minute:1200   # gets 9
if n < 10:
    INCR rate:tenant:T-1:minute:1200
    if n == 0:
        EXPIRE rate:tenant:T-1:minute:1200 60
    -> allow
```

If two requests both read 9, both can pass even though the cap is 10. Even using `INCR` then checking the returned count, **a separate `EXPIRE` call** leaves a gap: a crash between `INCR` and `EXPIRE` produces a counter with no TTL. A Lua script combines everything below:

```lua
-- KEYS[1]: quota key, must share slot when using Redis Cluster
-- ARGV[1]: max requests; ARGV[2]: window TTL (milliseconds)
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not limit or not ttl or limit < 1 or ttl < 1
    or limit % 1 ~= 0 or ttl % 1 ~= 0 then
  return redis.error_reply("INVALID_RATE_LIMIT_ARGUMENT")
end

local raw = redis.call("GET", KEYS[1])
local count = 0
if raw then
  count = tonumber(raw)
  if not count or count < 0 or count % 1 ~= 0 then
    return redis.error_reply("INVALID_RATE_LIMIT_COUNTER")
  end
end

if count >= limit then
  return 0 -- reject, not incremented
end

local nextCount = redis.call("INCR", KEYS[1])
if nextCount == 1 then
  redis.call("PEXPIRE", KEYS[1], ttl)
end

return 1 -- allow
```

The script guarantees two requests cannot interleave between checking `count < limit` and `INCR` on that Redis node, provided the script runs cleanly and external actors do not corrupt the key type. It also attaches TTL atomically upon counter creation as seen by other clients.

**This is a fixed window starting when the counter is created**, not a calendar clock-aligned minute bucket. For true clock-aligned minute buckets, include the time bucket in the key and pick TTL per retention; for sliding windows or token buckets, use another algorithm. If another actor pre-created the key **without a TTL**, this script will not retroactively fix the TTL; production code should enforce namespace ownership or check `PTTL` and handle anomalous state.

### Calling Lua from Lettuce

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisFixedWindowLimiter {
    // Store the exact Lua script above as an application-managed
    // constant or resource.
    private final String lua;

    public RedisFixedWindowLimiter(String lua) {
        this.lua = lua;
    }

    public boolean allow(
            RedisClient client, String key, long limit, long ttlMs) {
        if (limit < 1 || ttlMs < 1) {
            throw new IllegalArgumentException("limit and TTL must be positive");
        }
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            var redis = connection.sync();

            Long allowed = redis.eval(
                lua,
                ScriptOutputType.INTEGER,
                new String[] { key },
                Long.toString(limit),
                Long.toString(ttlMs)
            );
            return Long.valueOf(1).equals(allowed);
        }
    }
}
```

This uses Lettuce's Sync API and assumes `lua` holds the exact script from this section. Real applications should reuse managed connections, bound execution durations, and version/deploy scripts cleanly. When using `EVALSHA`, handle missing script cache (`NOSCRIPT`) and reload the right version. In Redis Cluster, for multi-key scripts, pass keys through `KEYS` per cluster rules and ensure they share a hash slot instead of constructing hidden keys inside the script that the cluster cannot inspect.

### Mid-Script Errors Do Not Auto-Roll Back

**Non-interleaving execution is not full-group rollback.** Consider:

```lua
redis.call("SET", KEYS[1], "updated")
redis.call("INCR", KEYS[2])  -- errors if this key holds non-numeric string
return 1
```

If `SET` succeeds and then `INCR` hits a runtime error, Redis **does not automatically undo** `SET`. Therefore:

- Validate arguments and required data types **before** performing any write.
- Avoid heavy scripts, unbounded loops, and large scans on the request path.
- For critical invariants, structure scripts so once writing starts, trailing commands cannot hit predictable errors; still plan recovery for unexpected failures.
- Never treat an `EVAL` exception as proof no keys changed.

Redis Functions via `FUNCTION LOAD`/`FCALL` offer an alternative way to manage server-side logic beyond ad hoc scripts, yet carry the same principles: they execute with Redis semantics on the serving node, create no cross-shard or cross-product ACID transactions, and still require handling runtime errors.

## 7. Redis Cluster: Multiple Keys Must Share Slot Scope

Redis Cluster divides the keyspace into hash slots across multiple primary nodes. Single-command atomicity on one node **does not imply** keys across different shards participate in a cluster-wide transaction.

Example three keys:

```text
cart:{T-1:O-17}:status
cart:{T-1:O-17}:items
cart:{T-1:O-17}:version
```

The `{...}` substring is a **hash tag** used by Redis Cluster to compute the hash slot. Sharing `T-1:O-17` routes these keys to the same slot per cluster rules. That enables supported multi-key operations/scripts on that slot, yet **does not** make them unconditionally durable across every failover.

Bad example:

```text
SET order:O-17 PAID
SET metrics:paid:2026-11-29 142
# Two keys can belong to two different slots/shards.
# MULTI/EXEC or multi-key Lua will not coordinate two shards.
```

### Namespace Design Must Fit the Workload

Avoid placing **every key of an entire tenant** under one `{T-1}` hash tag just for easy transactions; that can funnel a large tenant's entire workload onto one slot/node, creating a hotspot and blocking scale-out. Scope tags to the aggregate/unit requiring atomicity, such as `{tenant:orderId}`, and verify which operations truly require multi-key scope.

Notes:

- `CROSSSLOT` signals a multi-key operation/script touched keys in different slots.
- Single-key commands like `INCR` remain atomic on the owning node; do not wrap everything in hash tags unnecessarily.
- `WATCH` and transactions in Redis Cluster must also respect key/slot rules and cluster-aware client behavior.
- During resharding/failover, `MOVED`/`ASK` redirects occur; drivers must handle topology updates. Never convert routing errors into "business condition failed."
- Hash tags optimize routing; they **do not** provide distributed transactions with MongoDB, Cassandra, or Neo4j.

## 8. Atomicity Differs from Durability and Replication

Traditional Redis uses **asynchronous** replication. A command on the primary executes atomically relative to other commands, yet if the primary fails before the update reaches the newly promoted replica, an ACKed write can vanish on the new primary under supported deployment scenarios.

| Mechanism | What Does It Help With? | What Must Not Be Concluded? |
| --- | --- | --- |
| Atomic `SET`/`INCR` | No lost updates *within that single command* | Cannot lose writes across crashes |
| `MULTI/EXEC` | No interleaving commands during `EXEC` on that node | Runtime-error rollback; cross-shard commit |
| Lua / Function | Atomic server-side check-then-act within valid scope | Never partial writes when script errors |
| Redis replication | Copies for failover/read scaling per topology | Every ACK is synced and persisted on all replicas |
| `WAIT replicas timeout` | Waits for replica offset ACKs within timeout | Turns replication into consensus/linearizability or cluster-wide durable commit |
| RDB snapshot | Point-in-time state image per config | Every just-ACKed command sits in the snapshot |
| AOF | Logs writes per fsync/persistence policy | Enabling AOF guarantees zero lost writes |

### `WAIT` Return Values Must Be Checked

```text
SET order:O-17:status PAID
WAIT 1 1000
```

`WAIT 1 1000` asks Redis to wait up to around 1,000 ms for **at least one replica** to acknowledge replication progress for prior writes on that connection per Redis semantics. It returns **the count of responding replicas**, not a simple boolean pass/fail. If it returns `0`, the application must not claim "acknowledged by a replica." Even on `1`, inspect persistence and failover policies; never promise consensus-grade durability from `WAIT` alone.

Never equate "Redis transaction succeeded" with "data survives every election." For critical data, architectures must evaluate RDB/AOF, replication, power loss, versioning, topology, read consistency, and reconciliation with **an authoritative source**. Many apps use Redis as a cache, session store, or rate limiter, accepting recovery from MongoDB/other sources—documenting this explicitly in SLOs and business risk.

### Replica Reads Can Also Be Stale

An `INCR` returning the new value on the primary does not mean an immediate replica read sees that new number. Replica lag can cause stale reads. When read-your-writes is required, use an appropriate read path or track minimum versions in the app rather than leaning on the word "atomic."

## 9. Retries After Timeout: Even an Atomic Command Can Run Twice

A common bug in Java services:

```text
T0  Client sends INCR paid-orders
T1  Redis executes, counter: 40 -> 41
T2  Response is lost
T3  Client times out, unsure whether command succeeded
T4  Client retries INCR
T5  Redis executes, counter: 41 -> 42
```

`INCR` suffered no concurrent lost-update race, yet **the business rule "increment once per event" was violated**. Distinguish:

- **Atomic:** a single effective execution cannot be subdivided.
- **Idempotent:** repeating the same operation leaves the same final state as executing once.
- **At-least-once delivery:** messages/commands may be executed multiple times.
- **Exactly-once effect:** business effect applies once, usually requiring stable IDs and durable state checks.

### Combining Marker + Counter in Lua

Suppose we count daily `OrderPaid` events using a stable `eventId` and two same-slot keys:

```text
paid:{T-1:2026-11-29}:count
paid:{T-1:2026-11-29}:seen:event-9001
```

Script:

```lua
-- KEYS[1] = seen marker; KEYS[2] = counter; same hash slot
-- ARGV[1] = marker TTL (milliseconds)
local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 then
  return redis.error_reply("INVALID_TTL")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
  return 0   -- event already marked within retention window
end

-- Assume counter is either absent or an integer.
-- Validate before writing to avoid type errors after setting marker.
local raw = redis.call("GET", KEYS[2])
if raw then
  local count = tonumber(raw)
  if not count or count < 0 or count % 1 ~= 0 then
    return redis.error_reply("INVALID_COUNTER")
  end
end

redis.call("SET", KEYS[1], "1", "PX", ttl)
redis.call("INCR", KEYS[2])
return 1
```

On the primary handling those keys, the script blocks two concurrent consumers from applying the same event while the marker exists. Still, limits remain:

1. **Marker TTL expires before message replay:** the same event can increment again.
2. **Failover loses marker while counter diverges:** the script cannot guarantee exact counts across arbitrary replication failures.
3. **Counter mutated or TTL changed by another key path:** numbers can drift despite a bug-free script.
4. **Script errors after marker before counter:** no auto-rollback; beyond type checks, prevent arithmetic overflow, permission issues, and env faults.
5. **Same event ID with different payload:** compare a business fingerprint/version if payloads matter, not just marker presence.

For payments, inventory, or accounting reports, usually keep canonical records with unique IDs (e.g., in MongoDB), outbox events, and recomputation/reconciliation rather than treating a Redis counter as **sole truth**. Redis can serve as a read model/cache of aggregates processed by `eventId`.

## 10. Choosing the Right Tool by Business Boundary

Not every problem calls for Lua. A reference guide:

| Need | Primary Tool to Evaluate | Why | What Must Be Verified |
| --- | --- | --- | --- |
| Increment a simple counter | `INCR`/`INCRBY` | Single command solves lost updates | Retry idempotency, data type, numeric bounds |
| Increment number in Hash | `HINCRBY` | Avoids `HGET` then `HSET` | Type errors, overflow, namespace |
| Create key only if missing | `SET NX` | Atomic check-and-set | TTL/expiration and handling non-creation |
| Create timed lease | `SET NX PX` | Eliminates SETNX–EXPIRE gap | TTL, token, fencing, failover |
| Conditional balance deduction | Lua/Function or `WATCH` + transaction | Check-then-update under contention | Idempotency, canonical source, negative balance |
| Multiple non-atomic writes | Pipeline/async | Cuts round-trips | Partial failures, per-command results |
| Multiple non-interleaved commands | `MULTI/EXEC` | Sequential group execution | No runtime-error rollback |
| Read then compute in Java | `WATCH` + `MULTI/EXEC` | Optimistic retry if key mutates | Same connection, aborts, retry budget |
| Server-side check-then-act | Lua/Function | Logic block uninterrupted by commands | Script errors, bounded runtime, same hash slot |
| Durable data + multi-store events | Source transaction + outbox/CDC | Beyond Redis atomicity scope | Replays, idempotent consumers, reconciliation |

### When Should Redis Not Be the Sole Arbiter?

If business rules demand "never double-book" or "deduct funds strictly once" across every node failure, analyze what happens when leases expire, primaries fail over, or data rolls back. For durable invariants spanning MongoDB/Cassandra/Neo4j, uniqueness constraints/conditional writes/transactions at **the authoritative source** usually outweigh a standalone Redis lock. Redis can reduce contention or accelerate hot paths without replacing final checks at the source.

## 11. Testing Concurrent Clients and Fault Injection

Single-request tests can never reproduce lost updates. You must **spin up two or more clients** executing competing operations and record real outcomes across Redis and related stores.

### Test Matrix

| Scenario | Setup | Oracle |
| --- | --- | --- |
| Lost update with `GET + SET` | Two clients read same value then write | Final count can be below total increments; proves sequence non-atomic |
| Concurrent `INCR` | N clients, each calling K times error-free | Final count = N×K in a stable run on the same key |
| `SET NX PX` | Two clients race for same lock key | At most one receives `OK` before expiry; TTL attached |
| Crash between `SETNX` and `EXPIRE` | Run old two-command pattern in test | Can leave TTL-less lock; single command avoids gap |
| Pipeline partial failure | Drop connection/replies mid-batch | Do not assume all-or-nothing; reconcile each key |
| `MULTI/EXEC` runtime error | `INCR` on non-numeric string followed by `SET` | Errored command does not roll back subsequent `SET` |
| `WATCH` conflict | Two connections watch same key; one mutates first | One transaction discards; caller retries on fresh value |
| Lua rate limiter | Two clients contend when `count = N-1` | Only one request allowed under limit on primary |
| Mid-script Lua error | `SET` succeeds then `INCR` fails | Pre-error write remains |
| Redis Cluster CROSSSLOT | Two-key Lua across different slots | Server rejects/requires redesign, not a business rejection |
| Redis replica lag | Write primary then read lagging replica | Read may be stale; do not blame atomic command |
| Primary failover after ACK | Isolate primary at controlled point | Measure lost writes, TTL/tokens, published guarantees |
| Dropped reply after `INCR` | Proxy forwards command, drops reply | Blind retry double-counts |
| Replaying same event ID | Replay message multiple times | Active marker yields one effect; post-TTL policy needed |
| Two workers and expired lease | Old worker resumes after new worker acquires lock | Source fencing/version blocks stale worker overwrites |

**Safety note:** run fault injection, network partitions, and primary failovers only on authorized test clusters. Single-node Redis/Testcontainers suits atomic commands/Lua/`WATCH`, yet cannot prove failover, replication, or Cluster behavior.

### Java Test for Concurrent `INCR`

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ConcurrentRedisIncrements {
    public static void run(RedisClient client) throws Exception {
        String key = "test:atomic:counter:isolated-run";
        int clients = 8;
        int incrementsPerClient = 500;
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(clients);

        try {
            // Test key lives strictly in an isolated namespace, never production.
            try (var initial = client.connect()) {
                initial.sync().set(key, "0");
            }

            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < clients; i++) {
                jobs.add(pool.submit(() -> {
                    try (StatefulRedisConnection<String, String> c =
                             client.connect()) {
                        gate.await();
                        for (int j = 0; j < incrementsPerClient; j++) {
                            c.sync().incr(key);
                        }
                    }
                    return null;
                }));
            }

            gate.countDown();
            for (Future<?> job : jobs) {
                job.get(); // Never report pass if any worker threw.
            }

            try (var verify = client.connect()) {
                long actual = Long.parseLong(verify.sync().get(key));
                long expected = (long) clients * incrementsPerClient;
                if (actual != expected) {
                    throw new AssertionError(
                        "expected=" + expected + ", actual=" + actual);
                }
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

This uses a dedicated test namespace and per-worker connections. Enforce bounded Future/driver timeouts in real tests; this example focuses on correctness when all commands succeed. It **does not prove exactly-once under lost network responses** and does not replace failover testing.

### Evidence-Backed Test Logs

A good test records at least:

- `operationId`, client ID, key/tenant, command or script version.
- Invoke/response timestamps from a consistent clock, plus `OK`/`nil`/`QUEUED`/`EXEC`/error/timeout outcome.
- Before/after values, TTL/`PTTL`, script return codes, lock token states.
- Redis topology (standalone, Sentinel, Cluster), version, AOF/RDB, replication, and failover.
- When testing idempotency, event ID/payload hash and marker/source ledger state—never logging secrets.

Classify test outcomes as `PASS`, `FAIL`, or `INCONCLUSIVE` when commit evidence is lacking. Never translate a timeout into "command did not run" or blame Redis atomicity for double-counting before checking application retries.

## 12. Common Misconceptions and Corrections

| Misleading Statement | Accurate Interpretation |
| --- | --- |
| "Redis is single-threaded so my `GET` and `SET` are atomic together" | **Each command** has its own guarantee; another client can interleave **between them** |
| "Pipelining is faster so it's safer" | Pipelining cuts round-trips without adding transaction atomicity |
| "`MULTI/EXEC` gives SQL-style ACID rollback" | Non-interleaved during `EXEC`, yet runtime errors do not roll back prior succeeded commands |
| "A Lua error means nothing was written" | Earlier parts of the script may have written before the error |
| "`WATCH` is a lock holding the key" | `WATCH` is optimistic concurrency; conflicts abort `EXEC` without exclusive locking |
| "`INCR` can never double-count" | `INCR` is atomic per call; retries can increment multiple times for one event |
| "`SET NX PX` creates an absolute distributed mutex" | Leases carry TTL, replication/failover, and stale-worker risks; fencing may be needed |
| "Using the same hash tag makes all Cluster keys durable" | Same slot only enables supported multi-key operations |
| "`WAIT` for one replica gives strong consistency" | `WAIT` checks replication acknowledgments, not consensus commits |
| "A Redis transaction updates MongoDB simultaneously" | No; use canonical sources and outboxes/idempotent projections |
| "Attaching TTL right after `INCR` is fine" | Crashes between commands can create TTL-less counters |
| "1,000 passing runs prove zero concurrency bugs" | Need execution histories with an oracle, fault injection, version/topology awareness, and scoped claims |

## 13. Exercise: Cart, Rate Limiter, and Payment Order Processing

A Java e-commerce application uses:

- **MongoDB** as canonical source for `Order` and `PaymentOperation`.
- **Redis** to hold cart caches, request counters, a temporary lease, and daily paid-order counts for a fast dashboard.
- **Cassandra** for partitioned event history and **Neo4j** for recommendation relationships, updated downstream from source events.
- Standalone Redis in development, with replication/Sentinel or Redis Cluster in production.

Requirements:

1. Each tenant is allowed at most 100 cart-creation requests per 60-second window. Two concurrent requests at count 99 must not both pass.
2. A job holds an order-processing lock lease for a bounded time, yet must never use an expired lock to overwrite state confirmed by a newer worker.
3. An `OrderPaid(eventId)` event may replay multiple times due to publisher/consumer retries; the dashboard count must not double-count while the marker is valid, and long-term reconciliation is required.
4. If a client sends `EXEC` or `EVAL` and times out, the system must not assume none of the commands ran.
5. MongoDB committing an order and outbox does not mean Redis/Cassandra/Neo4j updated simultaneously.

**Tasks:**

1. Explain why `GET` then `INCR` or `GET` then `SET` in Java is unsafe under two contending requests even though each command is atomic.
2. Propose a Lua rate-limiter script that checks the limit and sets TTL in the same execution; distinguish fixed windows from sliding windows.
3. Compare `SET NX PX` and `WATCH/MULTI/EXEC` for leases vs. optimistic updates, stating when fencing tokens are needed at canonical MongoDB.
4. Use two Redis keys with an appropriate hash tag to write a deduplication script by `eventId`. State limits if the marker TTL expires or Redis fails over.
5. Design an API returning `ALLOWED`/`DENIED`/`UNKNOWN` on Redis timeout, choosing fail-open/fail-closed by service criticality and security; never equate timeouts with rate-limit rejections.
6. Build at least eight test cases covering `N-1` concurrent calls, pipeline disconnects, `MULTI` runtime errors, `WATCH` aborts, Lua errors after writes, failovers, lost responses, and event replays post-TTL.
7. Explain why payment policies require idempotency and conditional updates in canonical MongoDB rather than relying on a Redis counter or lease alone.

**Reference guidance:**

- For the rate limiter, Lua executes `GET → check → INCR → PEXPIRE` in one script pass. Validate inputs, key types, TTL/namespaces, and handle script errors; never mistake atomic execution for automatic rollback.
- `SET key token NX PX ttl` fits short leases, yet when old workers linger past TTL, source-side fencing/version checks must reject stale writes.
- `WATCH` fits when Java must read/compute before deciding an update, though transactions abort on concurrent changes; retries must re-read and stay bounded.
- `MULTI/EXEC` does not roll back runtime `INCR` errors or earlier succeeded `SET`s. Pipelining provides no transactions.
- `OrderPaid` consumers use `eventId` and slot-compatible markers to reduce duplicates, yet need retention and reconciliation; asynchronous Redis replication can lose markers/counters on failover.
- MongoDB owns canonical transactions/outboxes/operation IDs; Redis acts as cache or projection, while Cassandra/Neo4j update asynchronously with lag rather than sharing a transaction.

**Key takeaway:** **single-command atomicity** in Redis guarantees an operation is not interleaved by other commands within the executing node; it **does not automatically make** Java command sequences atomic, **provide full runtime-error rollback**, **stop duplicate retries**, or **replace durability or cross-store transactions**. Pick specialized atomic commands, `WATCH/MULTI`, Lua, or another business boundary per invariant, then verify behavior under real concurrency, timeouts, and failovers.
