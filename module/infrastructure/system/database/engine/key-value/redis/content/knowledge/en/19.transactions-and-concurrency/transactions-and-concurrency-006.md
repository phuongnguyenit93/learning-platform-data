# Handling Conflicts, Retry Limits, and Timeouts in Redis

## 1. Why Can Atomic Redis Operations Still Cause Conflicts?

Redis is a key-value data store used for caching, counters, queues, sessions, replication, and many Java services. Many single commands such as `INCR`, `HINCRBY`, `SET`, or `ZINCRBY` execute atomically in Redis. However, **a business workflow composed of multiple commands is not automatically atomic**.

Suppose product inventory is currently 1. Two requests, A and B, both try to order one item:

```text
Time          Request A                Request B              Redis
---------------------------------------------------------------------
T1            GET stock:42 -> 1                               1
T2                                     GET stock:42 -> 1        1
T3            Compute 1 - 1 = 0                               1
T4                                     Compute 1 - 1 = 0        1
T5            SET stock:42 0                                  0
T6                                     SET stock:42 0           0
```

In the end `stock:42 = 0`, yet **both requests may think they succeeded in purchasing**, even though there was only one item. This is a *lost update* or *check-then-act race*, not Redis executing a `SET` command halfway.

Similar bugs appear in:

- Changing an order status only when its current status is `PENDING`.
- Decrementing quotas, reserving seats, or limiting concurrent login sessions.
- Updating a JSON String via a `GET → parse → SET` cycle.
- Reading `ZSCORE` and writing back a score with `ZADD` while multiple clients edit concurrently.
- Scheduling retry jobs or extending TTLs across multiple steps.

To solve this, combine **conflict prevention mechanisms**, **bounded retry policies**, **sensible timeouts**, and **idempotency**. Retrying incorrectly can do more harm than returning an error.

**After this lesson, you will be able to:**

1. Distinguish data conflicts, execution errors, network errors, and indeterminate outcomes.
2. Perform optimistic locking with `WATCH`/`MULTI`/`EXEC`.
3. Choose atomic commands or Lua/Redis Functions when read–modify–write round trips are unnecessary.
4. Design `maxAttempts`, exponential backoff, jitter, and an **overall deadline** for retries.
5. Distinguish Redis client timeouts from business deadlines and blocking commands.
6. Handle situations where a command may already have been applied but the client lost the response.
7. Apply these principles to Java Lettuce, Redis Cluster, and real-world systems.

## 2. Classify the Situation Before Deciding to Retry

Not every failure is worth retrying.

| Situation | Typical Sign | Should You Retry? |
| --- | --- | --- |
| **Optimistic locking conflict** | `EXEC` did not run because a `WATCH`ed key was modified. | Can retry the **entire** operation after reading the fresh state, up to a limit. |
| **Business precondition failed** | Inventory is already 0; order is no longer `PENDING`. | Usually **do not retry**; return the appropriate business outcome. |
| **Syntax/data-type error** | `WRONGTYPE`, invalid number, unsupported command. | Do not retry unchanged; fix inputs or data model. |
| **Transient overload** | Brief connection error, failover, or high-load condition. | Bounded retry with backoff; evaluate operation safety first. |
| **Client timeout after sending command** | No reply received within timeout. | **Uncertain whether the command ran**; never blindly retry non-idempotent commands. |
| **Routing error in Cluster** | `MOVED`, `ASK`, `CROSSSLOT`, topology changes. | Cluster-aware clients can handle redirects; `CROSSSLOT` from bad design will not self-heal. |
| **Error after one command in transaction ran** | One reply inside `EXEC` is an error. | Do not assume full rollback; verify state before acting further. |

The key distinction is between **having proof Redis did not write** and **not knowing whether Redis wrote**. If `EXEC` returns an abort due to WATCH, the client knows the transaction's commands **were not executed**. If the socket drops right after sending `EXEC`, the client **does not know** whether the transaction committed.

## 3. What Do Redis Transactions Guarantee and Not Guarantee?

Redis uses the commands:

```redis
MULTI
SET lab:tx:status APPROVED
INCR lab:tx:updates
EXEC
```

Commands after `MULTI` are placed into a queue; `EXEC` runs them sequentially without allowing other clients' commands to interleave between commands of the running transaction.

**Guarantees to remember:**

- Commands in the transaction execute in the order queued.
- Commands from other clients cannot interleave **between** commands inside `EXEC`.
- `WATCH` provides an optimistic check that watched keys were not modified between being watched and `EXEC`.

