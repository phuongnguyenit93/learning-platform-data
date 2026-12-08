# Distributed Locking with SET NX PX and Owner Tokens in Redis

When a Java application runs multiple instances, a `synchronized` block or `ReentrantLock` only protects threads **within the same process**. Two pods can execute the same task against a shared resource even though each pod locked locally. Redis can act as a lightweight coordination point by storing a lock key with an automatic expiration, yet you must understand exactly what this lock guarantees and where it fails.

This lesson belongs to the **Application Patterns** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Knowledge of Strings, TTL, atomic commands, Lua scripts, Java clients, replication, and Redis Cluster combines into the **lease-based distributed lock** pattern: acquiring a lock via `SET key token NX PX milliseconds`; releasing via **compare-token-then-delete**; and bounding ownership duration with a TTL.

After this lesson, learners will be able to:

- Explain the difference between a local mutex, a distributed lock, and a time-bounded lease.
- Explain the exact semantics of `NX`, `PX`, owner tokens, and atomic release.
- Write Java/Spring Data Redis code to attempt acquisition, handle contention, and safely release locks.
- Identify failures caused by timeouts, work outlasting the TTL, JVM pauses, Redis failovers, or client disconnects.
- Evaluate when a Redis lock suffices as best-effort coordination and when a **fencing token** or stronger consistency mechanism is required.

## 1. The Problem: Multiple Instances Processing One Resource

Suppose a Java service has four instances. All run a job recomputing the `catalog:summary` cache every 30 seconds. If all run together, every instance queries the database, computes, and writes the same Redis key. The result might still be correct, yet the system wastes 4× I/O; when a step invokes a billable API or mutates data, duplicate execution creates business side effects.

```mermaid
flowchart TD
    A["Instance A"] -->|"SET lock NX PX"| R["Redis"]
    B["Instance B"] -->|"SET lock NX PX"| R
    C["Instance C"] -->|"SET lock NX PX"| R
    R -->|"OK: A holds lease"| W["A executes task"]
    R -->|"nil: B/C did not acquire"| S["B/C skip or retry boundedly"]
    W --> U["Compare owner token then DEL"]
    U --> R
```

To evaluate the design, distinguish three goals:

| Goal | Meaning | Level a Single-Primary Redis Lock Can Support |
|---|---|---|
| **Mutual exclusion while lease is valid** | Two `SET ... NX` calls cannot both succeed concurrently on the same key at one primary. | Yes, when operations hit the same primary and state is not lost. |
| **Self-recovery if owner crashes** | When the holding process dies, the lock expires so another process can acquire it. | Yes, via TTL/lease; account for recovery delay and the chance an old process resumes. |
| **Never having two tasks cause conflicting side effects** | Even across JVM pauses, network drops, failovers, rollbacks, or operations outside Redis. | **Cannot be inferred from `SET NX PX` alone.** Needs safeguards at the target resource, such as fencing/versioning or authoritative transactions. |

Redis locks fit **reducing duplicate execution of repeatable work**. For account balances, financial settlements, inventory, or non-repeatable state transitions, enforce correctness at the business system itself.

## 2. SET NX PX Syntax and Lease Semantics

Core syntax:

```redis
SET lock:catalog:summary "unique-owner-token" NX PX 15000
```

| Part | Role |
|---|---|
| `lock:catalog:summary` | Key name representing **one resource**, consistent across all instances. |
| `unique-owner-token` | A fresh random token per **acquisition attempt**, identifying that specific ownership instance. |
| `NX` | Set only if the key does not exist; performs atomic lock contention at Redis. |
| `PX 15000` | Sets a 15,000-millisecond lifetime atomically alongside `SET`; upon expiry, Redis can drop the key. |

Redis returns:

- `OK`: lock acquired on the primary receiving the command.
- `nil`: key already exists, lock not acquired; the application can skip or retry boundedly.
- Connection error/timeout: **uncertain whether the command was applied**. Redis may have persisted `SET` while the client lost the reply.

