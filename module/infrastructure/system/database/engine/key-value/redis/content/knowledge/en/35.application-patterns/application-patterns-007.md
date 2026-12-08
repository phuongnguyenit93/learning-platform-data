# Renewing and Releasing Redis Locks with Ownership Verification

## 1. The Problem: Lock Expiration Does Not Mean the Worker Stopped

Redis is frequently used in application patterns to coordinate work across multiple Java instances: ensuring only one worker processes an order, runs an aggregation job, sends a notification batch, or generates a report for the same resource. One approach is a **time-bounded distributed lock** (*distributed lease lock*).

Unlike an in-process mutex, a Redis lock operates over the network and must handle dead processes, connection errors, latency, Redis failovers, and locks expiring while an old task is still running. Two easily overlooked requirements are:

1. **Owner-verified renewal:** only the worker holding the matching lock may extend its lifetime (*renew lease*).
2. **Owner-verified release:** a worker must never delete a lock that another worker acquired after its own lock expired (*safe release*).

A standalone `EXPIRE key 30` or `DEL key` command **has no ownership check**. If worker A pauses too long, A's lock expires and worker B acquires a new lock; when A wakes up and calls `DEL`, A can wrongly delete B's lock.

This topic belongs to the **Application Patterns** chapter in the Redis module. Redis offers String, Hash, Set, Sorted Set, Streams, TTL, and persistence features, yet the lock example below needs only **one String holding an owner token with a TTL**. Other structures can support queues or business state, but do not replace lock ownership checks.

### Learning Objectives

After this lesson, you will be able to:

- Create locks using `SET key token NX PX ttlMillis` and explain each parameter.
- Write Lua scripts for renewal via compare-token-then-`PEXPIRE` and release via compare-token-then-`DEL`.
- Interpret `OK`, `nil`, `0`, timeouts, and **unknown-outcome** states.
- Structure a heartbeat renewal loop, detect lease loss, and halt unsafe remaining work.
- Explain why owner tokens do not completely prevent *stale workers* from causing mutations and when *fencing tokens* are required.
- Assess consistency requirements under Redis failover, replica lag, or lock loss after crashes.
- Test races, pauses, timeouts, and ownership changes using reproducible tests.

> **Guarantee scope:** a single-primary Redis lock with TTL and Lua is a useful coordination pattern for many retryable tasks. It does not create an absolute mutual-exclusion guarantee across network faults, failover data loss, or stale workers continuing work past lease expiry. For irreversible operations, add enforcement at the target resource.

## 2. From Mutex to Owner-Bound Lease

An **internal mutex** locks and unlocks within the same process. A **Redis lease** is a temporary permission represented by a key, value, and lifetime. A worker should consider itself holding the lease only when acquisition was confirmed by Redis, the lease has not expired, and there is no evidence of lost ownership.

Suppose two instances `worker-A` and `worker-B` both want to process job `invoice:482`. They use key:

```text
lock:invoice:{482}
```

In Redis Cluster, `{482}` is a hash tag keeping co-tagged keys (if any) in the same hash slot; for a single-key example it is optional. Never put sensitive data or unconstrained IDs into key names.

Each **lock acquisition attempt** generates a random token, such as a UUID v4, and stores it in the String value:

```text
KEY   = lock:invoice:{482}
VALUE = 9621bd1c-7e23-4c7b-a428-7f4e2c742314
TTL   = 30,000 ms
```

This token is **the identifier of one lock acquisition**, distinct from worker ID, hostname, or job ID. If worker A acquires the lock once, lets it expire, and reacquires the same key, the second acquisition must use a **new** token. Never share one token across multiple acquisitions or processes.

### 2.1. States to Distinguish

| State | Meaning | What Is the Worker Allowed to Do? |
|---|---|---|
| `NOT_HELD` | Not acquired or already released | Do not touch resources requiring the lock |
| `ACQUIRING` | Sending lock acquisition command | Not yet considered owner |
| `HELD` | `SET NX PX` returned `OK` and lease remains valid per checks | Execute permitted work within time limit |
| `RENEWING` | Attempting to extend lease | Do not assume outcome before ACK |
| `LOST` | Token mismatched, lock expired, or ownership unconfirmed in time | Stop consequential work; do not act as owner |
| `RELEASED` | Compare-and-delete succeeded | No longer holds lock |
| `UNKNOWN` | Timeout/disconnect left outcome unclear | Cautiously treat as unowned / lost for new actions |

`HELD` is only **the application's belief that it holds the lease**. During a long pause, Redis's clock keeps advancing, so a local boolean alone cannot prove ownership at all times.

```mermaid
stateDiagram-v2
    [*] --> NOT_HELD
    NOT_HELD --> ACQUIRING: request lock
    ACQUIRING --> HELD: SET NX PX returns OK
    ACQUIRING --> NOT_HELD: key already held
    ACQUIRING --> UNKNOWN: timeout/network drop
    HELD --> RENEWING: heartbeat schedule due
    RENEWING --> HELD: token matches and PEXPIRE succeeds
    RENEWING --> LOST: token differs/lock expired
    RENEWING --> UNKNOWN: no timely ACK
    HELD --> RELEASED: compare-and-DEL returns 1
    HELD --> LOST: lease lifetime elapsed
    UNKNOWN --> LOST: ownership cannot be confirmed
    LOST --> NOT_HELD: clean up and start fresh attempt
    RELEASED --> [*]
```