**Things you must not assume:**

- `MULTI`/`EXEC` **has no SQL-style rollback** if a command fails at runtime. Other commands may already have run or continue running.
- `MULTI`/`EXEC` does not turn changes in SQL, Kafka, HTTP, or other systems into a distributed transaction.
- `MULTI` does not prevent lost updates if the client ran `GET` **before** the transaction and used stale data in `SET`.
- Receiving a reply from Redis does not mean the change is durable across all replicas and disks.

### Queue-Time Errors vs. EXEC-Time Errors

If a command has a syntax error or cannot be queued, modern Redis flags the transaction as errored and `EXEC` refuses to execute it. **However, if commands were validly queued and then fail at execution time**—such as operating with the wrong type on a key—the transaction does not automatically undo other commands.

Illustrative example on test keys:

```redis
SET lab:tx:string "abc"
MULTI
INCR lab:tx:counter
LPUSH lab:tx:string "item"
EXEC
```

`LPUSH` on a String can return `WRONGTYPE` **inside the EXEC reply**, while `INCR` on `lab:tx:counter` may have succeeded. Therefore you must **inspect every reply of the transaction**, rather than assuming all succeeded just because `EXEC` returned data.

## 4. WATCH: Detecting Key Changes Before Writing

`WATCH` implements optimistic locking by monitoring keys. If a monitored key is modified before `EXEC`, Redis **cancels execution of the commands in the transaction**.

```redis
WATCH key1 [key2 ...]
```

Basic flow:

```text
Client A                         Redis                          Client B
   |                               |                                |
   |---- WATCH stock:42 ---------->|                                |
   |---- GET stock:42 ------------>|                                |
   |<--- "1" ----------------------|                                |
   |                               |<------ SET stock:42 0 ---------|
   |---- MULTI ------------------->|                                |
   |---- SET stock:42 0 ---------->| (QUEUED)                       |
   |---- EXEC -------------------->|                                |
   |<--- nil (aborted) ------------|                                |
   |                               |                                |
   +-- Re-read data; do not        |                                |
       report order success        |                                |
```

In this case, `EXEC` does not execute Client A's `SET`; the client must **restart from `WATCH` and `GET`**. Never reuse the previously read `"1"` to keep writing.

**WATCH is bound to the Redis connection**, not a global Java variable and not an exclusive lock on the key. It **does not block** Client B from writing; it only lets Client A detect that a change happened and avoid executing a transaction based on stale data.

Under modern Redis semantics, modifications to a watched key—including updates, deletions, expiration, or eviction—can abort the transaction. For key expiration, behavior was adjusted starting in Redis **6.0.9**; verify version behavior if operating very old Redis instances.

## 5. Step-by-Step Correct Optimistic Update Flow

Suppose you want to transition an order status from `PENDING` to `APPROVED` only if the current status is still `PENDING`.

**Step 1 — Watch then read:**

```redis
WATCH lab:order:42:status
GET lab:order:42:status
```

If the result is `PENDING`, proceed. Otherwise, return the appropriate error/business branch and call `UNWATCH` if not running a transaction.

**Step 2 — Queue the change:**

```redis
MULTI
SET lab:order:42:status APPROVED
EXEC
```

If `EXEC` succeeds and replies are valid, the status transitions. If `EXEC` is aborted by WATCH, **do not change status**, check the retry budget, and re-read from the start.

### Practicing Conflicts with Two redis-cli Sessions

Separate initialization:

```redis
SET lab:tx:race PENDING
```

**Terminal A:**

```redis
WATCH lab:tx:race
GET lab:tx:race
```

**Terminal B (before A calls EXEC):**

```redis
SET lab:tx:race CANCELLED
```

**Terminal A:**

```redis
MULTI
SET lab:tx:race APPROVED
EXEC
GET lab:tx:race
```

Expected outcome: `EXEC` reports the transaction aborted (typically **nil** in redis-cli), and the status remains `CANCELLED`. Terminal A **must not** unconditionally resend `SET APPROVED`.

### WATCH, UNWATCH, and DISCARD

- `UNWATCH` stops watching keys when the application decides not to proceed with a transaction.
- `EXEC` or `DISCARD` ends the transaction and releases corresponding WATCH state.
- `DISCARD` is used when `MULTI` has been entered but you want to cancel the queue **before** `EXEC`.
- Never reuse a connection left in an unknown WATCH/MULTI state for another request; after network errors/timeouts, close or reset the connection per client guidance.

