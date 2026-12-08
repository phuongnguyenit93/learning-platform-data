# Redlock: Assumptions, Trade-Offs, and Selection Criteria

## 1. Lesson Objectives and Real-World Problem

In many Java applications, multiple processes may concurrently try to process **the same resource**: generating a daily report, refreshing a product cache, dispatching a background job, or syncing data to another system. Redis is often used to create a **distributed lock** to reduce the chance of two processes doing the same work simultaneously.

A `SET lock:key token NX PX ttl` command can grant a **time-bounded lock (lease)** on a single Redis server. When systems need to tolerate failure of the lock-holding server, some consider **Redlock**: attempting to acquire the same lock across multiple independent Redis masters and considering the lock held only after winning a **majority** within a sufficiently short elapsed time.

Redlock sparks debate because it relies on assumptions about **timing, latency, clocks, and execution bounds**. A lock valid at time T does not automatically stop an old process from sending a write at time T+1. When deciding whether to use Redlock, distinguish the goal of **reducing duplicate work** from **guaranteeing data correctness**.

This lesson belongs to the **Application Patterns** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. We apply knowledge of Redis Strings, TTL, replication, Sentinel/Cluster, transactions, Java clients, and fault diagnostics to understand Redlock's mechanics and limits accurately.

After this lesson, learners will be able to:

1. Implement single-instance Redis locking with `SET NX PX`, unique tokens, and token-checked unlocking.
2. Explain the Redlock algorithm across N independent Redis masters, quorum, acquisition time, and remaining validity.
3. Identify assumptions regarding clock drift, process pauses, network latency, crash/restart, and persistence.
4. Analyze why a random unlock token **differs** from a monotonically increasing fencing token, and when write-target fencing is required.
5. Compare Redlock with database locks, optimistic concurrency, job queues, and consensus-based coordinators.
6. Design selection criteria, fault tests, monitoring, and runbooks aligned with business risk levels.

## 2. Before Choosing a Lock: What Needs Protecting?

Consider two tasks that both "should not run twice," yet carry very different consequences.

**Scenario A — Efficiency optimization:** every minute a worker refreshes a leaderboard cache. If two workers run together, Redis and the source database absorb extra load, yet the result can be rebuilt from the authoritative source. Locking helps **avoid redundant computation**; lock failures mainly waste resources.

**Scenario B — Correctness protection:** two workers receive a command to debit funds or grant a single unique voucher. Running both can produce two writes or violate invariants, causing damage that cannot be fixed by "waiting for TTL to expire." Here **correctness** must be enforced at the data source or side-effect target via transactions, unique constraints, compare-and-swap (CAS), versioning/fencing, or idempotency keys.

| Property | Lock for Performance (*efficiency*) | Lock for Correctness (*correctness*) |
|---|---|---|
| Purpose | Prevent multiple workers from doing the same work | Prevent late/stale operations from violating invariants |
| If two workers happen to run together | Extra CPU, network, DB load; tolerable | Can corrupt data or duplicate side effects |
| Can occasional lock failure be tolerated? | Yes, if measured and load-bounded | Typically no |
| Design focus | TTL, singleflight, retries, load, operational cost | Target-side invariants, fencing, transactions, idempotency |
| Testing | No load spikes; results remain rebuildable | Stale holders rejected even after GC pauses and timeouts |

**First rule:** define your invariant before picking Redlock. If a system cannot state what must stay true when two workers run concurrently, it cannot prove whether any locking scheme is sufficient.

Concrete invariant examples:

- "A report needs **one valid copy** per `tenantId/date`." Solvable with a unique constraint and upsert.
- "Balance must never go negative." Must be enforced inside ledger/DB transactions, not solely by a Redis lease.
- "A job may retry, yet its outcome commits once." Needs idempotency and conditional commits.
- "At most one worker warms a given cache key most of the time." A simple Redis lock may suffice.

## 3. Single-Instance Redis Lock: The Foundation of Redlock

### 3.1. Acquiring Properly in One Command

Core pattern:

```redis
SET lock:report:tenant7:2026-11-29 7f6d2f8e8cb24d4cb9a15d4d68c3a31f NX PX 30000
```

Where:

- `lock:report:tenant7:2026-11-29` names the resource needing mutual exclusion.
- The long value is a **unique random token for this acquisition attempt**; each new attempt generates a new token.
- `NX` writes only if the key does not exist.
- `PX 30000` sets a 30,000 ms TTL so the lock auto-expires if the client crashes.
- `OK` means the key was written; null/nil means the lock already exists and the caller does not hold it.

Never split `SETNX` and `EXPIRE` into two steps to acquire a lock. If the process crashes after step one, the key can persist forever without a TTL. `SET ... NX PX ...` checks, sets, and attaches TTL in a single Redis command.

**Tokens must differ across acquisitions**, even within the same process for the same resource. Use 128+ bits from `SecureRandom` in Java; never use fixed strings like `"locked"` or a permanent per-owner token.

### 3.2. Unlocking Must Compare the Token

Wrong:

```redis
DEL lock:report:tenant7:2026-11-29
```

If client A held a lock whose TTL expired, B can acquire a new lock on the same key. A late `DEL` from A deletes B's lock. Instead, **delete only if the value still equals A's token**.

Lua usable across Redis versions:

```lua
-- KEYS[1]: lock name
-- ARGV[1]: token generated by this acquisition attempt
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

`GET` and `DEL` inside the script execute atomically relative to other Redis commands on the server. On Redis 8.4+, Redis documentation also introduces `DELEX key IFEQ token` for conditional deletion; verify version support before relying on it, as many deployments run older versions.

**Safe unlocking does not mean holding the lock forever.** Checking the token prevents A from accidentally deleting B's lock after A expired. It does not stop A from continuing to write to SQL, HTTP APIs, object storage, or other systems after its lease expires.

### 3.3. What a Single-Instance Lock Actually Guarantees

While the key exists on **that Redis instance**, other `SET NX` attempts cannot concurrently acquire the same key. However:

- If TTL expires while the client is working, another client can acquire the lock.
- If the Redis instance crashes and loses lock keys due to missing persistence or failover, another client can acquire while the old client still runs.
- Application code can pause due to GC, OS scheduling, stop-the-world pauses, network stalls, or breakpoints.
- If the application talks to Redis via replica/Sentinel and primary changes roles, asynchronous replication properties must be accounted for.
- A single-instance lock is a **conditional lease**, not a distributed transaction spanning Redis and the protected resource.

For tasks merely aimed at curbing cache stampedes, these limits can be a sensible trade-off. For financial mutations, this lock must never be the sole correctness barrier.

## 4. Why a Lock on Primary + Replica/Sentinel Is Not Redlock

Suppose a Redis primary P replicates asynchronously to replica R:

```text
Client A               Redis P               Redis R
   |                      |                      |
   |-- SET lock NX PX --->|                      |
   |<------- OK ----------|                      |
   |                      X crash                |
   |                        (unreplicated)       |
   |                                             |
   |                         R is promoted       |
Client B                 to new primary          |
   |-------------------------------------------->|
   |-- SET same lock NX PX --------------------->|
   |<-------------------- OK --------------------|
```

A still believes it holds the lock, while B is also granted the lock because the promoted replica **lacks A's key**. Both clients can run together. This is a clear risk of relying on asynchronous failover for lock safety.

Redis Cluster does not automatically turn a primary/replica key into Redlock either: Cluster manages hash slots and per-shard failover; it does not conduct majority voting for the same lock across five independent Redis masters.

**Redlock** was proposed to reduce single-node risk by trying to acquire the lock across multiple **independent Redis masters**, rather than replicating one lock across a primary/replica setup as a voting system.

## 5. How Redlock Works

### 5.1. Architecture of N Independent Masters

The standard example uses **5 independent Redis masters** (R1–R5), never relying on replication for quorum:

```text
                 Java worker A
                       |
           same key + same random token
                       |
          +------------+------------+
          |            |            |
         R1           R2           R3
          |            |            |
         R4           R5           (independent)

  Number of Redis masters: N = 5
  Quorum: floor(N/2) + 1 = 3
  Example: succeeds on R1, R3, R5 -> majority reached.
```

Place masters across genuinely independent failure domains per infrastructure goals. Five containers on one host do not survive a host outage. Across three AZs, consider a 2–2–1 split and verify losing one AZ leaves at least 3 **reachable** nodes; cross-AZ latency is a cost to measure.

"Five masters" here **does not mean creating a five-master Redis Cluster and hashing one key into one slot**. Redis Cluster routes a key to a single owner shard; Redlock quorums span independent Redis servers, each storing **the same lock key name**.

### 5.2. Acquisition Procedure

Assume:

- Lock resource: `lock:daily-report:tenant7`.
- N = 5, quorum = 3.
- Proposed TTL tuned to workload: `T = 10,000 ms`.
- Token: a fresh sufficiently random value per attempt.
- Each connection uses a timeout significantly shorter than TTL.

Procedure:

1. Record start time using a **client-side monotonic duration clock**, such as `System.nanoTime()` in Java.
2. Attempt `SET resource token NX PX T` against **all 5 masters** with the same resource/token; prefer parallel calls with short, bounded connect/command timeouts.
3. Count commands actually returning `OK`. Only if at least 3 nodes succeed and total acquisition time is **less than TTL** consider proceeding.
4. Compute **remaining validity**, subtracting elapsed time and a safety margin for clock drift/latency; if insufficient time remains to complete work, **do not treat the acquisition as valid**.
5. On failure (no quorum, out of time, errors, insufficient validity), attempt release on **all masters**, including timed-out/unknown nodes, using this attempt's token. Retry after a bounded random delay if business logic permits.
6. Upon finishing within validity, release with token verification on all nodes; log release failures and rely on TTL to bound orphaned locks.

**Important with async:** a client-side timeout in Java does not prove the server never processed the command. An in-flight `SET` may complete after the caller timed out; clients must manage in-flight requests, clean up safely, and cap residual locks via TTL. Never just cancel a `Future` and assume Redis was untouched.

### 5.3. Majority and Validity Conditions

Let:

- `N`: number of independent masters.
- `Q = floor(N/2) + 1`: quorum.
- `T`: TTL sent with `SET`.
- `E`: elapsed time from before the first attempt until enough replies arrive.
- `D`: safety margin covering clock drift and timing error.

A conservative estimate is commonly written as:

\[
\text{MIN\_VALIDITY} = T - E - D.
\]

The client should only start work when:

\[
\text{successCount} \ge Q,\quad E < T,\quad
\text{MIN\_VALIDITY} > \text{required work duration + processing margin}.
\]

Illustrative example:

| Parameter | Value |
|---|---|
| N, Q | 5, 3 |
| TTL T | 10,000 ms |
| Acquire elapsed E | 280 ms |
| Drift/safety budget D | 120 ms (illustrative assumption) |
| Remaining model validity | 9,600 ms |

If real work can take 20 seconds, a 10-second TTL is unsuitable even with quorum. `D` **is not a universal safe constant**: analyze Redis clocks, network jitter, pauses, client responsiveness, and expiration behavior in the real environment.

### 5.4. Why Does Majority Intersection Matter?

With N=5, any two subsets of at least 3 elements must overlap. While client A holds the key with token A on 3 masters, client B should fail to get 3 `SET NX` successes **while those keys remain valid**: at least one master B needs already holds A's lock.

That reasoning **depends on timing assumptions and node state**. If keys expire, server clocks reset, nodes crash and restart without lock keys, or client A keeps running past validity, combinatorial overlap cannot stop two operations from running concurrently.

## 6. Assumptions Redlock Requires

This is the most critical part of evaluating Redlock. Every algorithm holds only under its assumed model.

| Assumption/Condition | Why Needed | If Violated |
|---|---|---|
| N independent Redis masters | Single master fault cannot wipe majority lock state | Correlated fault removes multiple locks or breaks quorum |
| Bounded-timeout `SET` operations | Client knows acquisition finished fast relative to TTL | "Quorum" achieved too late as lock nearly expires |
| Clocks advance with bounded error | TTL lifetimes align closely with validity model | Premature/late expirations, overlapping locks |
| Work finishes within validity or halts on time | Old client stops writing before new client gets lock | Stale holder and new client mutate resource together |
| Token is unique per attempt | Prevents deleting someone else's lock; separates old/new owners | Wrongful releases and untraceable ownership |
| Client handles retries, timeouts, partial success | Never misread timeout as "definitely no lock" | Keys linger until TTL, higher contention, hard-to-measure faults |
| Master crash/restart durability managed | Prevents node losing lock keys and rejoining quorum too early | Two clients achieve quorum in overlapping spans |
| Application respects lease limits | Lock is only time-bounded coordination | Misused as correctness guarantee without target guard |

### 6.1. Client Clocks and Redis Clocks Are Not Identical

In Java, `System.nanoTime()` measures **elapsed duration within one process**. However, Redis key expiration relies on the Redis server's timekeeping; client-side monotonic elapsed measurements do not make server TTLs immune to wall-clock shifts.

Current Redis documentation warns that expiration does not rely purely on monotonic clocks; wall-clock jumps can affect Redlock reasoning. NTP sync, blocking manual clock jumps, and clock monitoring are **risk mitigations**, not mathematical proofs that every lease is always safe.

### 6.2. Network Partitions Are Not "Quorum Is Always Enough"

Quorum reduces the chance two partitioned groups both win a majority while lock keys remain alive as expected. Yet if connectivity flickers, `SET`/`DEL` time out, server clocks shift, or a worker pauses past validity, having "won quorum" in the past does not entitle it to run forever.

Clients must enforce a **local deadline** and check authority right when performing side effects. Past deadline, the safe rule is stopping work or relying on target-side version/fencing checks.

### 6.3. Crash, Persistence, and Restart

Suppose A acquires on R1/R2/R3 for 30 seconds. R1/R2/R3 crash and restart without their lock keys before 30 seconds pass. B can win a new quorum while A is unaware anything happened.

Therefore:

- Never assume a restarted node keeps locks unless persistence guarantees are proven.
- Verify AOF/RDB/fsync, filesystem behavior, startup paths, quorum rejoin, and failure domains.
- Consider a **delayed restart/quarantine** policy so a node that lost lock state stays out of quorum until all prior leases could have expired under bounded timing assumptions.
- When strict correctness is mandatory across all persistence/network/clock faults, choose consensus/fencing designs; Redlock cannot substitute.

Check exact Redis docs and deployed versions for restart/durability details; application backups do not equate to preserving live lease state at every instant.

## 7. Classic Counterexample: Process A Pauses

Suppose A acquires a 30-second lock and prepares to overwrite a file:

| Time | Worker A | Worker B | Resource |
|---|---|---|---|
| T=0 | A wins quorum, gets random token A | | File v1 |
| T=2 | A reads file v1 and computes; Java hits GC pause | | File v1 |
| T=30+ | A's lease expires | | File v1 |
| T=31 | Still paused | B wins quorum, gets token B | File v1 |
| T=33 | | B writes file v2 | File v2 |
| T=40 | A resumes, sends write prepared from v1 | | **Can be overwritten by A** |

When B acquires the lock, A can still be alive, holding open connections to storage, and authorized to call APIs. Redis has no way to abort writes already leaving A.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis master group
    participant S as Storage / DB
    participant B as Worker B
    A->>R: Acquire Redlock token A, TTL 30s
    R-->>A: Quorum OK, validity > 0
    A->>S: Read old state
    Note over A: Pause longer than validity
    Note over R: Token A TTL expires
    B->>R: Acquire token B
    R-->>B: Quorum OK
    B->>S: Write B's result
    Note over A: A resumes after pause
    A->>S: Write A's stale result
    Note over S: Without CAS/fencing, A can overwrite B
```