## 3. Safe Acquisition with SET NX PX

Redis supports the syntax:

```redis
SET key value NX PX milliseconds
```

Where:

- `NX`: write only if the key does not exist.
- `PX milliseconds`: set lifetime in milliseconds in **the same atomic operation**.
- `value`: unique token for this acquisition attempt.
- Return `OK`: Redis accepted creating the lock.
- Return `nil`: key already exists; instance did not acquire the lock.

Example in a Redis sandbox on a Linux shell:

```bash
LOCK_KEY='lock:invoice:{482}'
TOKEN="$(uuidgen)"
LEASE_MS=30000

redis-cli SET "$LOCK_KEY" "$TOKEN" NX PX "$LEASE_MS"
redis-cli PTTL "$LOCK_KEY"
```

Distinguish `redis-cli` showing `(nil)` when a lock is held from a timeout/connection error. A timeout during acquisition can mean Redis **did** create the key while the ACK was lost. Workers must never start work assuming "I probably got it"; they can wait out the lease or check the token and status per policy, though re-reads still face timing and failover conditions.

### 3.1. Why Must TTL Be Set at Acquisition Time?

Legacy two-command pattern:

```text
SETNX lock:invoice:482 token
PEXPIRE lock:invoice:482 30000
```

If the program crashes between `SETNX` and `PEXPIRE`, the lock can remain **with no expiration**, blocking all other workers. Use a single `SET ... NX PX ...` command instead.

Inspection commands:

```bash
redis-cli GET "$LOCK_KEY"
redis-cli PTTL "$LOCK_KEY"
```

`PTTL` returns remaining lifetime in milliseconds; `-2` if the key does not exist, `-1` if the key exists **without an expiration**. A lock with no TTL is a dangerous anomaly that should trigger alerts and runbook handling—never run `DEL` blindly without knowing the owner.

### 3.2. Why Must Tokens Be Unique Per Acquisition?

Suppose the token were just the string `worker-A`. A acquires, pauses past TTL; B acquires and releases; A reacquires using `worker-A`. A stale delayed release callback could match the reused token and delete **A's new session**. Generating a fresh token per acquisition prevents this confusion.

Use tokens generated from a strong random source, such as random UUIDs in Java. Tokens need not encode timestamps or user info. Never use hostname, PID, thread ID, timestamp, or guessable values alone as owner identifiers.

## 4. Typical Bug When Releasing via GET Then DEL

An unsafe implementation:

```text
if redis.GET(key) == myToken:
    redis.DEL(key)
```

Two separate commands are not atomic. Timeline of failure:

```text
t0  A holds lock token=A, PTTL = 2 ms left
t1  A calls GET -> sees "A"
t2  A's lock expires
t3  B calls SET key "B" NX PX 30000 -> OK
t4  A calls DEL key -> wrongly deletes B's lock
t5  C can acquire lock while B is still running
```

Even though A checked the token, the check was only true at **t1**, not necessarily at **t4**. Comparison and deletion must happen **in one atomic operation on Redis**.

Also never call bare `DEL key` inside a `finally` block without checking the token. `finally` guarantees code runs on exit, not that the current process still owns the lease.

## 5. Safe Release with Lua Compare-and-Delete

Redis script:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = token from this acquisition
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

All commands inside a Redis Lua script run as an atomic unit with respect to other clients on the executing node. Redis cannot interleave worker B's `SET` **between** the script's `GET` and `DEL`. If the script sees a different token or missing key, it deletes nothing.

Outcomes:

| Return | Meaning | Action |
|---|---|---|
| `1` | Token matched and key was deleted | Record successful release |
| `0` | Key absent or token mismatch | No longer owner; do not try unconditional `DEL` |
| Timeout/connection error | Script may have run but ACK was lost | Do not assume release succeeded; retrying with the same token is safe |

CLI test example using the exact `TOKEN` created at acquire:

```bash
redis-cli EVAL \
  "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end" \
  1 "$LOCK_KEY" "$TOKEN"
```

In `EVAL`, `1` denotes one key in `KEYS`. Passing the token via `ARGV` keeps the script generic instead of embedding tokens in script text. In Redis Cluster, keys accessed by Lua must be declared properly and satisfy hash-slot constraints; this pattern uses **one** key.

### 5.1. What If Release Times Out?

Release may have executed while the client missed the ACK. You can safely retry **with the same key and old token** using the same script:

- If the lock was already deleted, the script returns `0`.
- If the lock expired and B holds a different token, it returns `0` and leaves B intact.
- If the lock still belongs to A, it deletes it.
- Only if a later acquire reused **the exact old token** could a match misfire—another reason each acquisition needs a fresh token.