If using a connection pool, a single request must have **exclusive use of one connection** from `WATCH` through `EXEC`/`UNWATCH`. Never share the same synchronous Redis connection across multiple threads running interleaved WATCH transactions.

## 6. When Is Retrying Right and When Must You Stop?

A retry is only justified when three conditions hold:

1. **The cause can resolve itself:** the key was modified by another client and retrying on the new state remains valid.
2. **The prior attempt had a clear outcome:** transaction abort was confirmed, or the operation is designed to be idempotent for safe retry.
3. **Budget remains:** neither max attempts nor the overall deadline has expired.

Example processing flow for an optimistic update:

```text
ATTEMPT
  -> WATCH
  -> READ + VALIDATE business condition
       - condition false -> STOP: BUSINESS_REJECTION
  -> MULTI / WRITE / EXEC
       - EXEC succeeded -> STOP: SUCCESS
       - EXEC aborted by WATCH -> BACKOFF and RETRY from WATCH
       - EXEC returned command error -> STOP/RECONCILE, do not assume rollback
       - client timed out after send -> STOP: UNKNOWN_OUTCOME or verify safely
```

**Do not retry a transaction rejected by business rules.** If quota is exhausted, waiting 10 ms and resending the same request will not create quota; it only adds load. Only when the business logic itself models waiting for quota replenishment (e.g., scheduled refills) should you switch to a queue or wait policy.

### Application-Layer Decision Table

| Attempt Outcome | Recommended Action |
| --- | --- |
| `EXEC` aborted due to WATCH | Re-read, backoff with jitter, and retry within budget. |
| Business condition not met | Stop and return business error; do not run futile transactions. |
| Syntax error, WRONGTYPE, validation error | Stop and fix root cause; do not retry unchanged. |
| Timeout before proof of command send | May retry per transport policy; do not assume it definitely was not sent. |
| Timeout/disconnect **after sending** writes or EXEC | Outcome unknown; rely on idempotency / reading reliable state before deciding. |
| Redis undergoing failover | Reconnect/refresh topology if supported, bound retries, and assess write safety. |
| Deadline or maxAttempts exhausted | Stop, return appropriate overload/conflict error, and record metrics. |

## 7. Limiting Retries: maxAttempts Means No Infinite Retries

When 100 requests contend on a hot key, immediate retries can turn 100 requests into thousands of reads and aborted `EXEC`s. This drives up Redis load, p99 latency, busy connections, and error rates—a **retry storm**.

A pragmatic policy uses two independent limits:

```text
maxAttempts = 5                 # Up to 5 executions total, including the initial attempt
overallDeadline = 500 ms       # Total budget from start to stop
```

These numbers are **examples only**; choose them based on SLOs, round trips, network latency, and business value. If 500 ms elapses after the second attempt, **do not force all five attempts**. If five attempts finish in 100 ms, **do not continue just because deadline remains**.

Attempt counting must be consistent:

```text
attempt = 1  (initial attempt)
attempt = 2  (first retry)
...
attempt = 5  (final attempt)
```

Do not confuse `maxRetries=5` (usually 1 initial + 5 retries) with `maxAttempts=5` (5 **total**). In Java libraries, option names and counting conventions differ; read your client's contract.

### Splitting the Budget Across Layers

An API request may traverse:

```text
HTTP reverse proxy -> Java API -> Redis client -> Redis server
```

If the proxy allows 800 ms total, yet each Redis client attempt has a 1,000 ms timeout and five retries, the HTTP client may cancel the request while Java continues burning resources. Establish an **end-to-end deadline** and cap each individual Redis operation below the remaining time.

Rule: `attemptTimeout <= remainingDeadline`, while reserving budget for processing and returning the response. Never stack uncoordinated retry layers; if HTTP gateway, Java SDK, and Redis client each retry three times, actual traffic can multiply rapidly.

## 8. Exponential Backoff and Jitter to Reduce Collisions

After `EXEC` aborts due to WATCH, retrying immediately often makes contending clients **collide again**. Backoff spaces attempts apart.

A common formula:

```text
capForAttempt = min(maxBackoff, baseDelay × 2^(attempt - 1))
sleep = random(0, capForAttempt)      # Full jitter
```

Example with `baseDelay = 10 ms`, `maxBackoff = 160 ms`:

| Failed Attempt | Backoff Cap | Random Delay Range |
| --- | ---: | --- |
| 1 | 10 ms | 0–10 ms |
| 2 | 20 ms | 0–20 ms |
| 3 | 40 ms | 0–40 ms |
| 4 | 80 ms | 0–80 ms |
| 5 | 160 ms | 0–160 ms |