Never split into `SETNX` followed by `PEXPIRE` as two separate commands:

```text
SETNX key owner  → succeeds
Process crashes right here
PEXPIRE key 15000 → never called
```

The lock could then remain indefinitely unless deleted externally. `SET key token NX PX ttl` combines conditional creation and TTL in **one atomic command**, eliminating this gap.

### 2.1. How to Choose the Token?

The token must be **unpredictable and never reused**, such as a fresh UUID v4 generated per `tryAcquire` using a suitable random source. The main goal is preventing two ownership leases from sharing a value, stopping an old holder from accidentally deleting a newer holder's lock.

Do not use:

```text
"locked"
"worker-a"                  # an instance name can hold many distinct leases over time
"job-1"                     # a job name does not identify a single ownership lease
System.currentTimeMillis()  # can collide and is easily guessed
```

An instance must generate a **different token** when reacquiring the same key after expiry. Keep the token locally in a handle object and pass it only to release/renew operations. Never treat an owner token as a Redis password, and never treat a random token as an ordered **fencing token**.

### 2.2. TTL Is a Lease, Not a Promise the Task Has Stopped

With `PX 15000`, Redis may delete the key after ~15 seconds even while the Java thread holding the lock is still running. The JVM may hit a stop-the-world GC pause, the host may stall, the network may slow down, the database may respond late, or work may simply take longer than expected.

Therefore:

> **TTL expiration means coordination priority in Redis has ended; it does not mean the old process was halted or stopped from writing.**

Choose TTL from the task's p99/p99.9 duration, runtime/GC pauses, and a safety margin, while monitoring the rate of tasks exceeding TTL. Long TTLs slow crash recovery; short TTLs make overlapping execution by successive owners more likely.

## 3. Classic Bug: DEL Without Checking Ownership

Suppose A's task stalls abnormally:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: SET lock tokenA NX PX 5000
    R-->>A: OK
    Note over A: Pauses longer than 5 seconds
    Note over R: tokenA TTL expires
    B->>R: SET lock tokenB NX PX 5000
    R-->>B: OK
    Note over B: B is working
    A->>R: DEL lock (wrong)
    Note over R: Deleted B's lock!
```

If A runs an unconditional `DEL lock`, A **wrongly deletes B's lock**. Then C can acquire the lock while B is still working. This is a severe bug even when `SET NX PX` was used properly at acquisition.

### 3.1. Releasing with Lua Compare-and-Delete

Combine owner verification and lock deletion in **one atomic script**:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner token received when acquiring the lock
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Outputs:

| Return Value | Interpretation |
|---|---|
| `1` | Token matched; script deleted this ownership's lock. |
| `0` | Key no longer exists or value differs from token; **did not delete** any new lock. |
| Exception/timeout | Unknown whether release ran; rely on metrics, TTL, and state checks as needed. |

Never substitute `GET` followed by `DEL` in two round trips: the lock can expire and be acquired by someone else **between** the two commands. Lua guarantees no other command interleaves between `GET` and `DEL` on the executing Redis node.

Release can still return `0` when A expired and B acquired the lock. That outcome is **safe for B's lock**, yet **does not prove A's work was safe**; A may have run past its granted lease.

### 3.2. Lease Renewal Must Also Check the Token

For tasks that can outlast TTL, a renewal mechanism (watchdog) can extend the lease:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner token
-- ARGV[2]: new TTL in milliseconds, positive integer
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 or ttl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ttl)
end
return 0
```

Renew returns `1` when the current lock still holds the matching token; `0` if the owner no longer holds the key. Never run unconditional `PEXPIRE`, as that could extend a new owner's lock. Auto-renewal only helps while the process is alive, networking is stable, and the watchdog thread gets scheduled in time.

If renewal fails, the application must **treat the lease as lost**, cancel or halt stoppable steps, and reconcile state; for uncancellable side effects, enforce guards at the target system. Unbounded renewal can also hold locks too long when work hangs; enforce lifetime caps and health checks.