Retrying compare-and-delete is safer than bare `DEL`, though you need not retry forever when Redis is down. TTL acts as the ultimate release backstop alongside monitoring and bounded processing times.

## 6. Renewing a Lease: Token Check and PEXPIRE in One Script

If work takes longer than TTL, the worker must **renew before expiration**. A naive command:

```redis
PEXPIRE lock:invoice:{482} 30000
```

is unsafe: if A expired and B acquired the lock, A running `PEXPIRE` extends B's lock. Just like release, token comparison must be paired with the TTL update.

Lua *compare-and-renew*:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = token from this acquisition
-- ARGV[2] = renewal TTL (milliseconds, positive number)
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
```

A return value of `1` means **at the instant the script executed on Redis**, the lock existed with the matching token and Redis reset its TTL. `0` means the token mismatched or the key vanished—the worker must treat the lease as **lost**. On timeout, the outcome is **uncertain**; never blindly proceed as a valid owner.

CLI example:

```bash
redis-cli EVAL \
  "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE', KEYS[1], ARGV[2]) else return 0 end" \
  1 "$LOCK_KEY" "$TOKEN" "$LEASE_MS"

redis-cli PTTL "$LOCK_KEY"
```

Never send zero or negative TTL values. Validate positive intervals in Java before calling Redis.

### 6.1. Renewal Extends a Lease, Not an Infinite Guarantee

Example: TTL 30 seconds; heartbeats at 8s, 16s, 24s, and so on. Each renewal returning `1` resets TTL to ~30 seconds at execution time.

Yet if the worker suffers a 45-second *stop-the-world GC pause*:

1. Redis keeps counting down; A's lock expires at 30 seconds.
2. Worker B acquires a new lock with token B.
3. A resumes, sends renew with token A, Redis returns `0`.
4. If A keeps writing to the database or calling external APIs, both workers cause conflicting business effects.

Therefore, **never design "if renew fails, just log and keep running."** Applications need a lease-loss signal, work cancellation, and target-resource constraints whenever stale-worker effects are unacceptable.

## 7. Choosing TTL and Renewal Intervals

No single TTL fits all workloads. Base it on task duration, network/client latency, scheduler/GC jitter, Redis failover time, and how fast another worker must take over after a crash.

An illustrative starting point:

| Parameter | Illustrative Value | Rationale |
|---|---:|---|
| Lease TTL | 30 seconds | Allows expired lock recovery in bounded time if a worker crashes |
| Renewal interval | 8 seconds | Provides multiple renewal chances before deadline |
| Redis command timeout | 1 second | Detects failures quickly, tuned to real network |
| Safety margin | 5 seconds | Stops operations ahead of deadline if unconfirmed |
| Max wait to acquire | 10 seconds | Avoids waiting indefinitely for locks |
| Retry jitter | 50–150 ms | Reduces simultaneous retries across contending workers |

These numbers are **examples**, not SLAs or Redis defaults. Measure p99/p99.9 client RTT, worst acceptable pause, scheduler delay, and primary failover duration. If a task can hang indefinitely or take minutes to abort, raising TTL alone will not make it safe; add task cancellation and/or fencing.

### 7.1. Tracking Elapsed Time with a Monotonic Clock

On workers, use `System.nanoTime()` to measure elapsed time within the process; never use `System.currentTimeMillis()` for elapsed durations since wall clocks can jump. Redis tracks expiration using the server's timekeeping, so there is no shared monotonic clock across the network proving a lease is still valid.

Conservative rule: after sending acquire/renew, if the round trip took too long or landed too close to the estimated expiry, **never treat a late ACK as proof that sufficient safe time remains**. Re-verify authorization before critical steps and design work to abort immediately upon lease loss.

### 7.2. Why Continuous Renewal Also Has a Cost

Heartbeats send frequent Lua calls and keep keys active. With 100,000 concurrent locks and a 5-second interval, renewals alone generate ~20,000 ops/sec, before counting acquires, releases, and other workloads. Before adopting fine-grained leases for tiny jobs, consider partitioned queues, single-consumer partitions, or lower-contention designs.

Measure **concurrent held locks, renewals/sec, Redis CPU/latency, keyspace size, timeouts, and acquire wait times**. Never put raw tokens or resource IDs into metric labels.

## 8. Java with Spring Data Redis: Acquire, Renew, and Release

The example below uses `StringRedisTemplate` and `DefaultRedisScript<Long>`. It focuses on Redis access primitives; applications must add heartbeat lifecycle, deadlines, cancellation, and target resource protection.

### 8.1. Redis Operations Class

```java
import java.time.Duration;
import java.util.Collections;
import java.util.UUID;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class RedisLeaseLock {
    private static final String RENEW_LUA =
        "if redis.call('GET', KEYS[1]) == ARGV[1] " +
        "then return redis.call('PEXPIRE', KEYS[1], ARGV[2]) " +
        "else return 0 end";

    private static final String RELEASE_LUA =
        "if redis.call('GET', KEYS[1]) == ARGV[1] " +
        "then return redis.call('DEL', KEYS[1]) " +
        "else return 0 end";

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> renewScript = script(RENEW_LUA);
    private final DefaultRedisScript<Long> releaseScript = script(RELEASE_LUA);

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static DefaultRedisScript<Long> script(String text) {
        DefaultRedisScript<Long> result = new DefaultRedisScript<>();
        result.setScriptText(text);
        result.setResultType(Long.class);
        return result;
    }

    public String newToken() {
        return UUID.randomUUID().toString();
    }

    public boolean tryAcquire(String key, String token, Duration lease) {
        validate(key, token, lease);
        Boolean accepted = redis.opsForValue()
                .setIfAbsent(key, token, lease); // SET key token NX PX/EX
        return Boolean.TRUE.equals(accepted);
    }

    public boolean renew(String key, String token, Duration lease) {
        validate(key, token, lease);
        Long result = redis.execute(renewScript,
                Collections.singletonList(key),
                token, Long.toString(lease.toMillis()));
        return Long.valueOf(1L).equals(result);
    }

    public boolean release(String key, String token) {
        if (key == null || key.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalArgumentException("Missing lock identity");
        }
        Long result = redis.execute(releaseScript,
                Collections.singletonList(key), token);
        return Long.valueOf(1L).equals(result);
    }

    private static void validate(String key, String token, Duration lease) {
        if (key == null || key.isBlank()
                || token == null || token.isBlank()
                || lease == null
                || lease.toMillis() <= 0) {
            throw new IllegalArgumentException("Invalid lease parameters");
        }
    }
}
```

Distinguish three call outcomes:

- `tryAcquire(...) == true`: Redis confirmed acquisition.
- `renew(...) == false`: script returned `0` (no longer owner) in normal execution. Worker must transition to `LOST`.
- Exceptions such as Redis timeout, connection drop, serialization, or script error: **do not mean the same as `false`**. Record `UNKNOWN`/failure and halt critical actions while confirmation is lacking.

This condensed example uses common Spring Data Redis APIs. Depending on Spring version, Redis client, and serializer setup, test return types and timeouts. `Boolean.TRUE.equals(null)` returns `false`; if pipelining/transactions cause commands to return `null`, never treat that as proof "another worker holds the lock" when the outcome is actually unknown. Never use lease operations inside application pipelines/transactions lacking independent confirmation.

### 8.2. Coordinating Heartbeats and Task Cancellation

An outline using `ScheduledExecutorService`:

```java
String key = "lock:invoice:{482}";
Duration ttl = Duration.ofSeconds(30);
String token = leaseLock.newToken();