**Full jitter** reduces the chance that multiple clients wake up at the same instant. For latency-sensitive APIs, some systems use equal jitter or decorrelated jitter; pick based on metrics rather than assuming one variant is universally optimal.

Notes:

- **Do not sleep after the final attempt** when no further retry will occur.
- Delays must **be clamped by the remaining deadline**, never sleeping past the overall request timeout.
- Never keep `WATCH` or a transaction open during backoff. After an aborted `EXEC`, finish the attempt before waiting.
- Never hold a pooled Redis connection just to call `Thread.sleep` if you can return the connection to the pool or acquire a connection per attempt.
- In reactive systems, avoid `Thread.sleep` on event-loop threads; use the framework's async scheduler/timer.

Backoff **reduces collisions**, not the underlying design problem of an overly hot key with extreme contention. If most requests still abort, revisit the data structures and write architecture.

## 9. Timeouts: Three Different Clocks

**Timeout** is not a single number.

| Time Type | When Does It Start/End? | Characteristics |
| --- | --- | --- |
| **Connection timeout** | Time to establish TCP/TLS connection. | Does not reflect how long a transaction runs on an already-open connection. |
| **Command timeout** | Time the client waits for a Redis command reply. | Expiring does not prove the server failed to execute the command. |
| **Business deadline** | Total time allotted for a request/workflow. | Must encompass all attempts, backoff, Java processing, and other round trips. |

Example:

```text
Overall deadline: 500 ms

Attempt 1: WATCH + GET + EXEC  ---- 65 ms -> CONFLICT
Backoff                         ----  8 ms
Attempt 2: WATCH + GET + EXEC  ---- 78 ms -> CONFLICT
Backoff                         ---- 19 ms
Attempt 3: WATCH + GET + EXEC  ---- 75 ms -> SUCCESS
Java validation/response        ---- 20 ms

Total = 265 ms, within deadline.
```

If a command times out midway, the client must not assume the transaction rolled back. An `EXEC` may have completed while the reply arrived too late or was lost due to a broken connection.

### Blocking Commands Are a Special Case

Blocking commands like `BLPOP`, `BRPOP`, `XREAD BLOCK`, or `BZPOPMIN` exist to **wait for data**. The Redis command's timeout argument differs from the Java client's command timeout. If the server is asked to block for 30 seconds while the Java client times out after 2 seconds, the caller will fail earlier than intended.

This is not a way to hold `WATCH` or stretch a transaction while waiting for business conditions. For queues, set blocking timeouts appropriately, manage dedicated blocking connections separately, and handle controlled shutdown/closing.

## 10. Timeout After a Write Command: Uncertain Outcomes

Suppose a client sends:

```redis
INCR billing:requests
```

and the connection drops before receiving the result:

```text
Java                    Network                    Redis
 | --- INCR key ---------->|-------------------------->|
 |                         |                    counter incremented by 1
 |<------ reply lost ------X<--------------------------|
 | timeout                 |                           |
```

If Java automatically retries `INCR`, the counter **can increment twice**. Redis `INCR` is atomic, but not **idempotent** across repeated requests.

### Outcome Classifications

- **Confirmed success:** received a valid reply and verified needed state.
- **Confirmed conflict/abort:** `EXEC` reported WATCH abort; queued commands did not run.
- **Confirmed business rejection:** read state, found condition unmet, sent no write.
- **Unknown outcome:** sent or may have sent a write operation without knowing if the server executed it.

For an **unknown outcome**, never label it "failed, definitely unwritten" without verification. Return an appropriate status to the caller, record trace/operation IDs, reconcile, or enforce idempotency.

**Re-reading a value is not always enough to know which request wrote it.** If two valid requests can both set `status=APPROVED`, reading back `APPROVED` does not prove your request was the one that succeeded. Business logic needs distinct IDs or audit trails to tell writers apart.

## 11. Idempotency: The Foundation for Safe Retries

An operation is idempotent when resending **the same request** causes no additional business effect beyond the first successful execution.

Examples:

| Operation | What Can Repeating Do? | Guidance |
| --- | --- | --- |
| `SET key "APPROVED"` | Final value stays `APPROVED` but can alter TTL/other hooks. | Nearly value-idempotent; insufficient for workflows outside Redis. |
| `INCR key` | Increments again every time. | Non-idempotent; requires request ID / dedup. |
| `LPUSH queue job` | Can enqueue duplicate jobs. | Use event IDs and business deduplication. |
| `HINCRBY quota used 1` | Increments again every time. | Must manage retries for billing/quota operations. |
| `SADD members user:42` | Adding the same member repeatedly does not grow the Set. | Membership-idempotent, does not cover other side effects. |