If A calls Lua compare-and-delete release, it **does not delete** B's lock. That is right for lock management—yet A's stale write may still have landed.

**Technical conclusion:** a random token proves *who is allowed to release the current lock key*; it does not prove *who is allowed to write to an external resource right now*.

## 8. Fencing Tokens: Guardrails at the Write Target

### 8.1. Difference Between the Two Token Types

| Random Redlock Token | Fencing Token |
|---|---|
| Purpose: identify an attempt for safe release | Purpose: block stale holders from writing after newer holders |
| Example: `a63c...`, `b821...` | Example: 101, 102, 103 |
| Unique, unpredictable | **Monotonically increasing** in accepted grant order |
| Does not tell which attempt is newer | Tells which attempt has higher order |
| Checked by compare-and-delete | Checked and persisted by **target resource/server** |
| Redlock generates random tokens itself | Basic Redlock **does not auto-generate** durable, strictly ordered fencing tokens |

Suppose a resource stores `last_fence = 102`. Worker A arrives late with fence 101 to write. The target server checks:

```text
if request.fence < resource.last_fence:
    reject stale write
else:
    apply write according to domain rules
    resource.last_fence = request.fence
```

This comparison must execute **atomically with the resource update**. Checking the fence at an API gateway and issuing a separate write to the DB reintroduces a race between check and write. Handle fences via transactional DB updates, object metadata CAS, or stateful resource servers.

### 8.2. SQL Example Protecting Job Results

Suppose table `report_state` contains:

```sql
CREATE TABLE report_state (
    report_id TEXT PRIMARY KEY,
    latest_fence BIGINT NOT NULL,
    status TEXT NOT NULL,
    payload JSONB
);
```

A worker holding fence 102 wants to save a report; illustrative PostgreSQL statement:

```sql
UPDATE report_state
SET latest_fence = :fence,
    status = :status,
    payload = CAST(:payload AS jsonb)
WHERE report_id = :report_id
  AND latest_fence < :fence;
```

If A arrives with fence 101 after B wrote fence 102, A's affected row count is 0: the target **rejects the stale worker**.