if (!leaseLock.tryAcquire(key, token, ttl)) {
    return; // Work will retry on the application's schedule.
}

AtomicBoolean leaseLost = new AtomicBoolean(false);

ScheduledFuture<?> heartBeat = scheduler.scheduleAtFixedRate(() -> {
    if (leaseLost.get()) return;
    try {
        if (!leaseLock.renew(key, token, ttl)) {
            leaseLost.set(true);
            workCancellation.requestStop(); // application cancellation contract
        }
    } catch (RuntimeException e) {
        leaseLost.set(true); // fail closed for critical operations
        workCancellation.requestStop();
        metrics.renewFailure("invoice");
    }
}, 8, 8, TimeUnit.SECONDS);

try {
    workCancellation.throwIfStopped();
    // Cancellable work; before each step with side effects,
    // verify authority at the authoritative tier or use fencing.
    processInvoiceWithIdempotencyAndFence(482, workCancellation);
} finally {
    leaseLost.set(true);
    heartBeat.cancel(false);
    try {
        leaseLock.release(key, token);
    } catch (RuntimeException e) {
        metrics.releaseFailure("invoice");
        // Never DEL key directly; TTL releases on expiry.
    }
}
```

This is **an integration outline**, not a standalone runnable program: `scheduler`, `workCancellation`, `metrics`, and `processInvoiceWithIdempotencyAndFence` are application components you must build. Also note:

1. `scheduleAtFixedRate` can slip when pools are busy or during JVM pauses; measure actual execution timing and last ACK timestamp rather than assuming callbacks fire strictly every 8 seconds.
2. `cancel(false)` does not wait for an in-flight callback to finish. `leaseLost` must block new renewals; in-flight callbacks or network requests can still reach Redis. Unique tokens and server-side checks curb accidental impact, yet lifecycle teardown must still be managed properly.
3. Checking `leaseLost` in Java is an **early-detection** mechanism, not an atomic barrier with database transactions; a worker can lose its lease immediately after the check.
4. For external uncancellable actions (transferring funds, calling state-transition APIs), enforce idempotency, fencing, or exclusion at the authoritative resource.
5. A worker must never silently keep running after heartbeats report failure. Per contract, return the job for retry or stop at a safe checkpoint.

### 8.3. Rules for New Workers

Worker B takes the job only when `SET NX PX` succeeds. Worker B needs a **new token**, even on the same JVM or hostname as A. If B is asked to run a job that may have half-completed earlier, the work must be retry-safe—for instance by writing an idempotency key to the database or checking job status before issuing side effects.

Never rely on Redis locks as sole proof that an email was sent once or a payment was recorded once. Those effects require idempotency/unique constraints at the business source.

## 9. Dangerous Timeline: Old Owner Wakes Up After Lease Expiry

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant D as Database
    A->>R: SET lock token=A NX PX 30000
    R-->>A: OK
    A->>D: Start computation
    Note over A: GC pause > 30 seconds
    Note over R: TTL expires, key removed
    B->>R: SET lock token=B NX PX 30000
    R-->>B: OK
    B->>D: Mutate resource
    Note over A: A resumes from pause
    A->>R: compare-and-renew token=A
    R-->>A: 0 (no longer owner)
    A->>R: compare-and-DEL token=A
    R-->>A: 0 (does not delete B's lock)
    Note over A,D: A can still cause side effects if code fails to stop properly
```