### Designing a Request ID

The application assigns one stable `operationId` to **one** business action, e.g., `approve:order-42:req-abc`. Retry attempts must **reuse the same operationId**, never generate a fresh ID per attempt.

A typical design:

```text
Client -> (operationId, payload) -> Redis/service

If operationId already processed:
    return stored outcome or verifiable existing state
If not:
    check conditions
    apply change and record receipt/dedup marker in the same atomic unit
    return result
```

**Merely calling `SET dedup:key 1 NX EX 300` followed by `INCR` as a second command is not safe exactly-once processing.** If the process crashes between the two steps, the marker exists while the effect was not applied; reversing the order risks applying the effect twice if the process crashes before setting the marker.

For multi-step actions, consider transactions/scripts that check and record state **within the same Redis instance**, or database idempotency backed by unique constraints. Redis Lua/scripts are atomic relative to other clients, yet **do not roll back executed commands if a later runtime error occurs**; validate fail-prone operations beforehand.

Marker TTLs must cover the retry window and any potential late duplicates. **Expiring a marker too early** lets an old request execute again. Never claim "exactly-once" solely because of a Redis lock or a TTL marker.

## 12. When to Choose Atomic Commands, WATCH, or Lua/Redis Functions?

Before writing multi-command logic with complex retries, check whether Redis already offers **one command expressing the invariant**.

| Need | Preferred Approach | Reason |
| --- | --- | --- |
| Increment an integer counter | `INCR`/`INCRBY`, `HINCRBY`. | Single command, avoids `GET→SET` lost updates. |
| Add to Sorted Set score | `ZINCRBY`. | Adjusts score in one Redis operation. |
| Write only if key does not exist | `SET key value NX`. | Condition check and write on server in one command. |
| Update state if old value matches | `WATCH` + `GET` + `MULTI`/`EXEC`, or script/CAS where appropriate. | Protects read–modify–write. |
| Check multiple fields then update key(s) | Lua/Redis Functions or WATCH transaction. | Moves check and write to server, reducing races; must handle errors properly. |
| Transactions spanning SQL and Redis | Source of truth + outbox/saga/idempotency. | Redis transactions do not cover SQL. |

### Lua Example: Check and Update One Key

To change status from `PENDING` to `APPROVED`, a simple script can combine checking and writing:

```lua
-- KEYS[1] = order status key
-- ARGV[1] = expected status
-- ARGV[2] = new status
local current = redis.call('GET', KEYS[1])
if current ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 1
```

Redis CLI invocation with one-line Lua:

```redis
SET lab:order:lua PENDING EX 300
EVAL "local s=redis.call('GET',KEYS[1]); if s~=ARGV[1] then return 0 end; redis.call('SET',KEYS[1],ARGV[2],'KEEPTTL'); return 1" 1 lab:order:lua PENDING APPROVED
```

The script executes atomically relative to other Redis clients, with no gap between `GET` and `SET`. On Redis versions supporting `KEEPTTL`, the script preserves the key's existing expiration.

**However:** if the client loses the reply right after sending `EVAL`, the outcome can still be uncertain. This script returns `0` both when another request already transitioned the status **and** when your own prior request succeeded. Distinguishing individual operations requires dedicated receipts/idempotency.

Long scripts or large loops can block Redis and raise latency for other clients. In Redis Cluster, keys accessed by a script must be declared and routed according to slot rules; never dynamically construct unexpected key names inside the script.

## 13. Distributed Locks Do Not Replace Concurrency Control

Sometimes systems choose a lock:

```redis
SET lab:lock:order:42 token-unique NX PX 5000
```

`NX` creates the lock only if absent; `PX` sets a 5-second lease to avoid holding the lock forever if the process dies. Still, this does **not** guarantee every operation is safe:

- The lock holder can hit a GC pause longer than 5 seconds. The lease expires, another client acquires a new lock, and the old client wakes up and writes anyway.
- Deleting the lock unconditionally with `DEL key` can delete **someone else's lock** if the old lease expired and was re-acquired.
- You must compare your own token before deleting, using a verified atomic script/primitive.
- If an external resource needs strict protection, you may need a **fencing token**/version checked by the target resource itself, rather than trusting a Redis lease alone.