## 4. Java/Spring Data Redis Pattern: Acquire and Release

Example for Java 17+, Spring Boot 3.x, and `spring-boot-starter-data-redis` (Lettuce). `StringRedisTemplate` sends `SET NX PX` via `setIfAbsent(key, token, Duration)` and uses `DefaultRedisScript` for release.

```java
import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public final class RedisLeaseLock {
    private static final DefaultRedisScript<Long> RELEASE =
            new DefaultRedisScript<>();

    static {
        RELEASE.setResultType(Long.class);
        RELEASE.setScriptText("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """);
    }

    private final StringRedisTemplate redis;

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<LockHandle> tryAcquire(
            String resourceId, Duration lease) {
        if (resourceId == null || !resourceId.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid resourceId");
        }
        if (lease == null || lease.isNegative() || lease.isZero()
                || lease.toMillis() < 1) {
            throw new IllegalArgumentException("Lease must be positive");
        }

        String key = "lock:catalog:summary:" + resourceId;
        String token = UUID.randomUUID().toString(); // Fresh per attempt

        // Spring Data Redis issues SET with NX and expiration.
        Boolean acquired = redis.opsForValue()
                .setIfAbsent(key, token, lease);

        return Boolean.TRUE.equals(acquired)
                ? Optional.of(new LockHandle(key, token))
                : Optional.empty();
    }

    public boolean release(LockHandle handle) {
        Long result = redis.execute(
                RELEASE, List.of(handle.key()), handle.token());
        if (result == null) {
            throw new IllegalStateException("No Redis release result");
        }
        return result == 1L;
    }

    public record LockHandle(String key, String token) {}
}
```

Caller usage for a **repeatable** cache task:

```java
import java.time.Duration;
import java.util.Optional;

public void refreshCatalogSummary(String catalogId) {
    Optional<RedisLeaseLock.LockHandle> maybeLock =
            lock.tryAcquire(catalogId, Duration.ofSeconds(20));

    if (maybeLock.isEmpty()) {
        return; // Another worker is refreshing; can try next schedule.
    }

    RedisLeaseLock.LockHandle handle = maybeLock.get();
    try {
        // Use only for short, idempotent jobs with bounded runtime.
        calculateAndWriteCache(catalogId);
    } finally {
        // release() is safe for a new owner's lock if lease expired.
        // In production, log/metric when release=false or throws.
        if (!lock.release(handle)) {
            recordLockAlreadyLost(catalogId);
        }
    }
}
```

`lock` and the business methods are dependencies of the caller class; this snippet illustrates the call lifecycle. In production, if `calculateAndWriteCache` throws an exception and `release` also throws, the exception from `finally` can mask the original business error. Log or suppress both appropriately to preserve the root cause.

### 4.1. Why Returning Optional on Failure to Acquire Is Not Enough

The pattern above distinguishes success (`Boolean.TRUE`) from not acquired (`Boolean.FALSE`). **If the connection times out or Redis does not reply**, the driver throws an exception. That state is **unknown**, and must not be lumped into "lock not held."

Scenario:

```text
App sends SET lock tokenA NX PX 20000
Redis applies command and replies OK
Network drops the response
App times out, unaware it holds lock tokenA
```

The application must not run the task without confirmation of acquisition. Retrying with a **new token** may encounter the orphaned `tokenA` lock and wait until TTL expires; that is an availability cost. If designing an unknown-outcome recovery protocol, you could cautiously read back the owner against **that exact attempt's token**, though reads still race with TTL/failover and grant no permission to proceed if the lease is nearly expired. Execution decisions must rely on valid evidence of ownership and sufficient remaining time.

In Java, align command timeouts, external wait budgets, and TTLs together. Never pick a 1-second TTL while allowing a request to block for 5 seconds before executing side effects.

### 4.2. Namespacing Resource Locks

Key names must identify **the exact scope of contention**. Two different orders need two different locks; a system-wide cron job needs one lock shared across all instances.

```text
lock:job:daily-report:20261129
lock:catalog:summary:books
lock:inventory:sku:SKU-42
```