The Lua scripts protect B's Redis key from having its TTL extended or being deleted by A. However, they **cannot cancel** DB/API requests A already sent or was about to send. A can read data, pause, wake up, and commit while B is operating.

This is the critical boundary:

- **Owner token** answers: "Who is allowed to update/delete this lock key in Redis right now?"
- **Fencing token** answers: "Is this lock session's operation newer than every session previously accepted by the protected resource?"

The two tokens solve different layers; random tokens **carry no order** and cannot act as fencing tokens.

## 10. Fencing Tokens for Work Requiring Stronger Correctness

### 10.1. Core Idea

Each acquisition receives a **monotonically increasing sequence number** from an authoritative system. For example:

```text
Worker A acquires lock → fence = 101
A's lease expires.
Worker B acquires lock → fence = 102
Database accepts operations from B at fence 102.
A resumes and sends command tagged with fence 101 → database rejects.
```

The target resource must **enforce the fence check**. Generating a sequence number that the database/API ignores provides zero protection.

Example table with an operation-authority version:

```sql
CREATE TABLE report_state (
    report_id BIGINT PRIMARY KEY,
    highest_fence BIGINT NOT NULL DEFAULT 0,
    result_json JSONB
);
```

Illustrative conditional write:

```sql
UPDATE report_state
SET result_json = :result,
    highest_fence = :incoming_fence
WHERE report_id = :report_id
  AND highest_fence <= :incoming_fence;
```

If the row already accepted fence 102, an update with fence 101 yields `affected_rows = 0` and is rejected. Using `<=` permits repeated writes within **the same session** if the contract allows; to block duplicate side effects or enforce ordering within a session, add an operation ID/version and business constraints. Using `<` instead of `<=` permits only one write per fence; match this to your operation granularity.

**Critical limitation:** the SQL example only rejects A **after** fence 102 has been recorded into `highest_fence`. If B just acquired the lock but has not yet registered fence 102 at the source, stale operations with fence 101 can still sneak in. Design an **authoritative fence registration/issuance** step before allowing guarded writes, or use database transactions/row locks to enforce ordering. Fencing is not a magic `WHERE` clause curing all races automatically.

### 10.2. Where to Obtain Fencing Tokens?

- A database sequence or transaction in an authoritative source can issue durable increasing order.
- A sequence service with appropriate consistency guarantees can issue fences.
- Redis `INCR` on a **healthy single primary** produces increasing numbers for that command, yet under asynchronous failover, counter increments may not have reached the new primary. **Do not assume Redis `INCR` + failover provides a system-wide non-rollback sequence.**
- Always bind a fence to a confirmed acquisition; never fetch a sequence number before confirming ownership and assume ownership followed.

In systems where critical state already resides in a single database, using database constraints, optimistic locking, transactions, or row-level locks directly is often simpler and easier to prove than layering Redis locks plus fences.

## 11. Network Errors, Failover, and Lock Guarantee Limits

### 11.1. Acquire Timeout: Lock May Have Been Taken Without ACK

```text
A: sends SET NX PX
Redis: writes lock successfully
Network: drops response
A: receives timeout
```

A must not start work without reliable acquisition confirmation. Redis may hold an orphaned key until TTL expires; that is a safety-vs.-availability trade-off. A checking `GET` to inspect the token aids diagnostics, yet after the read the lease could expire or fail over; for critical tasks, require a newly confirmed acquisition alongside extra guards.

### 11.2. Renew Timeout: Unknown Whether Lease Was Extended

```text
A: sends Lua compare-and-renew
Redis: may have reset TTL
Network: drops response
A: outcome unknown
```

To protect critical work, A should transition to uncertain ownership, cancel/defer uncommitted side effects, and proceed only under a clearly designed verification protocol. Retrying the script with the same token is safe on Redis, yet **does not erase** the window where A did not know whether it still held ownership.

### 11.3. Release Timeout: Never Use Bare DEL to "Clean Up"

The release script may already have run. Without an ACK, retry with **the same old token** if contract and time budget permit; Redis deletes only if the token still matches. Never fall back to `DEL key` or admin flushes to "make sure it's released."

### 11.4. Redis Replication and Failover Can Lose Locks