Distributed locks and retries should enforce a **lock acquisition timeout**, lease duration, overall wait cap, and release path on every branch. If all requests continuously wait on one hot lock, the architecture risks becoming a bottleneck.

Do not use a lock when a single `HINCRBY` or `ZINCRBY` already solves the problem. Locks add round trips, complex failure modes, and operational overhead.

## 14. Redis Cluster, Failover, and Write Durability

### Transactions in Cluster

Redis Cluster partitions keys across **hash slots**. Multi-key transactions or scripts must satisfy same-slot constraints per deployment mechanism and version. Example:

```text
order:{42}:status
order:{42}:revision
order:{42}:receipt:req-abc
```

Hash tag `{42}` places these keys in the same slot. However, if every key system-wide shares one tag, load concentrates on a single primary. Slot design must balance **atomicity** and **load distribution**.

`CROSSSLOT` signals that your key/transaction model needs fixing, not a transient error to retry repeatedly. `MOVED`/`ASK` during topology changes should be handled by a cluster-aware client. During server failover, never assume a write's outcome is certain after a timeout or connection switch.

### Client Success Does Not Equal Universal Durability

Redis replication is typically **asynchronous**. A write/transaction acknowledged by the primary may not yet be applied by a replica when a failure strikes. Commands like `WAIT` and `WAITAOF` (where supported) can raise replication/persistence acknowledgment levels per their contracts, yet **do not turn Redis into a distributed transaction system guaranteed never to lose data under every failure**.

For monetary balances, core inventory, or mandatory audit logs, identify a data store meeting durability requirements alongside RPO/RTO, idempotency, and recovery playbooks. Redis can serve as cache, coordinator, or workflow component rather than an assumed infallible ledger.

## 15. Java Lettuce: Bounded WATCH Transaction Retries