**Requirement:** fences must come from an authoritative monotonic source, not an async single Redis `INCR` claimed safe across every failover. Reliable fences typically require a durable sequence, transactional DB row/sequence, or consensus coordinator. If you already need and operate that source, evaluate whether handling concurrency directly in the DB is simpler than Redlock.

The SQL pattern also requires business rules for equal fences, missing report rows, and mid-step worker crashes. Having a numeric column does not automatically protect every side effect.

### 8.3. Fencing Has Conditions Too

Fencing works only when **every operation mutating the resource passes through the fenced target**, including batch tools and admin scripts. If any write path bypasses the check, stale workers can still corrupt data.

For outbound emails or third-party payment APIs, no endpoint accepting fencing tokens may exist. Use **receiver-supported idempotency keys**, unique constraints, and state workflows at an authoritative store. Never treat Redlock as guaranteeing an email or transfer "definitely occurs once" if the receiver lacks idempotency.

## 9. Debate on Redlock: What Has and Has Not Been Proven?

Official Redis documentation presents Redlock as a distributed locking algorithm stronger than a single instance under certain failure models, while openly linking analyses and critiques of its correctness.

Arguments supporting Redlock:

- N independent Redis masters, each setting the same key with TTL and a per-attempt token.
- Any two majorities overlap; while leases on a majority remain valid within a **computable time bound**, two clients cannot both hold majorities.
- Short timeouts and measuring acquisition time bound "acquiring a lock too slowly."
- TTLs and cooperative unlocking provide self-healing release so crashed workers do not hold locks forever.

Martin Kleppmann's prominent critique distinguishes **efficiency** from **correctness**: leases can expire during worker pauses allowing stale writes, and Redlock does not natively produce monotonically increasing fencing tokens. Moreover, clock and timing bounds in distributed systems cannot always be strictly guaranteed.

Redlock's author published responses defending its assumed model; current Redis docs emphasize reading the debate and recommend considering fencing for consistency/correctness-critical workloads. This is neither proof that every Redlock usage is dangerous nor a blanket guarantee that Redlock survives all failures safely.

**Responsible engineering evaluation:** state the failure model, business invariants, stale-writer defenses, and test evidence. Never pick or dismiss Redlock based solely on "Redis has quorum so it's 100% safe" or "a blog post says never use it anywhere."

## 10. When Redlock Helps, and When to Choose Another Approach

### 10.1. Decision Matrix

| Scenario | Approach to Consider | Why |
|---|---|---|
| Refreshing hot-key cache, rebuildable report | Singleflight or single-instance Redis lock, TTL, retries | Lock failure mainly causes duplicate work; simple to run |
| Multiple workers avoiding duplicate work, wanting multi-node lock HA | Redlock **if** timing assumptions hold and residual risk is accepted | Quorum can improve lease-service availability over one node |
| Coordinating repeatable work steps reliably | Durable queue + idempotent consumers, job ownership/claims | Queues and retries fit job lifecycles better than bare locks |
| Updating a SQL row, guarding lost updates or constraints | DB transactions, unique constraints, optimistic locks, `SELECT FOR UPDATE` | Invariants are enforced atomically at the source of truth |
| Granting unique resources / blocking stale writers | Consensus-backed coordinator + target fencing, or DB serializable/CAS | Requires verified order/conditions at commit time |
| One-time payment/notification per business key | Idempotency keys, outbox, unique constraints, transaction state | Side effects must be deduplicated at reception |
| Processing high-volume distributed jobs | Streams/queues with consumer groups, retries, dedup | Per-job locks cannot replace durable delivery/ACKs |
| Long-running jobs of unknown length | Coordinator with lease renewal + fencing, or split into short idempotent steps | A fixed TTL cannot bound arbitrary stalls |

### 10.2. Redlock Is Reasonable When

A system can consider Redlock if all of the following are explicitly addressed:

1. **Two workers running together does not break invariants**, or the write target already protects invariants via versioning/CAS/fencing/idempotency.
2. N independent Redis masters reside in separate failure domains with stable connectivity; surviving masters meet quorum under target infra faults.
3. Tasks are short with fairly bounded execution times; TTL and deadlines have headroom backed by measured data.
4. Clients measure elapsed time, enforce short timeouts, generate random tokens, clean up across all nodes, and apply proper retry/backoff.
5. Operations can monitor clocks, RTT, GC pauses, restarts, and remaining validity, and know when to fail closed.
6. Network partitions, client pauses, node loss, and lock-losing restarts have been tested in staging with acceptable residual risk.
7. Operational cost of 3–5+ independent Redis masters is justified by measured value.

If many of these are missing, a simpler or stricter mechanism aligned with requirements is usually more effective and easier to verify.

### 10.3. Redlock Should Not Be the Sole Protection When

- Tasks trigger irreversible side effects like debiting money, granting irrevocable permissions, or unguarded writes without CAS.
- You cannot stop an old worker from writing past pause/TTL.
- You need linearizability / strict mutual exclusion across arbitrary network, process, and clock faults beyond Redlock's model.
- The deployment only runs one replicated Redis Cluster and calls it a "Redlock quorum."
- Time cannot be monitored or bounded and TTLs are guessed arbitrarily.
- Existing DB transactions/unique keys already solve the problem cleanly without adding five Redis masters.

## 11. TTL, Renewal, and Expiration Strategies

### 11.1. Choosing TTL from Measured Data

Suppose a job has this runtime distribution:

| Illustrative Metric | Value |
|---|---|
| P50 | 400 ms |
| P99 | 2,800 ms |
| P99.9 | 7,500 ms |
| Max in tests | 11,000 ms |
| Extreme observed GC pause | 4,000 ms |
| Peak acquire time | 300 ms |

A 3-second TTL would expire mid-flight for many jobs. A 60-second TTL holds locks too long on crashes, hurting throughput and recovery speed. Base the choice on **impact of duplicate execution**, peak runtime, and ability to abort/roll back work.

Never treat `P99` as an absolute upper bound: long-tail pauses, network hiccups, and external APIs can exceed it. Keep "lock-held" phases short by preparing non-exclusively and committing via CAS whenever possible.

### 11.2. Lease Renewal (*Lock Extension*)