Never pass raw unvalidated input as keys where collisions, excessive length, or namespace injection could occur. In multi-tenant setups, embed verified tenant IDs into resource names systematically.

## 5. Waiting for Locks, Retries, and Load Limits

For cache-refresh or cron jobs, failing to acquire a lock usually just means **skipping this run**. For work that must proceed, the application can retry, bounded by a **deadline**, attempt cap, and backoff with jitter.

```text
deadline = now + 2 seconds
while now < deadline:
    try SET key newToken NX PX lease
    if OK: run task, finally compare-and-delete
    if key already exists: sleep random 30–100 ms (within deadline)
    if timeout: treat as unknown state
past deadline: return "busy", enqueue work, or apply fallback
```

Principles:

- Do not spin with thousands of `SET NX PX` calls per second against a held lock.
- Generate a **new token per attempt**; retrying a timed-out attempt with the same token requires separate verification semantics. A second `SET NX` with the old token will not return `OK` when the key already exists.
- Distinguish "held by someone else" from "Redis unavailable" for accurate alerting.
- Never block HTTP threads indefinitely waiting for a lock; for long work, use a queue and return an appropriate status code.
- If a task locks multiple resources, acquiring locks in inconsistent orders can cause application-level deadlocks; TTL only clears the deadlock eventually without undoing the damage of tasks running past bounds.

### 5.1. Comparing with Semaphores, Queues, and Rate Limiters

| Goal | Better-Suited Mechanism |
|---|---|
| Only one instance runs skippable work while busy | Redis lease lock with `SET NX PX`. |
| Allow at most N concurrent tasks | Distributed semaphore with a dedicated protocol; a single lock key will not do. |
| Ensure every job is processed at least once | Queue/Redis Streams/worker with pending recovery, retries, plus idempotency. |
| Limit request rate over time | Counter, sliding-window, or token-bucket rate limiter. |
| Prevent stale writers from overwriting critical writes | Database transactions/optimistic locking or fencing tokens verified by the target system. |

Never use Redis locks as a substitute for queues or database transactions merely because everything can be represented with a String key.

## 6. Critical Limitation: Client Holding a Lock Past Expiration

Consider this timeline:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant DB as Database
    A->>R: SET lock tokenA NX PX 5000
    R-->>A: OK
    Note over A: JVM pauses 8 seconds
    Note over R: tokenA TTL expires
    B->>R: SET lock tokenB NX PX 5000
    R-->>B: OK
    B->>DB: Write new state
    Note over A: JVM resumes
    A->>DB: Write stale state!
    Note over DB: Owner token is not checked by DB
```

In this example, compare-and-delete prevents A from deleting B's lock on release, yet **does not stop A from writing stale data to the database**. That is the fundamental limitation of TTL-based locks.

### 6.1. What Is a Fencing Token?

A **fencing token** is a monotonically increasing sequence number issued each time ownership is granted, e.g., 51 then 52. The target system stores the highest watermark and **rejects operations carrying lower tokens**. Unlike random owner tokens used to release Redis locks, fencing tokens must encode order.

```text
Worker A holds fencing token = 51, pauses
A's lease expires; Worker B gets fencing token = 52
B writes resource with 52 => accepted, watermark = 52
A resumes, sends write with 51 => rejected
```

To be effective, the token check must have **adequate durability and atomicity**. For example, in a database:

```sql
UPDATE protected_resource
SET payload = :new_payload,
    last_fence = :fence
WHERE id = :resource_id
  AND last_fence < :fence;