Example using synchronous Lettuce with a String key holding order status. Each attempt uses **its own connection** so WATCH/MULTI state is not interleaved by other operations; `RedisClient` is reused. In production, use a dedicated transaction connection pool instead of opening a fresh connection per attempt.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class WatchRetryExample {
    enum Outcome { UPDATED, PRECONDITION_FAILED, CONFLICT_EXHAUSTED }

    static Outcome approve(RedisClient client, String key)
            throws InterruptedException {
        final int maxAttempts = 5;
        final long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(500);

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (System.nanoTime() >= deadline) {
                return Outcome.CONFLICT_EXHAUSTED;
            }

            // Connection must be dedicated to the full WATCH -> EXEC flow.
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                var redis = connection.sync();
                redis.watch(key);
                String current = redis.get(key);

                if (!"PENDING".equals(current)) {
                    redis.unwatch();
                    return Outcome.PRECONDITION_FAILED;
                }

                redis.multi();
                redis.set(key, "APPROVED");
                TransactionResult txResult = redis.exec();

                if (!txResult.wasDiscarded()) {
                    // Only a single SET command was queued in this example.
                    Object setReply = txResult.get(0);
                    if (!"OK".equals(String.valueOf(setReply))) {
                        throw new IllegalStateException(
                                "Unexpected EXEC reply: " + setReply);
                    }
                    return Outcome.UPDATED;
                }
                // EXEC aborted by WATCH: this attempt's SET was not executed.
            }

            if (attempt == maxAttempts) break;

            long remainingMs = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());
            if (remainingMs <= 0) break;

            // Full jitter: cap grows with attempt, capped at 80 ms.
            long capMs = Math.min(80L, 10L << (attempt - 1));
            long sleepMs = ThreadLocalRandom.current()
                    .nextLong(Math.min(capMs, remainingMs) + 1);
            Thread.sleep(sleepMs);
        }
        return Outcome.CONFLICT_EXHAUSTED;
    }

    public static void main(String[] args) throws InterruptedException {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try {
            // Use a test Redis instance and seed the key in a separate setup step.
            System.out.println(approve(client, "lab:order:42:status"));
        } finally {
            client.shutdown();
        }
    }
}
```

**Key points of this example:**

- `maxAttempts` and `deadline` are checked independently.
- When the condition is no longer `PENDING`, stop immediately and call `UNWATCH`; never overwrite blindly.
- Retry **only** when `EXEC` returns discarded due to WATCH; never automatically retry arbitrary exceptions.
- `WATCH`/`GET`/`MULTI`/`EXEC` execute on a single connection, never shared with other requests.
- `Thread.sleep` sits strictly between attempts with jitter; no Redis connection is held while waiting.
- If the Redis client throws a timeout/connection error while sending/reading `EXEC`, the exception **propagates out** rather than being treated as a conflict and retried. The caller must handle **unknown outcomes** separately.

This is an educational example illustrating the mechanism, not a complete approval workflow: it omits operation IDs, auditing, SQL, notifications, and other durability measures. `CONFLICT_EXHAUSTED` denotes exhausted attempts/deadline, not a business-rule rejection by Redis.

### In Reactive Systems

Never run `Thread.sleep` loops on Netty event-loop or reactor threads. Use conditional backoff/jitter retry operators, propagated request deadlines, and appropriate schedulers. Never configure a retry operator to catch every `Throwable` and resend an `INCR` that may already have been applied.

## 16. API Design and Observing Contention

A service can distinguish outcomes at the HTTP/API layer:

| Internal Outcome | Suggested API Response | Why |
| --- | --- | --- |
| Confirmed commit success | 200/204 or appropriate business status. | Clear outcome. |
| Precondition no longer valid | 409 Conflict or 412 Precondition Failed per contract. | Caller needs to re-read/display fresh state. |
| Repeated WATCH conflicts up to limit | 409/503 per policy; `Retry-After` if overloaded. | Avoids holding requests indefinitely. |
| Redis unavailable | 503 or corresponding infrastructure error. | May retry later, only under a safe policy. |
| Unknown outcome after sending write | "Pending verification" status / operation ID or defined error. | Never claim confirmed success/failure without proof. |

Exact HTTP status codes depend on product contracts; there is no single universal mapping from `EXEC` aborts to every API.

### Metrics to Record

- `redis_transaction_attempts_total`: total attempts, including the initial one.
- `redis_watch_conflicts_total`: `EXEC` aborts due to WATCH.
- `redis_retry_exhausted_total`: requests exhausting retry/time budget.
- `redis_unknown_outcome_total`: writes with lost replies requiring reconciliation.
- `redis_command_timeout_total`: timeouts by command type.
- `redis_transaction_duration_seconds`: latency from attempt start to outcome.
- `redis_request_deadline_exceeded_total`: requests exceeding overall deadline.
- `redis_hot_key_conflict_rate`: aggregated conflict ratio by key group/tenant without leaking sensitive keys.

Cross-reference application metrics with Redis `INFO commandstats`, Redis latency, CPU, and connection counts. `INFO commandstats` alone does not reveal business causes of per-key WATCH conflicts; client instrumentation is needed.

### Diagnosing High Contention

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `EXEC` aborts spike with traffic | Too many writers mutating one key. | Check if a single atomic command suffices; consider sharding or write queuing. |
| Many retries without throughput gain | Retry storm, hot key, or too-short deadline. | Lower attempts, add jitter, apply admission control. |
| High p99 while Redis CPU is low | Multiple round trips, network RTT, connection pool wait. | Measure WATCH/GET/EXEC and pool wait; move logic server-side when appropriate. |
| Timeout even though data updated | Delayed/lost reply or too-tight client timeout. | Handle unknown outcomes, enforce idempotency, align timeouts to SLO. |
| Data modified despite transaction error | Runtime error in EXEC did not roll back prior commands. | Inspect every reply and repair per invariant; validate before writing. |
| Wrong state after failover | Write not replicated/persisted as assumed. | Review durability/recovery config; establish authoritative source of truth. |

## 17. Verifiable Hands-On Exercises

Run only on a test Redis instance using `lab:` keys. For each exercise, **write down the expected output and error category** before running it.

### Exercise A — Lost Update Without WATCH

Setup:

```redis
SET lab:exercise:stock 1
```

Open two clients. Have both read `GET lab:exercise:stock` before either writes, then have both execute `SET lab:exercise:stock 0`. Explain why both believe they reserved one unit even though the final value is 0. State the difference between a lost update and a non-atomic `SET` command.

### Exercise B — WATCH and Transaction Abort

Setup:

```redis
SET lab:exercise:approval PENDING
```

Client A calls `WATCH` and `GET`; Client B runs `SET lab:exercise:approval CANCELLED`; Client A runs `MULTI`, `SET ... APPROVED`, `EXEC`. Expected outcome: A's transaction **does not execute**, and status remains `CANCELLED`.

Then repeat on a fresh key without Client B intervening. `EXEC` should commit; contrast the two `EXEC` reply formats.

### Exercise C — Runtime Error Inside EXEC

```redis
SET lab:exercise:type "abc"
MULTI
INCR lab:exercise:counter
LPUSH lab:exercise:type value
EXEC
GET lab:exercise:counter
```

Explain why `INCR` can succeed even though `LPUSH` reports `WRONGTYPE`. From this, explain why a Redis transaction must not be treated like a SQL transaction with rollback.

### Exercise D — Backoff and Deadline

Suppose `maxAttempts=4`, deadline = 250 ms. A request experiences:

```text
attempt 1: 60 ms -> WATCH conflict
sleep 1:   15 ms
attempt 2: 70 ms -> WATCH conflict
sleep 2:   25 ms
attempt 3: 90 ms -> WATCH conflict
```

Total elapsed is already **260 ms**. Should attempt 4 run? Why or why not? If the next calculated backoff is 40 ms while only 10 ms remain before deadline, what should the policy do?

### Exercise E — Ambiguous Timeout

Suppose `INCR billing:requests` was executed by the server but the reply was lost. Java times out and the HTTP gateway resends the same request.

1. If `INCR` retries unconditionally, how does the counter change?
2. Why doesn't `INCR` atomicity solve idempotency?
3. Propose an `operationId`, receipt/dedup store, and matching atomic update unit.
4. If the dedup marker TTL expires before the gateway retries, what happens?
5. When both SQL and Redis exist, which system acts as the source of truth?

### Exercise F — Comparing WATCH, Scripts, and Atomic Commands

Design three features:

- Increment a user's total visits.
- Transition `PENDING → APPROVED` only if the current status is still `PENDING`.
- Record an order placement and emit an event to another system.

Choose `INCR`/`HINCRBY`, `WATCH`, or Lua/Redis Functions, plus the corresponding idempotency/outbox mechanism. Explain why a Redis script cannot turn HTTP/SQL calls into an atomic distributed transaction.

### Self-Assessment Questions

1. Why can `GET` followed by `SET` lose updates even though each Redis command is atomic?
2. Does `WATCH` lock a key against other clients, or only detect modifications?
3. When `EXEC` aborts due to WATCH, can you reuse the value read by `GET` from the previous attempt?
4. What is the difference between a queue-time error before `EXEC` and a runtime error inside `EXEC`?
5. When a business condition is already false, what good does retrying do?
6. How does `maxAttempts` differ from `maxRetries`?
7. Why do you need both a maximum attempt count **and** an overall deadline?
8. What phenomenon across multiple clients does full jitter mitigate?
9. Does a command timeout prove that an `INCR` operation did not run?
10. Why are `SET dedup NX` followed by `INCR` as two separate commands not true exactly-once?
11. Why are `DISCARD`/`UNWATCH` and holding a dedicated connection important?
12. What risks arise when a distributed lock lease expires while the lock holder is still running?
13. What does Redis Cluster require if a transaction must touch multiple keys?
14. Is a write acknowledged by the primary guaranteed to be durably persisted on every replica and disk?
15. When WATCH conflicts happen continuously on a hot key, what should the long-term strategy be?

## 18. Conclusion

**Handling conflicts in Redis starts with choosing the right atomic unit**: use `INCR`/`HINCRBY`/`ZINCRBY` whenever possible; use `WATCH` + `MULTI`/`EXEC` for optimistic read–modify–write; and consider Lua/Redis Functions when checking and writing on the server is needed. `WATCH` does not lock data—it causes `EXEC` to abort upon concurrent changes, so every retry must **re-read from the start**.

A safe retry policy requires **error classification**, `maxAttempts`, an overall deadline, exponential backoff, and jitter. Never retry business rejections or programming bugs that cannot self-resolve. Above all, **a timeout after sending a command does not mean the operation did not run**: for non-idempotent commands, use operation IDs, deduplication/reconciliation, and an authoritative data source.

In Java applications running against Redis Cluster, keep `WATCH`/`EXEC` on a dedicated connection, inspect every reply, design appropriate hash slots, and measure contention plus p95/p99 latency. Redis atomicity **does not automatically provide SQL-style rollback, absolute durability, or cross-system exactly-once semantics**. Sound design must encompass concurrency control, recovery, TTL behavior, and the responsibilities of the primary source of truth.

### References

- Redis Docs — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).
- Redis command reference — [WATCH](https://redis.io/docs/latest/commands/watch/), [MULTI](https://redis.io/docs/latest/commands/multi/), [EXEC](https://redis.io/docs/latest/commands/exec/), [DISCARD](https://redis.io/docs/latest/commands/discard/).
- Redis command reference — [SET](https://redis.io/docs/latest/commands/set/), [EVAL](https://redis.io/docs/latest/commands/eval/), [WAIT](https://redis.io/docs/latest/commands/wait/).