Some Redlock libraries support extending TTL across nodes after checking tokens. Principles:

1. Only the node holding the matching token may extend TTL.
2. Extension must reach quorum before old validity expires, recalculating safe remaining time.
3. Extension latency, errors, and timeouts count against remaining validity.
4. If extension misses quorum or exceeds deadline, the worker **loses exclusive execution rights**; halt or rely on target fencing/idempotency.
5. Cap total extensions and lock hold duration to prevent stuck locks from starving resources.

Lease renewal does not make ownership permanent "until the process dies." If Java pauses longer than TTL, renewal callbacks pause too, allowing another worker to take the lock.

### 11.3. Fail-Open or Fail-Closed?

- **Fail-open:** run work anyway when lock acquisition fails. Valid only if duplicate execution is harmless and policy prioritizes availability.
- **Fail-closed:** refuse side effects without lock/validity; return a retryable error, requeue the job, or abort per workflow.
- **Fallback:** fall back to DB CAS/unique constraints or a backup queue, rather than silently dropping to a weaker lock while claiming identical safety.

Decide this upfront in design, never ad hoc during a Redis outage.

## 12. Redlock Pseudocode and Java Example

### 12.1. Algorithm Pseudocode

```text
function tryAcquire(resource, ttl, masters[5]):
    token := cryptographically_random_unique_value()
    start := monotonic_now()

    outcomes := SET resource token NX PX ttl
                on all masters, in parallel, with bounded timeouts

    elapsed := monotonic_now() - start
    quorum := 3
    driftBudget := configuredMeasuredConservativeMargin
    remaining := ttl - elapsed - driftBudget

    if count(outcomes == OK) >= quorum and remaining > requiredWorkBudget:
        return Lease(resource, token, monotonic_now() + remaining)

    compareAndDelete(resource, token) on all masters
    // Handle timed-out requests that may complete late.
    // Bounded retries with randomized delay.
    return NotAcquired

function release(lease, masters):
    compareAndDelete(lease.resource, lease.token) on all masters
    record per-node outcomes
```

This is an **algorithmic model**, not a production library. The hard parts in real implementations are deadline enforcement, timeout handling, in-flight cleanup, multi-node cleanup, drift budgets, extensions, retries, and side-effect safety.

### 12.2. Java: Generating Unique Tokens and Checking Deadlines

Java example illustrating a lease-aware API; Redis interfaces are simplified to stay independent of specific Lettuce/Jedis versions:

```java
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.concurrent.TimeUnit;

final class LockTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String newToken() {
        byte[] bytes = new byte[20]; // 160-bit random token
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }
}

record Lease(
    String resource,
    String ownerToken,
    long deadlineNanoTime
) {
    boolean hasEnoughTime(long reserveNanos) {
        // Use only for elapsed duration; never treat nanoTime as epoch time.
        return deadlineNanoTime - System.nanoTime() > reserveNanos;
    }
}

final class RedlockTiming {
    static long elapsedMillis(long startedAtNanoTime) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanoTime
        );
    }

    static long remainingMillis(
        long ttlMillis, long startedAtNanoTime, long driftBudgetMillis
    ) {
        return ttlMillis - elapsedMillis(startedAtNanoTime)
                - driftBudgetMillis;
    }
}
```

Java 17 provides `HexFormat`. On older Java environments, convert bytes to hex accordingly. This snippet covers only tokens and deadlines; **do not claim to have implemented Redlock** without per-node quorum logic.

One way to structure node interfaces:

```java
interface RedisLockNode {
    // Sends SET NX PX; timeout means state may be unknown.
    AcquireOutcome tryAcquire(
        String resource,
        String token,
        long ttlMillis,
        long timeoutMillis
    );

    // Lua compare-and-delete or equivalent conditional delete command.
    ReleaseOutcome releaseIfOwned(String resource, String token);
}

enum AcquireOutcome {
    ACQUIRED,
    BUSY,
    UNKNOWN_TIMEOUT,
    FAILED
}

enum ReleaseOutcome {
    RELEASED,
    NOT_OWNER_OR_EXPIRED,
    UNKNOWN_TIMEOUT,
    FAILED
}
```

`UNKNOWN_TIMEOUT` is a distinct state because the request may have reached Redis while the response dropped. Never log or assume every timeout means "lock not acquired." Fresh tokens per attempt distinguish leftover locks. When acquisition fails, release by token on **all** masters and let TTL clean up requests arriving even after cleanup.

### 12.3. Java Clients and Redis Cluster

In a proper Redlock setup:

- Create clients pointing to each **independent Redis master**, not one `RedisClusterClient` targeting 5 shards as if each shard held a copy of the same lock key.
- Define per-node timeouts, TLS/ACL connections, and appropriate pools.
- Emit metrics for acquire success/failure, elapsed time, remaining validity, per-node timeouts, and extension failures.
- Stop work when validity runs low or fencing/idempotency rejects writes.
- Cap concurrency and apply jittered backoff under contention; never tight-loop retries endlessly.
- If using a community Redlock library, inspect its semantics for async acquires, partial cleanup, extensions, Redis node permissions, and version compatibility.

If the app already uses Spring Data Redis with a Redis Cluster for caching, **do not assume you can reuse that cache cluster as Redlock**. Separate cache and lock infrastructure per risk and cost, and check library docs before deciding.

## 13. Choosing Deployment Architecture for Redlock

### 13.1. Independent Failure Domains

Suppose 5 Redis masters span three AZs:

| AZ-A | AZ-B | AZ-C |
|---|---|---|
| R1, R2 | R3, R4 | R5 |

Losing AZ-A leaves R3, R4, R5: exactly quorum 3. Losing AZ-C leaves 4 nodes. This survives **one AZ outage** by node count, assuming network and restart procedures hold. Still, any AZ with 2 nodes is a **single major failure domain** worth 2 votes; losing one more master breaks quorum.

Evaluate infrastructure across:

- Real failure domains: physical hosts, AZs, network, power, storage volumes.
- Anti-affinity placement rules; never place two Redlock nodes on one host.
- p99 RTT between Java clients and each Redis node, including cross-AZ spikes.
- Risk of simultaneous maintenance across masters breaking quorum.
- Post-crash restart policies, persistence, and when a node may rejoin.
- TLS/ACL rules; never expose lock services to the Internet.
- RAM limits, `maxmemory`, and eviction. Evicting lock keys before TTL breaks the model; **never use an eviction policy that drops lock keys under memory pressure**.

### 13.2. Lock Namespaces and Redis Data Types

Locks fit in Strings with TTL. Unlike business models using Hashes/Sets/Sorted Sets/Streams, Redlock needs no complex structures.

However, **do not mix critical coordination locks into an evictable Redis cache**. If Redis runs `allkeys-lru` for cache data, lock keys can get evicted too. Size resources/policies appropriately and isolate instances when risk requires.

Use clear scoped keys:

```text
lock:cache-refresh:tenant7:product42
lock:report:tenant7:2026-11-29
lock:catalog-sync:sourceA:partition3
```

Never put unprotected secrets or sensitive identifiers in key names. Include tenant/resource/generation so distinct job classes cannot collide in the same lock namespace.

### 13.3. Securing the Lock Service

An actor allowed `DEL`, `FLUSHALL`, `CONFIG`, or server clock changes can break locks unexpectedly. Enforce private networks, TLS, least-privilege ACLs, secret rotation, restricted admin commands, and configuration-change monitoring.

If Redis uses persistence/backups, protect AOF/RDB files and client credentials. Never log sensitive tokens or full credentials. Lock tokens do not replace authentication; they only distinguish acquisition owners.

## 14. Failure Modes to Anticipate

| Incident | Impact | Mitigation/Condition |
|---|---|---|
| One master dies | Quorum likely still achievable | Short timeouts, cleanup, member monitoring |
| Two masters die in 5-node setup | Down to bare quorum 3 | Measure latency spikes and remaining capacity |
| Three masters die | Cannot reach new quorum | Fail closed or execute defined fallback |
| Node crashes and restarts losing keys | Duplicate locks possible within lease window | Persistence or rejoin quarantine; never rely solely on lock |
| Java GC pause > TTL | Old worker can write late | Deadlines, target-side fencing/idempotency |
| NTP/wall clock shift | Key expiration diverges from TTL model | Clock monitoring, forbid sudden steps, track residual risk |
| Network partition | Timeouts, unknown request outcomes | Quorum + bounded timeouts + cleanup + retry policy |
| Client reconnects via wrong topology | Lock semantics silently break | Connect independently; test restarts/failovers |
| Redis evicts some lock keys | Locks vanish before TTL | Disable eviction for lock keys, cap memory usage |
| Client releases wrongly | Could delete new client's lock | Compare-and-delete with per-attempt tokens |
| Holding locks too long | Overruns TTL or prolongs contention | Keep locked work short, bounded renewal, deadlines |
| Two jobs emit same side effect | Double processing | DB unique keys/idempotency/outbox at target |

### 14.1. Why Retries Are Not Harmless

Suppose A times out on acquire after three Redis masters actually applied `SET`; A immediately retries with a new token. The old attempt's orphaned keys remain for the TTL, blocking A itself from winning quorum and stalling other workers. Therefore:

- Distinguish `BUSY` from `UNKNOWN_TIMEOUT`.
- Clean up the old attempt's token across all Redis instances.
- When timed-out requests may finish late, accept waiting out TTL or use explicit unknown-state handling.
- Use randomized backoff and cap total business wait time.
- Avoid retrying the same token as if locks were reentrant.

### 14.2. Is a Lock a Queue?

No. A lock states "who may hold temporary exclusive execution," without durably storing work items, attempt counts, wait order, or ACKs.

For reliable job distribution, use Redis Streams/consumer groups, a message broker, or a DB job table with retries, dead-letter handling, and idempotency. Consumer groups can redeliver jobs after crashes; deduplication logic belongs in business processing. Redlock can **supplement** a critical step, never replace durable queues.

## 15. Decision Flow by Correctness Level

Walk through a decision chain:

```text
Can multiple workers run the same job?
  |
  +-- No --> No distributed lock needed.
  |
  +-- Yes
       |
       +-- Can duplicate execution corrupt data/side effects?
       |       |
       |       +-- Yes --> Protect invariants at DB/target via
       |       |         unique/CAS/transaction/fencing/idempotency.
       |       |         Only then consider locking to cut contention.
       |       |
       |       +-- No --> Optimize for duplicate-work cost.
       |
       +-- Is one Redis node with token + TTL enough per SLO?
               |
               +-- Yes --> Use monitored single-instance lease.
               |
               +-- No --> Have 3/5 independent Redis masters,
                            timing budgets, and ops maturity?
                            |
                            +-- Yes --> Consider Redlock,
                            |         still guard against stale holders.
                            |
                            +-- No --> Use a better-suited coordinator
                                      or transactional approach.
```

### 15.1. Redlock Acceptance Checklist

| ID | Verification Question | Expected Evidence |
|---|---|---|
| D1 | What correctness condition must hold? | Documented invariant, classified efficiency vs. correctness |
| D2 | What protects invariants if a lock expires? | DB transactions, CAS, fencing/idempotency, integration tests |
| D3 | Are Redis masters genuinely independent? | Host/AZ topology diagram, no replication acting as voters |
| D4 | Are quorum and timeouts tuned properly? | N, Q, per-node timeouts, deadlines, retry policies |
| D5 | Are TTL and drift budgets measured? | Job runtime distributions, RTT, GC pauses, remaining validity |
| D6 | Are tokens random and releases safe? | Token-mismatch and expire-then-reacquire tests |
| D7 | Do crashes/restarts preserve or quarantine lock state? | Restart runbook, persistence, state-loss quarantine |
| D8 | Can stale workers be stopped? | Deadline + fencing/idempotent commit tests |
| D9 | Are infra failures monitored? | Clocks, timeouts, quorum, latency, evictions, restarts |
| D10 | Were concurrent failures tested? | Fault-injection report and remaining risk bounds |