Redis replication is normally asynchronous. An acquire acknowledged by a primary but not yet replicated can vanish if the primary crashes and a lagging replica is promoted. Another worker can then acquire the key on the new primary while the old worker still believes it holds the lease. Both can run concurrently.

Redis AOF/RDB, Sentinel, or Cluster aid operations and recovery per configuration, but do not imply strongly consistent locks across all failure modes. `WAIT` or `WAITAOF` can increase acknowledgment levels depending on version and settings, yet do not turn asynchronous replication into a consensus protocol providing general linearizability.

**When strict guarantees are required:** consider authoritative database locking/transactions, a coordination system with lease/consensus semantics, or true resource-level fencing. Every option requires evaluating trade-offs, failure assumptions, availability, and operational cost.

### 11.5. Distinguishing Redlock from This Lesson's Primitives

Redlock uses multiple independent Redis instances to achieve coordination goals under specific failure assumptions. This lesson covers **a single Redis primary** with tokens and Lua. Never claim safety equivalent to Redlock or a consensus service merely because TTL and compare-and-delete are used.

Any choice for high-impact operations must analyze clocks, network partitions, pauses, and failovers; if stale-worker overwrites are unacceptable, enforce fencing/validation at the source.

## 12. Hands-On Sandbox Tests

Run tests on a sandbox Redis instance. Shell examples demonstrate the primitives; never use production data.

### 12.1. Verify A Cannot Release B's Lock

Two simulated sessions share a key with different tokens:

```bash
KEY='lock:demo:{invoice-482}'
A="$(uuidgen)"
B="$(uuidgen)"

# A takes a 1.5-second lease.
redis-cli SET "$KEY" "$A" NX PX 1500
# Expected: OK.

# Simulate A pausing past TTL.
sleep 2

# B takes a new lease.
redis-cli SET "$KEY" "$B" NX PX 30000
# Expected: OK.

# A attempts release: must return 0 without touching B.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" \
  1 "$KEY" "$A"

# Verify lock still belongs to B.
redis-cli GET "$KEY"

# B releases: returns 1.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" \
  1 "$KEY" "$B"
```

Expected outcome: A's release returns `0`, `GET` returns B's token before B releases, and `GET` returns nil after B releases. If B's `SET` does not return `OK`, check whether a leftover key exists from a prior test; pick a fresh sandbox key and never run `FLUSHALL`.

### 12.2. Verify A Cannot Renew B's Lock

```bash
KEY='lock:demo:{renew-482}'
A="$(uuidgen)"
B="$(uuidgen)"

redis-cli SET "$KEY" "$A" NX PX 1200
sleep 2
redis-cli SET "$KEY" "$B" NX PX 30000

# A's stale token must not extend B's lease.
redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE',KEYS[1],ARGV[2]) else return 0 end" \
  1 "$KEY" "$A" 60000

redis-cli GET "$KEY"
redis-cli PTTL "$KEY"
```

Expected outcome: A's renew returns `0`, owner stays B, and B's TTL is not changed to 60 seconds by A. Because execution timing varies, do not assert `PTTL` equals an exact constant; check appropriate thresholds.

### 12.3. Verify Valid Owner Renewal

```bash
KEY='lock:demo:{renew-owner}'
A="$(uuidgen)"
redis-cli SET "$KEY" "$A" NX PX 10000
sleep 2

redis-cli EVAL \
  "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('PEXPIRE',KEYS[1],ARGV[2]) else return 0 end" \
  1 "$KEY" "$A" 30000

redis-cli PTTL "$KEY"
```

The script must return `1` while A's lease is live; `PTTL` will be near 30,000 ms and decreasing over time. If it returns `0`, the lease expired or the token was wrong; stop acting as owner.

### 12.4. Testing Network Faults, Pauses, and Restarts

In a dedicated Docker/Testcontainers test setup, spin up two independent workers and fault-injection tests:

| Scenario | How to Simulate | Correct Outcome |
|---|---|---|
| A pauses longer than lease | Block thread or pause test process | B acquires after TTL; A's renew/release does not touch B |
| Redis timeout on acquire | Drop response after command hits server | A does not start work without ACK |
| Redis timeout on renew | Drop heartbeat response | A marks UNKNOWN/LOST per deadline, stops side effects |
| Redis timeout on release | Drop ACK | Retrying compare-and-delete with same token never deletes another owner |
| B acquires after A | Wait for A's TTL, then B acquires | New token B maintains isolated ownership |
| Redis restart without key persistence | Restart sandbox with persistence tuned per test | System detects lock loss instead of blindly trusting old leases |
| Redis failover with replication lag | Test staging cluster | Exposes potential duplicate owners; fencing protects target |
| DB task outlasts lease | Hold transaction/work long | Stale writer rejected or compensated appropriately |
| Overlapping renewals | Force overlapping callbacks | Coordination prevents stale callbacks from extending another session |

**Never** deliberately break connections or fail over production Redis during exercises. A passing test must check final target data, not merely Redis command return values.

## 13. Java Testing Criteria

Tests can combine `CountDownLatch`, `CyclicBarrier`, or an application fake clock with a real Redis instance for primitives. Redis TTLs still advance on the server clock, so expiry tests must tolerate slight timing jitter or control timing carefully.