```

This query illustrates guarding a single update. Production systems must also account for idempotency, missing resources, multiple writes within one lease (perhaps `<=` paired with command ordering or separate versions), transactions, and conflict handling. Key rule: **compare the watermark and write data in the same transaction at the target system**.

Random UUIDs cannot serve as fencing tokens: two UUIDs do not show which owner acquired the lease later. Nor can `INCR lock:fence:seq` on a single Redis primary be assumed to provide **permanently monotonic** tokens: if the primary loses unreplicated state, restores an old backup, or loses the counter, numbers can regress. For strict stale-writer protection, issue tokens from a system with non-rollback monotonic guarantees, or use the data source's own optimistic locking/transactions directly.

### 6.2. When Owner Token Suffices vs. When Fencing Is Needed

| Scenario | Owner Token + TTL Sufficient? | Explanation |
|---|---|---|
| One instance rebuilds a recomputable cache | Often yes, if rare duplicates and brief staleness are acceptable | Cache can self-heal; add version checks to cache writes to avoid stale overwrites. |
| Reducing duplicate runs of an idempotent cleanup task | Often suitable | Monitor overdue tasks, error handling, and retries. |
| Deducting inventory, updating balances, issuing rewards once | Not sufficient | Needs authoritative source guarantees, idempotency, and/or fencing/transactions. |
| Running a single schema migration | Should not rely solely on Redis locks | Use migration workflows backed by database locks/transactions or strong coordination. |
| Writing files to object storage with versioning/conditional writes | Lock can cut contention; conditional writes still needed | Enforce ETag/version or conditional write checks at storage. |

## 7. How Redis Replication, Failover, and Cluster Affect Locks

### 7.1. A Primary Can Be Replaced Before State Replicates

Redis replication is normally asynchronous:

```text
A runs SET lock=tokenA NX PX 20000 on primary P → OK
P dies before replica R receives the lock
R is promoted to primary
B runs SET lock=tokenB NX PX 20000 on R → OK
```

From each primary's viewpoint, both `SET NX` calls succeeded in their respective epochs. Both workers A and B believe they hold exclusive rights. **A lock on a single Redis primary is not a split-brain-proof consensus system.**

`WAIT` waits for replica acknowledgments in some situations, yet does not convert Redis into a consensus system or preserve locks across all failover modes. AOF/RDB aid persistence recovery per config; by themselves they do not replace consistency contracts at target systems.

### 7.2. Redis Cluster

A lock key belongs to **one of 16,384 hash slots** managed by the primary owning that slot. Cluster provides topology discovery and routing, without altering lock loss when failing over to a lagging replica.

For **single-key** locks, use a cluster-aware Java client such as Lettuce to handle `MOVED`/`ASK` on resharding. For scripts touching multiple related keys, all keys must share the **same hash slot** via deliberate hash tags:

```text
lock:inventory:{sku-42}
lock:inventory:{sku-43}
```

Here each SKU has its own hash tag so load spreads across slots. Never tag every lock with `{locks}`, which concentrates all traffic onto one hot slot.

### 7.3. Redis Sentinel

Sentinel automatically promotes replicas, and Sentinel-aware clients discover the new primary. Correct discovery restores connectivity, **not** commands lost during failover. During role transitions, a `SET`/`EVAL` call can time out or error; the application must handle unknown state and prevent workers from executing side effects without valid proof of ownership.

### 7.4. Redlock and Other Coordination Systems

**Redlock** attempts to acquire a lock across several **independent** Redis instances by majority within a bounded time window. It makes assumptions about clocks, latency, lease duration, and failure modes, and its guarantees have been widely analyzed and debated.

Practical takeaway for designers: multiple instances and a majority **do not automatically make operations outside Redis safe** once a client pauses or its lease expires. For resources requiring absolute stale-writer prevention, you still need target-side fencing or version checks. Consensus-backed coordinators like etcd or ZooKeeper, or database transactions/advisory locks, may fit better depending on required guarantees and operational cost. Evaluate exact contracts and failure models instead of merely counting nodes.

## 8. Combining Locks with Business Tasks

### 8.1. Repeatable Jobs: Cache Refresh

Goal: cut redundant database queries across instances. Workflow:

1. Acquire `lock:catalog:summary:books` with a 20-second lease.
2. If not acquired, skip or serve still-fresh cached data.
3. Once acquired, compute data and write with **version/createdAt** if late completion is possible.
4. Release via compare-and-delete, emitting a metric if ownership was lost.

When cache updates can complete late, add a **version guard** or conditional write so stale results do not overwrite newer cache entries. The lock only reduces contention; cache correctness still depends on update logic.

### 8.2. Order Creation or Payments: Source-Level Idempotency

If two requests carry the same `orderId`, a stronger solution is a unique constraint and transaction in the database:

```sql
INSERT INTO payment_requests (request_id, order_id, status)
VALUES (:request_id, :order_id, 'PENDING')
ON CONFLICT (request_id) DO NOTHING;
```

Check the existing row, processing status, and outcome before calling the payment provider. A Redis lock reduces concurrent contention, yet never replaces unique constraints, idempotency keys, and reconciliation when external replies drop.

### 8.3. Long-Running Work: Queues with Acknowledged State

For jobs lasting hours with retries, restarts, or zero-drop expectations, use **queues/Redis Streams** with consumer groups or dedicated queuing platforms. Consumers can hold processing leases, paired with ACKs, reclaim logic, and idempotency. Redis Streams also have persistence/failover limits and do not automatically make database side effects exactly-once.

## 9. Observability and Operations

A lock that "usually works" is not enough. To diagnose incidents, measure:

| Metric/Log | What to Understand |
|---|---|
| `lock_acquire_success_total` | How many `SET NX PX` calls acquired the lock. |
| `lock_acquire_contended_total` | Failures to acquire because the key already existed. |
| `lock_acquire_error_total` | Timeouts, DNS, ACL, connection, or failover errors. |
| `lock_wait_duration_seconds` | Distribution of wait times to acquire a lock. |
| `lock_hold_duration_seconds` | Time from acquire to task completion/release. |
| `lock_release_not_owner_total` | Release returned `0`: expired, replaced, or gone. |
| `lock_renew_failure_total` | Renewal failed or ownership lost. |
| `lock_task_after_lease_total` | Tasks continuing past lease expiry/loss, where observable. |

On Redis, also watch timeouts/latency, CPU, connections, replica lag, `INFO replication`, command errors, and failover counts. Never log full owner tokens into broadly accessible logs if tokens serve as ownership proof; log shortened/hashed forms for correlation without leaking tokens.

When suspecting a "stuck" lock:

```redis
PTTL lock:catalog:summary:books
GET lock:catalog:summary:books
```

`PTTL` returns remaining milliseconds, `-2` when absent, and `-1` when present without a TTL. `-1` is an anomaly for a lease designed to always expire. Never run `DEL` directly in production simply because you see an unfamiliar token; verify which task is running, blast radius, and safe runbook steps first.

## 10. Key Testing Scenarios

Tests should run against a dedicated Redis or staging environment with at least two independent workers, not merely two threads in one process. Application logic can use fake clocks, yet real Redis expiration relies on the Redis server clock, so expiry/failover tests must observe real Redis instances.

| Scenario | Action | Expected Result |
|---|---|---|
| Two workers contend for same lock | A and B concurrently run `SET NX PX` | Only one receives `OK` on a healthy primary while key is valid. |
| Valid owner release | A acquires and runs script with token A | Returns `1`, key deleted. |
| Wrong token release | B runs script with another token | Returns `0`, A's lock stays intact. |
| A's lock expires, B acquires | A pauses past TTL; B takes new lock | A's release returns `0`; B's lock is untouched. |
| Worker crash | A acquires, then process is killed | Lock expires via TTL; another worker can acquire afterward. |
| Timeout right after SET | Drop network after Redis applies command | Application does not run task on unknown outcome; handles retry/busy. |
| Task runs past TTL | A runs long, B acquires upon expiry | Duplicate side effects detected; target fencing/version blocks stale write if required. |
| Valid owner renewal | A renews before expiry | `PEXPIRE` succeeds, TTL extended. |
| Stale token renewal | B took lock, A tries renewing | Returns `0`, B's lock is not extended. |
| Redis failover | Controlled primary kill in staging | Measure lock loss risk, client errors, and reconcile/idempotency needs. |
| Cluster reshard | Migrate slot holding lock key | Driver reroutes properly; release remains safe for valid owner or returns handleable error. |

### 10.1. Hands-On Failure Drill

In staging:

1. Worker A acquires `lock:job:daily-report` with token A, 5-second TTL.
2. Pause A for 8 seconds before releasing.
3. Worker B acquires the same key with token B and starts processing.
4. Resume A; verify A's release script returns `0` and the key still holds token B.
5. In an **isolated simulation**, try replacing the script with unconditional `DEL` to observe how the buggy version deletes B's lock.
6. Add a database write from A after its pause. Verify an owner token alone **does not block** stale writes; then add fencing/optimistic versioning and repeat.

Testing only that "A and B never both receive `OK` initially" misses the most dangerous failure mode: **an old process continuing work after its lease expired**.

## 11. Pre-Deployment Design Checklist

- **Resource identity:** the same resource always maps to the same lock key; validate namespace, tenant, and IDs.
- **Acquisition:** use a single `SET key token NX PX ttl` command; fresh unpredictable token per attempt; separate `OK`, `nil`, and unknown timeouts.
- **Expiration:** TTL has safety margin and tasks have deadlines; measure real execution times and define overrun behavior.
- **Release/renewal:** always compare token against current value **in one atomic script**; never run unconditional `DEL` or `PEXPIRE`.
- **Errors and retries:** backoff/jitter, finite total wait budget, never run tasks without valid proof of ownership.
- **Side effects:** critical side effects guarded by target transactions, idempotency, versioning, or fencing tokens.
- **Infrastructure:** account for async replication, lock loss during failover, Redis Cluster slot routing, ACL/TLS, and monitoring.
- **Drills:** test worker crashes, post-`SET` timeouts, pauses exceeding TTL, stale releases, failovers, and rebuild/reconciliation.

## 12. Applied Exercise

An online learning platform runs six Spring Boot instances. Every minute, all instances trigger a job refreshing a learner leaderboard stored in a Redis Sorted Set. Aggregating from the database averages 4 seconds, occasionally taking 25 seconds. Redis uses primary/replica with Sentinel. Leaderboard data can be recomputed; however, the job also dispatches reward notifications that **must never be sent twice**.

Design and explain:

1. Lock key selection, `SET NX PX` mechanics, owner token generation, and when to skip vs. wait for the lock.
2. With a 10-second TTL and a 25-second job, trace the timeline A → lease expires → B → A resumes. Why does compare-and-delete protect the lock yet fail to protect reward notifications?
3. Propose separating the leaderboard refresh (repeatable) from reward distribution (must be idempotent) alongside authoritative data sources.
4. Design bounded renewal or a job deadline; specify behavior when renewal fails.
5. Explain what happens if the primary dies right after acknowledging `SET` before the replica receives the lock.
6. Plan tests for concurrency, pauses, timeouts, failovers, and verifying **no duplicate rewards**.

A sound design uses a Redis lease lock to **reduce redundant leaderboard calculations**, writing cache entries with a version/cutoff timestamp to prevent stale overwrites. Reward issuance uses an idempotency key per `campaignId + learnerId + rewardType`, a database unique constraint, and a durable outbox/reconciliation flow; Redis locks never decide "whether a reward was already issued."

**Pass criteria:** under normal contention, only one worker holds the lease at a time on a primary; stale-owner releases never delete a new owner's lock; timeouts/failovers are treated as uncertain states; tasks exceeding TTL cannot overwrite newer business state or double-send rewards thanks to target-side protections.

## References

- [Redis — Distributed Locks with Redis](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): `SET NX PX`, tokens, compare-and-delete, and Redlock.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): `NX` and `PX` options.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): atomic Lua script execution.
- [Redis — PTTL](https://redis.io/docs/latest/commands/pttl/): remaining lifetime and return value semantics.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication and failover limits.
- [Spring Data Redis — RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html): Redis operations in Java.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): executing `DefaultRedisScript`.