If D1 or D2 fails on a correctness-critical workload, never substitute "Redlock reached quorum" for target-side write guards.

## 16. Reproducible Test Scenarios

### 16.1. Single-Instance Lock Test

1. Client A succeeds with `SET NX PX` using token A.
2. Client B receives nil on the same key while A's lock lives.
3. Wait for A's TTL to expire; B succeeds with token B.
4. A calls Lua release with token A; **B's lock stays intact**.
5. B calls Lua release with token B; B's lock is deleted.

This tests basic compare-and-delete, not full Redlock safety.

### 16.2. Quorum Test on 5 Independent Instances

| ID | Fault Injection | Expected Outcome |
|---|---|---|
| Q1 | All 5 alive, stable RTT | Acquires ≥3 with positive validity |
| Q2 | 1 Redis unresponsive | Acquires across remaining 4 without hanging |
| Q3 | 2 Redis unresponsive | Acquires exact quorum of 3 while remaining nodes are healthy |
| Q4 | 3 Redis unresponsive | Fails acquisition; cleans up; fails closed/falls back per policy |
| Q5 | Only 2 OK, 3 BUSY | Does not claim lock; releases partial successes |
| Q6 | 3 OK but E nears TTL | Rejects due to insufficient remaining validity |
| Q7 | `SET` times out then completes late | Never treats timeout as NO-LOCK; avoids infinite lock holds |
| Q8 | Two clients contend concurrently | Never claims overlapping valid leases under normal timing assumptions |
| Q9 | GC pause longer than TTL | Old worker fails to commit stale write when fenced |
| Q10 | Node restarts losing lock keys mid-lease | Risk detected; quarantine/rejoin follows policy |
| Q11 | Wall clock jumps in isolated staging | Observe expiry shift and document residual risk |
| Q12 | Redis memory pressure/eviction | Lock keys never evicted early, or NO-GO |
| Q13 | Release with wrong token | Leaves current holder's lock untouched |

### 16.3. Stale Holder Test with Versioned DB

Create two workers and two synchronization barriers:

```text
A acquires lease/fence=101
A reads data
A pauses before DB UPDATE

A's lease expires
B acquires lease/fence=102
B UPDATE DB SET last_fence=102 -> COMMIT

A resumes
A UPDATE DB WHERE last_fence < 101
=> 0 rows affected / rejected
```

In this test, **the DB enforces the fence**. Removing the version/fence condition lets A overwrite B even though A's Lua unlock is completely safe. This lets learners directly verify the difference between "lock was granted" and "permitted to write right now."

### 16.4. What Do Certain Tests Fail to Prove?

- One million zero-collision runs in a fault-free lab **do not prove** safety against rare pauses or clock jumps.
- Healthy quorum dashboards **do not prove** side effects cannot run twice.
- Not seeing a lock key after release **does not prove** every node converged if `SET`/`DEL` timed out.
- Positive TTL on one Redis master **does not prove** quorum validity remains sufficient.
- Having Redis backups **does not prove** safe restarts for live active leases.

## 17. Monitoring and Operations Runbook

### 17.1. Application Signals to Instrument

| Suggested Custom Metric | Meaning |
|---|---|
| `redlock_acquire_attempts_total` | Total attempts per resource/workload |
| `redlock_acquire_success_total` | Attempts winning quorum and sufficient validity |
| `redlock_acquire_failure_total{reason}` | No quorum, busy, timeout, insufficient validity |
| `redlock_acquire_elapsed_ms` | Time taken to obtain quorum |
| `redlock_min_validity_ms` | Remaining lease when work begins |
| `redlock_node_timeout_total{node}` | Which node is failing to respond reliably |
| `redlock_release_failure_total` | Failed/unknown cleanups |
| `redlock_extension_failure_total` | Renewals failing to hit quorum |
| `work_stale_fence_rejected_total` | Write target rejecting stale holders |
| `work_duplicate_attempt_total` | Jobs seeing two attempts for one business ID |
| `work_idempotency_rejected_total` | Duplicate side effects blocked by idempotency |

These names are **suggested application metrics**, not built-in Redis `INFO` fields. Pair them with Redis node health, latency, command timeouts, memory, `evicted_keys`, restarts, TLS certificates, clock offsets, and membership/rejoin logs.

Alert on failure rates, latency, quorum loss, tight validity margins, retry spikes, and stale fence rejections. Mild contention can be normal; sudden spikes paired with rising DB QPS warrant investigation.

### 17.2. Runbook When Locks Cannot Be Acquired

1. Inspect the reason: `BUSY` (held), `NO_QUORUM`, `TIMEOUT_UNKNOWN`, or insufficient validity.
2. Check each Redis master: liveness, network, ACL/TLS, latency, time sync, evictions/restarts.
3. Never let workers bypass locks "just to catch up" on correctness-critical workloads without alternate protection.
4. Bound retries/backoff; if an AZ caused quorum loss, restore fault domains before raising traffic.
5. When replacing nodes, follow quarantine/rejoin steps so lock state is not lost mid-lease window.
6. Verify side-effect outcomes using business IDs and target versions/fences, never solely via "lock acquired" logs.
7. Document root causes and tune TTLs/timeouts/placement based on evidence.

### 17.3. Runbook When Two Workers Run Simultaneously

1. First protect target invariants: halt the worker with the older fence and block invalid commits.
2. Collect tokens, acquisition timestamps, remaining validity, clock offsets, GC pauses, Redis restarts/evictions, and retries.
3. Audit actual data: were there double writes, duplicate events, double charges, or overwritten files?
4. If side effects lacked idempotency/fencing, follow approved business rollback/compensation procedures.
5. Add deterministic tests reproducing the failure order and re-evaluate Redlock versus another coordinator.

## 18. Selection Example: Refreshing a Product Category Cache

A Java service runs 20 `catalog-api` replicas. When a large category cache expires, many requests rush to rebuild the `category:8:top-sales` Sorted Set from the DB.

**Goal:** cut duplicate DB queries. Category data is completely rebuildable from SQL and transaction tables; two workers computing concurrently merely wastes load. Final cache writes must follow computation version/epoch.