Example integration test:

```text
Given:
  Worker A holds token A with a short TTL.
When:
  A pauses until the key's TTL expires.
  Worker B successfully acquires with token B.
  A calls renew(key, token A) and release(key, token A).
Then:
  Both A's renew and release return false/0.
  Redis still holds token B.
  B can renew and release normally.
  A commits no further guarded work.
```

The first test proves only compare-and-* behavior on Redis. The next test should simulate A starting a DB transaction, pausing, B acquiring and committing new work, and verifying A's transaction/fence is rejected. Without target versioning/fencing, the test will reveal a data overwrite—a design bug that must be fixed.

### Key Assertions

- `SET NX PX` grants `OK` to **at most one** token on a healthy Redis primary.
- Renew/release with a wrong token always returns `0` without altering the current owner's TTL or value.
- Renew by a valid owner before expiry returns `1` and extends TTL accordingly.
- An expired lock never entitles the old worker to continue.
- No duplicate business side effects occur on job retries.
- Redis timeouts and nil/mismatch results are separated in telemetry.
- Normal acquisition code never leaves lock keys without a TTL.
- Cancellation/fencing prevents late writes or detects them per policy.

## 14. Operational Observability and Troubleshooting Runbook

Recommended Java metrics:

| Metric | Measurement | Meaning |
|---|---|---|
| `lock_acquire_attempt_total` | Acquire attempts by job type | Contention level |
| `lock_acquire_success_total` | `OK` acquisitions | Tasks granted permission |
| `lock_acquire_timeout_total` | Timeouts/errors during acquire | Redis reachability |
| `lock_wait_duration_seconds` | Histogram of time spent waiting for locks | Wait tail latency |
| `lock_renew_total{outcome}` | `SUCCESS` / `OWNER_MISMATCH` / `ERROR` | Lease stability |
| `lock_lease_lost_total` | Sessions treated as lost ownership | Stale-worker risk |
| `lock_release_total{outcome}` | `DELETED` / `NOT_OWNER` / `ERROR` | Lock cleanup effectiveness |
| `lock_held_duration_seconds` | Time app holds a lease | Compare against TTL and job runtime |
| `lock_work_cancel_total` | Tasks halted due to lease loss | Cancellation effectiveness |
| `protected_write_rejected_total` | Writes rejected by version/fence | Stale writers blocked |

Keep `job_type`, `service`, and `outcome` labels low-cardinality; never put tokens, job IDs, user IDs, or raw lock keys into metric labels. Detailed logs can include sanitized correlation IDs per tracing policy.

Redis `INFO stats`, `INFO memory`, and `LATENCY LATEST` show overall pressure but **do not tell you which worker holds a specific lock**. To investigate, inspect `GET`/`PTTL` on that exact key in an authorized environment and correlate with owner logs. Never scan `KEYS lock:*` on a production Redis with a large keyspace.

### Runbook for Hung Jobs or Repeated Lock Contention

1. **Identify the resource:** job key, service, and latest acquisition attempts; check how many workers are contending.
2. **Check TTL and owner:** inspect `PTTL` and token (never leak tokens into public logs) on the specific key; `PTTL=-1` flags a missing expiration.
3. **Check worker state:** inspect pauses, GC, network timeouts, or stopped heartbeat callbacks; check renew metrics and last ACK timestamp.
4. **Protect source data:** if two workers ran together, pause the job and inspect idempotency and transaction/side-effect states.
5. **Controlled recovery:** let the lease expire or follow designed administrative recovery. Avoid manual `DEL` in production without confirming the holder; force-deleting can let a third worker start concurrently.
6. **Reconcile:** verify job outputs, emitted events, database versions/fences, and retried operations.
7. **Remediate:** tune TTL/renew intervals, resource fencing, cancellation, worker count, timeouts, and add regression tests.

Never blindly inflate TTLs to "fix" lost locks. Long TTLs delay recovery of crashed jobs; short TTLs make pause-induced lock loss more frequent. Base settings on measurements and recovery targets.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Separate `SETNX` then `EXPIRE` | Crash in between leaves lock without TTL | `SET key token NX PX ttl` |
| Using hostname/PID as token | Collides across acquisitions | Fresh random token per **lease** |
| `GET` then `DEL` | Race deletes a new owner's lock | Atomic Lua compare-and-delete |
| Bare `PEXPIRE` | Old owner extends new owner's lock | Lua compare-and-pexpire |
| Treating timeout as definite false | Command may have succeeded without ACK | Mark UNKNOWN, fail closed |
| Continuing work when renew returns `0` | Worker runs after losing ownership | Mark LOST, cancel, block side effects |
| Trusting Java `held` boolean alone | JVM pauses past TTL while another acquires | Track deadlines + enforce source fencing when needed |
| Using UUID token as fencing number | Random tokens carry no order | Issue monotonic numbers from reliable source |
| Assuming Redis `INCR` stays monotonic across failovers | Async replication can drop counter | Use fence source with suitable guarantees |
| Checking fence without storing at resource | Does not stop stale writes | Enforce atomic condition at database/resource |
| Using Redis lock instead of API idempotency | Retried jobs still duplicate side effects | Unique operation IDs/constraints/transactions |
| Putting all jobs under one lock key | Pointless contention and low throughput | Key by the actual resource needing exclusion |
| Unplanned reentrant locks | Same thread re-acquiring deadlocks or confuses ownership | If reentrancy is needed, explicitly design count/owner/session |
| Infinite TTL extension for slow jobs | Locks hang long after crashes | Bounded renewals and recovery |
| Running `FLUSHALL` on stuck locks | Wipes unrelated data, triggers duplicate jobs | Runbook verifying scope, owner, and impact |