One approach:

1. Use **singleflight** within each JVM to coalesce concurrent misses in the same process.
2. If instances still race, use one single-instance Redis lock `SET NX PX` with unique tokens to reduce active workers.
3. Apply TTL, jitter, backpressure, and cache-aside fallback when the lock is busy. Any worker committing results checks version/epoch so stale computations never overwrite newer ones.
4. Consider Redlock only if multi-node lock HA is a measured requirement justifying 5 independent Redis masters.
5. Monitor duplicate computations, p99 DB latency, cache misses, acquire failures, and stale-version rejections.

Here, **correct results** are protected by cache version/epoch; the lock is a cost optimization. Redlock is not inherently better than singleflight or a single-instance lock when the goal is merely taming query storms.

## 19. Counterexample: Debiting Funds and Allocating a Scarce Resource

Suppose two workers receive "debit 100,000 VND from account A," and the system tries using Redlock to ensure only one executes.

Even if only one worker wins quorum at a time per lease model, this can still happen:

- Worker A holds the lease, pauses right after calling the payment API.
- TTL expires; worker B wins the lease and calls the API again.
- A resumes or a late API reply arrives; two real charges occur if the payment side lacks idempotency.

A better design requires:

- A unique **business idempotency key** for the payment command.
- Transactions/unique constraints tracking command state at the source of truth.
- Status verification/reconciliation instead of blind retries after timeouts.
- Outbox/workflows publishing events from committed state and handling duplicates.
- Fencing/CAS if an external resource can verify ordered tokens.

Redlock, if used at all, only **reduces concurrent workers**, while the "never debit twice" invariant must be enforced at the business write target.

## 20. Practice Exercises

### Exercise 1 — Single-Instance Redis Lock in Java

Using Jedis or Lettuce against test Redis:

1. Implement acquire using `SET NX PX` and a `SecureRandom` token.
2. Implement release via Lua compare-and-delete.
3. Run two workers on the same key; verify only one gets `OK` while TTL holds.
4. Let A expire and B take the lock; verify A's release does not delete B's lock.
5. Add retries/backoff and metrics; never embed real passwords in source code.

### Exercise 2 — Simulating 5 Masters and Quorum

Launch 5 independent Redis servers in staging—never use replicas of a Sentinel/Cluster as 5 voters. Implement acquire/cleanup per section 5, measure E and `MIN_VALIDITY`, and test losing 1, 2, and 3 nodes.

**Deliverable:** table of attempt IDs, hashed/masked tokens, OK node counts, elapsed times, drift budgets, validity, SUCCESS/FAIL decisions, and reasons.

### Exercise 3 — Stale Holder and Fencing

Create `report_state` with `latest_fence`. Pause worker A after reading, wait for TTL expiry, and let B commit with a higher fence. When A resumes, the DB must reject the stale-fence update. Drop the fence condition to demonstrate the contrast.

**Deliverable:** timeline and SQL outcomes before/after fencing, explaining why token-checked unlocking alone does not protect writes.

### Exercise 4 — Architectural Choices

For these three scenarios, create a decision table:

- Rebuildable product cache where two concurrent jobs raise DB cost.
- A worker granting a single-use limited voucher with a DB unique constraint.
- A money-transfer flow calling a third-party API supporting idempotency keys.

For each case, state the invariant, duplicate-execution failure, primary tool (singleflight/single Redis lease/Redlock/DB/consensus/queue), and test evidence.

### Self-Assessment Questions

1. Why should `SETNX` followed by `EXPIRE` not replace `SET NX PX`?
2. Why does a random token suffice for safe unlocking yet fail as a fencing token?
3. With 5 Redis masters, what is the quorum? What happens if 3 masters do not reply?
4. Why must acquisition elapsed time be subtracted from TTL before starting work?
5. Why does Redlock require independent Redis masters rather than async replicas of one primary?
6. Is a 5-master Redis Cluster automatically equivalent to Redlock? Why or why not?
7. If a Java worker pauses longer than TTL, what can happen even with a bug-free unlock script?
8. What mechanism stops a stale worker from overwriting newer data in a transactional DB?
9. If a `SET` command times out, is it guaranteed Redis did not write the key?
10. Why do `WAIT` or extra replicas not turn Redis locks into synchronous multi-system transactions?
11. When is Redlock cost- and HA-justified? When should you pick DB CAS/unique constraints or a consensus coordinator?
12. Why must eviction policies and crash/restart behavior be checked when storing lock keys in Redis?

## 21. References and Version Notes

Read the original references closely, particularly assumption analyses and critiques; Redis commands and Java APIs evolve across versions, so check your target versions before deploying:

- [Redis — Distributed Locks with Redis / Redlock](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): algorithm, N masters, quorum, validity, retries, extensions, clock and fencing warnings.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): `NX`, `PX`, and single-command acquisition.
- [Redis — DELEX](https://redis.io/docs/latest/commands/delex/): conditional unlocking where supported (Redis 8.4+).
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): executing Lua scripts for server-side compare-and-delete.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication and failover properties.
- [Martin Kleppmann — How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html): analysis of stale holders, fencing tokens, failure models, and correctness.
- [antirez — Is Redlock safe?](https://antirez.com/news/101): technical response from Redlock's creator explaining assumptions and points of disagreement.
- [etcd — API guarantees](https://etcd.io/docs/): reference for consensus-backed coordinators with ordered revisions.
- [Apache ZooKeeper — Recipes and solutions](https://zookeeper.apache.org/doc/current/recipes.html): coordination patterns and ordered locks in consensus systems.

**Production takeaway:** Redlock is a protocol for obtaining a **time-bounded lease** across a majority of independent Redis masters under explicit clock and timing assumptions. It helps coordinate tasks and reduces single-instance risk, yet does not automatically halt stale workers from writing after lease expiry. When correctness carries severe consequences, enforce invariants via transactions, CAS, fencing, or idempotency right at the write target; adopt Redlock only when its benefits and limits are proven by design and testing.