## 16. Practice Exercises

### Exercise A — Release Race Analysis

A lock with a 5-second TTL is held by A. At 4.99s A runs `GET` and sees token A. At 5.00s the lock expires. B acquires a new lock; then A calls `DEL`.

Describe the outcome under GET-then-DEL versus Lua compare-and-delete. Why is comparing before sending `DEL` insufficient? If A misses the ACK from the release script, how should it safely retry?

### Exercise B — Owner-Verified Renewal

Design a test with `LEASE_MS=3000`:

1. A acquires with token A.
2. After 1 second, A renews; inspect `PTTL`.
3. Stop A from renewing until the lock expires.
4. B acquires with token B.
5. A renews with its old token; confirm it returns `0` and B's `PTTL` is not reset by A.
6. B releases, then A releases again; neither may delete the wrong lock session.

Note which measurements fluctuate with timing and which conditions cannot be assumed exact.

### Exercise C — Task Outlasting TTL and Fencing

Two workers process a customer's report. A holds a 20-second lease and fence 41, and pauses for 30 seconds. B gets fence 42, finishes the report, and updates the DB. A wakes up and tries writing stale results.

Design the table, authoritative fence issuer, atomic condition blocking A's overwrite, and the edge case where B acquired the lock but **has not yet** updated the DB fence. Provide a test proving both schedules behave safely.

### Exercise D — Calculating Heartbeat Load

A system holds 50,000 concurrent locks with a 30-second TTL, renewed every 10 seconds. Compute the steady-state average renewals/sec excluding retries. If each renewal runs a Redis script, explain why you must measure Redis CPU, p99 RTT, network, and Java queueing time.

*Check result:* `50,000 / 10 = 5,000 renewals/sec` on average, with potentially much higher bursts if workers synchronize schedules.

### Exercise E — Choosing an Architecture

Compare three approaches for a low-stakes stats recomputation job vs. a refund-issuing job:

- Redis lease + compare-and-release + retries.
- Redis lease + database fencing/versioning.
- Database claim/row lock/transaction and unique constraints.

For each job, describe failure models, ordering needs, impact of stale workers past TTL, and required test evidence before production.

## 17. Self-Check Questions

1. Why is `SET key token NX PX ttl` better than `SETNX` followed by `PEXPIRE`?
2. Should owner tokens be generated per worker ID or per acquisition attempt?
3. Why can `GET` followed by `DEL` still delete the wrong lock?
4. What does Lua compare-and-delete returning `0` mean?
5. Why is bare `PEXPIRE` a bug when a lease has changed hands?
6. When a renewal times out, can the worker assume its lease is still valid?
7. Does renewing every 1/3 of TTL guarantee you never lose a lease?
8. Why can `AtomicBoolean leaseLost` not block every stale database write?
9. How does a fencing token differ from an owner token?
10. Why must fencing tokens be checked and persisted by **the target resource**?
11. Does Redis `INCR` guarantee monotonic numbers across every failover?
12. Which failures do Redis replication/AOF/Sentinel solve, and which do they not?
13. When should you prefer database transactions/row locks over Redis locks?
14. Why is idempotency still needed even when only one worker holds a lease at a time under healthy conditions?
15. Why must you budget total heartbeat load across many locks rather than only single-script latency?

## References

- Redis, *SET*: https://redis.io/docs/latest/commands/set/
- Redis, *PEXPIRE*: https://redis.io/docs/latest/commands/pexpire/
- Redis, *DEL*: https://redis.io/docs/latest/commands/del/
- Redis, *EVAL*: https://redis.io/docs/latest/commands/eval/
- Redis, *PTTL*: https://redis.io/docs/latest/commands/pttl/
- Redis, *Distributed locks with Redis*: https://redis.io/docs/latest/develop/use/patterns/distributed-locks/
- Redis, *Replication*: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Spring Data Redis, *Redis scripting*: https://docs.spring.io/spring-data/redis/reference/redis/scripting.html/

> **Key takeaway:** Each lease acquisition must use a unique token and set its TTL atomically. Renewal uses **compare-token-then-`PEXPIRE`**, and release uses **compare-token-then-`DEL`** inside a Lua script. Those two operations keep **the lock key** safe when ownership changes, but preventing a stale worker from causing side effects past TTL requires cancellation, idempotency, and—where appropriate—fencing enforced at an authoritative resource.
