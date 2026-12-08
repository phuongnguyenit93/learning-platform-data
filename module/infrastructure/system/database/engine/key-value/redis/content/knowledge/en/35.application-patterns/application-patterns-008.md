# Leases, Fencing Tokens, and Safety Limits When a Process Stalls

## Objectives and Context

In the **Application Patterns** chapter of the **DATABASE_ENGINE_KEY_VALUE_REDIS** module, Redis can coordinate work across multiple Java processes using atomic operations on Strings and TTL. For instance, ensuring only one instance runs a leaderboard recalculation job, generates a report, or processes an entity at a time. A common approach is creating a **lease** in Redis: temporary permission tied to a key with an expiration.

However, there is an easily underestimated risk: a process holding a lease can **stall**, pausing due to stop-the-world GC, OS scheduling, network disconnection, or VM suspension. Redis still lets the lease expire and grants permission to another process. When the old process resumes, it can execute a dangerous write despite **no longer holding ownership**.

This lesson connects Redis Strings, TTL, Lua scripting, replication, Redis Cluster, and Java clients with **fencing tokens**: a monotonically increasing sequence number that **the target resource** uses to reject requests from a stale lease holder.

After this lesson, you will be able to:

1. Distinguish **mutex/lock**, **lease**, **owner token**, **fencing token**, and **idempotency key**.
2. Grant, renew, and release leases using Lua with ownership checks.
3. Analyze stale-worker failures after GC pauses, timeouts, network partitions, and failovers.
4. Design a target resource that checks fencing tokens **atomically with the write**.
5. Identify limits of Redis `INCR` counters under asynchronous replication, restarts, or eviction.
6. Use Java/Spring Data Redis, SQL guards, metrics, and fault experiments to choose mechanisms suited to business criticality.

> **Assumptions:** Examples focus on self-managed open-source Redis and a task running across multiple Java instances. A SQL DB stores business results. Redis leases primarily help avoid duplicate work; all stale-write protections must be verified at the target resource. If Redis itself is the primary data store, or the task writes to an external service, design protective boundaries corresponding to that specific resource.

## 1. Concepts Not to Confuse

| Concept | Example | What Problem Does It Solve? | What Does It Not Solve? |
| --- | --- | --- | --- |
| **Distributed lock** | Redis key present while one worker holds permission | Limits multiple workers from starting the same work together | An old worker can continue after losing the lock |
| **Lease** | Permission with a 30-second TTL | Auto-releases permission if holder crashes or disconnects | TTL cannot preempt CPU, threads, or already-sent requests |
| **Owner token** | Random UUID `6f1e...` stored as lock value | Only the matching holder can renew/delete the lock | UUIDs have no order: cannot tell which holder is newer |
| **Fencing token** | 101, 102, 103, ... | Target resource rejects operations carrying an old epoch | Ineffective if the receiver does not check it |
| **Idempotency key** | `job-123:export:attempt-7` | Retrying the same effect does not duplicate results | Does not replace rules on which holder is allowed to write |
| **Resource guard** | SQL `WHERE active_fence = :fence` | Makes the fence an enforceable condition at the write target | Cannot protect external APIs if those APIs do not support this check |

**Owner tokens** and **fencing tokens** serve two different purposes. An owner token is a random identifier for **one lease acquisition** so release/renew will not break someone else's ownership. A fencing token is an **ordering value** so the target knows which request is stale.

### 1.1. A TTL Lock Does Not Equal Absolute Exclusivity

Suppose Redis holds key:

```text
jobs:{report-42}:lease = "worker-A/uuid-1"
TTL = 30000 ms
```

While the key exists and commands to **the same Redis primary** execute sequentially, `SET ... NX PX` lets one worker win contention. Yet TTL only ensures Redis can accept another holder **after the key expires**. It **does not stop the old holder from continuing to run**.

No Redis command can automatically freeze a Java thread that paused and woke up. An HTTP request or SQL statement sent by the old thread elsewhere is not automatically canceled merely because a Redis key's TTL expired.

## 2. Dangerous Scenario: Old Worker Wakes Up

Suppose W1 generates a report and writes results to SQL; lease is 30 seconds.

```mermaid
sequenceDiagram
  participant W1 as Worker 1
  participant R as Redis
  participant W2 as Worker 2
  participant DB as SQL / Target Resource
  W1->>R: SET lease owner-A NX PX 30000
  R-->>W1: OK
  Note over W1: W1 loads data then hits 45s GC pause
  Note over R: W1's lease expires
  W2->>R: SET lease owner-B NX PX 30000
  R-->>W2: OK
  W2->>DB: Write new report
  DB-->>W2: Succeeds
  Note over W1: W1 resumes after GC
  W1->>DB: Write stale report
  DB-->>W1: Succeeds if no guard exists
```

Without fencing:

| Time | Redis Lease | Active Worker | Potential Consequence |
| --- | --- | --- | --- |
| T0 | owner-A | W1 starts processing data version 7 | Normal |
| T1 | owner-A | W1 stalls for 45 seconds | Cannot renew itself while paused |
| T2 | Expired | W1 still holds stale data in RAM | Redis does not know if thread is alive |
| T3 | owner-B | W2 takes permission and writes version 8 | New data saved |
| T4 | owner-B | W1 wakes up and submits v7 | Can overwrite new results |
| T5 | owner-B | W1 tries deleting lease | Must be rejected so W2's lease is not deleted |

Checking the owner token on **lease release** blocks the bug at T5, yet **does not block the stale write at T4**. Re-checking the lease once right before writing is also insufficient: the process can pause **right after that check** and wake up after the lease expires.

Thus, a safe design must separate:

- **Coordination:** Redis leases reduce the chance two workers actively run the same work.
- **Blocking stale effects:** The write target checks the fencing token before applying changes.

## 3. Lease Lifecycle: Acquire → Work → Renew → Release

```mermaid
flowchart TD
  A["Worker wants to run work"] --> B["Acquire Redis lease (NX + TTL)"]
  B --> C{"Granted?"}
  C -->|No| D["Backoff with jitter / wait for next turn"]
  C -->|Yes| E["Receive owner token + fencing token"]
  E --> F["Register fence at target resource"]
  F --> G{"Fence accepted?"}
  G -->|No| H["Stop, produce no side effects"]
  G -->|Yes| I["Execute step-by-step with fence checks"]
  I --> J{"More work?"}
  J -->|Yes| K["Renew lease if still owner"]
  K -->|Renewed| I
  K -->|Lost lease or uncertain| H
  J -->|No| L["Release if owner token matches"]
```

A sound lifecycle enforces these conditions:

1. **Acquire:** one atomic command grants permission with TTL and a **distinct owner token per attempt**.
2. **Fencing:** each grant receives a newer fencing token; the target resource accepts valid tokens in order.
3. **Work:** every sensitive write passes the token to a target that enforces the condition.
4. **Renew:** extend only if the Redis value still matches the owner token; renewal failure must lead to **stopping further planned writes**.
5. **Release:** delete the lease only if the owner matches; never delete the next holder's lock.
6. **Recovery:** if acquire/renew/release outcomes are uncertain due to timeouts, treat them as uncertain; never assume "request errored means Redis did nothing."

**Choosing TTL:** for example, with a 30-second lease, a worker might check/renew every 10 seconds. These are **empirical parameters** requiring budgeting p99 Redis latency, CPU, GC pauses, scheduling, connection timeouts, and per-step duration. No finite TTL can guarantee a process cannot stall longer than TTL.

A separate renewal thread may keep renewing even while the business worker is stuck, so "lease still exists" does not prove work is progressing properly. Conversely, a stop-the-world GC pause freezes the heartbeat thread too. **Heartbeats and cancellation are liveness/waste-reduction tools**, whereas target-side fencing is the data-protection barrier.

## 4. Basic Redis Pattern: Owner Token + Lease

If **fencing is not yet required**, the minimal pattern uses `SET key randomValue NX PX ttlMs`:

```bash
redis-cli SET 'jobs:{report-42}:lease' 'owner-A-uuid' NX PX 30000
redis-cli GET 'jobs:{report-42}:lease'
redis-cli PTTL 'jobs:{report-42}:lease'
```

`NX` creates the key only when absent. `PX 30000` attaches a 30-second lifetime **with the creation command**; splitting `SETNX` and `PEXPIRE` risks crashing in between and leaving a non-expiring key.

### 4.1. Never Release with Unconditional DEL

Suppose W1 held `owner-A`, the key expired, and W2 created `owner-B`. If W1 executes `DEL lease`, it **deletes W2's permission**.

Use Lua to compare the value and delete **atomically**:

```lua
-- KEYS[1]: lease key
-- ARGV[1]: random owner token from acquisition
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

A `GET` followed by `DEL` across two separate requests still has a race: the key can expire and be recreated by another holder in between. Lua prevents other Redis commands from interleaving between comparison and deletion on the same primary.

### 4.2. Renew Only While Still the Owner

```lua
-- KEYS[1]: lease key
-- ARGV[1]: owner token
-- ARGV[2]: new TTL in milliseconds
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply('invalid ttl')
end

if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ttl)
end
return 0
```

Renew returns `1` on success, `0` if the lease no longer belongs to this holder or does not exist. When Redis times out, the outcome may be **unknown**: the server may have extended it while the client missed the reply. For sensitive tasks, the worker should stop issuing new writes when safety cannot be confirmed, while the target resource checks the fence.

**Avoid these mistakes:** reusing owner UUIDs across independent acquisitions; setting infinite TTLs; renewing without checking ownership; overwriting ownership with an unconditional `SET`; or running scheduled wipes of all lock keys without knowing who holds them.

## 5. Issuing Fencing Tokens Alongside Leases via Lua

A fencing token is an increasing sequence number issued each time a new holder gains permission:

```text
W1 acquires → fence=101
W1's lease expires
W2 acquires → fence=102
W1 wakes up and sends write(fence=101) → target resource rejects
W2 sends write(fence=102) → target resource accepts
```

On a stable single Redis primary, **`INCR`** can generate sequence numbers. To avoid races between lock check, sequence increment, and setting TTL, bundle them in one Lua script:

```lua
-- KEYS[1]: jobs:{report-42}:lease
-- KEYS[2]: jobs:{report-42}:fence-seq
-- ARGV[1]: fresh owner UUID per acquisition
-- ARGV[2]: lease TTL in ms
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 or ttl % 1 ~= 0 or ARGV[1] == '' then
    return redis.error_reply('invalid lease arguments')
end

-- Script runs atomically with respect to other commands on the same primary.
if redis.call('EXISTS', KEYS[1]) == 1 then
    return {0, 0, redis.call('PTTL', KEYS[1])}
end

local fence = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], ARGV[1], 'PX', ttl)
return {1, fence, ttl}
```

The return value `{acquired, fence, remainingTtlMs}` means:

- `{1, 101, 30000}`: worker acquired permission with its owner UUID and fence 101.
- `{0, 0, 17000}`: lease is currently held by another holder; wait boundedly with jitter or return busy.
- The `fence-seq` key **must not have a TTL** in this design because resetting to 0 could reissue a previously used number. Do not allow eviction to drop sequence keys.

`jobs:{report-42}:lease` and `jobs:{report-42}:fence-seq` share the `{report-42}` hash tag, so Redis Cluster places them in **the same hash slot**, allowing a two-key Lua script. Never use a single global tag like `{all-jobs}` across the system, as it funnels all traffic onto one shard.

Why does the script check `EXISTS` before `INCR`? When the lease is already held, there is no need to increment the fence. If the script errors after one write or the client times out without a response, Redis **does not provide SQL-style transaction rollback for all Lua side effects**: handle uncertain outcomes explicitly. Ownership and fencing tokens should be considered granted only when the client receives a valid reply, or under a clear recovery protocol. In this demo, wait out the lease on uncertain outcomes instead of guessing and proceeding.

### 5.1. Trying with redis-cli

Save the Lua snippet above to `acquire-lease.lua` in your practice environment and run:

```bash
redis-cli --eval acquire-lease.lua \
  'jobs:{report-42}:lease' 'jobs:{report-42}:fence-seq' \
  , 'owner-A-uuid' 30000

redis-cli GET 'jobs:{report-42}:lease'
redis-cli PTTL 'jobs:{report-42}:lease'
redis-cli GET 'jobs:{report-42}:fence-seq'
```

The comma in `--eval` separates keys from `ARGV`. To watch the fence increment, release with the safe script from section 4 or wait for TTL expiry, then acquire with a **different UUID**. Never test by pausing processes or deleting locks of production services.

### 5.2. Special Limitation of Redis INCR During Failover

An **incomplete** answer often claims: "`INCR` increments monotonically, so fencing tokens are always monotonic." That is true only within the consistent state of the executing Redis primary. Under **asynchronous replication**, this can occur:

```text
Primary P:  fence-seq = 100
W1 acquires → INCR returns 101, side effect written to SQL
P loses connectivity before replica R receives 101
R is promoted, still holding fence-seq = 100
W2 acquires → INCR also returns 101
```

Two distinct acquisitions can receive **the same fencing token**. Similar situations arise when restoring an older snapshot, when sequence keys are evicted or reset, or when replication fails to preserve trailing writes.

`WAIT` can ask replicas to acknowledge receiving writes, yet **does not** turn Redis replication/failover into linearizable consensus or guarantee all writes survive every failure. AOF/RDB settings affect recoverability without solving absolute monotonic token issuance across failovers.

Therefore, **Redis INCR + Lua is an example of coordination assuming Redis state is not rolled back**. For critical data requiring strict monotonic fences across crashes/failovers, issue tokens from a **strongly consistent** source such as a SQL transaction with row locking/sequences, or a coordination system with ordered revisions and matching guarantees; the write target must actually check that token.

## 6. Fencing Is Only Safe When the Target Resource Accepts and Enforces It

Having a lease and token is only step one. The crucial requirement is that **where the side effect happens** must reject stale operations.

### 6.1. Two Valid Ways to Frame the Guard

**Approach A — conditional update by highest applied token:** the resource stores `highest_fence`, and each mutation executes only if the incoming token is **no smaller than** the appropriate watermark. Comparison and mutation must be **atomic**, e.g., in the same SQL statement/transaction. Once a worker applies fence 102, writes carrying 101 are blocked.

**Approach B — register ownership before starting work:** upon acquiring, each worker **registers its new token at the resource**, bumping `active_fence`. Thereafter, every mutation requires `active_fence = incomingFence`. Once W2 registers 102, W1 carrying 101 is blocked even before W2 writes any results. Approach B erects a clear barrier **before W2 starts work**.

Timing note: if W2 **just received the Redis lease** but has not yet registered its fence at the resource, W1 can still write before the resource learns of the new epoch. When strict safety is required from the instant ownership changes, make fence registration part of **the shared authoritative grant protocol** or route all effects through a single consistent token-accepting gate. Never promise that a Redis lease and a SQL fence switch at the exact same instant when they are two separate systems.

### 6.2. SQL Guard Following Approach B

Suppose `report_jobs` stores business results:

```sql
CREATE TABLE report_jobs (
    job_id TEXT PRIMARY KEY,
    active_fence BIGINT NOT NULL DEFAULT 0,
    report_json JSONB,
    updated_at TIMESTAMPTZ
);
```

When W2 gets fence 102, before working it registers the epoch in SQL:

```sql
-- Run as a SQL transaction; parameters hold actual values.
UPDATE report_jobs
SET active_fence = :incoming_fence
WHERE job_id = :job_id
  AND active_fence < :incoming_fence;
```

Always check **updated row count**. If 0, the incoming fence is stale (equal to or smaller than the guard), or the job does not exist; never treat it as registered. A fresh attempt needs a new token; idempotent retries with the same token require safely identifying the same holder rather than blindly accepting matching tokens from different holders.

Afterward, all result writes enforce the registered fence:

```sql
UPDATE report_jobs
SET report_json = CAST(:json AS jsonb),
    updated_at = now()
WHERE job_id = :job_id
  AND active_fence = :worker_fence;
```

If W1 presents fence 101 while `active_fence = 102`, the `UPDATE` affects **0 rows**; the application must recognize **stale owner**, halt work, and never retry by dropping the fence condition.

If the operation spans multiple SQL statements or tables, the fence check and **all effects** must execute in **the same transaction** with proper locking/isolation so the guard cannot change between check and commit. Running `SELECT active_fence` first and writing in a second transaction is still a check-then-act race.

You can also add `last_request_id` and uniqueness in the DB to prevent a worker **with the same fence** from applying an effect twice; fencing does not replace idempotency.

### 6.3. Issuing Tokens from SQL When Strict Guarantees Are Needed

One way to avoid Redis sequence rollbacks is using the SQL resource itself as **the epoch authority**:

```sql
-- When a new owner is admitted, issue epoch from SQL.
UPDATE report_jobs
SET active_fence = active_fence + 1
WHERE job_id = :job_id
RETURNING active_fence;
```

A SQL transaction serializes updates on the same row and increments epochs in authoritative order. Workers must hold a Redis lease or pass appropriate contention control **before** requesting an epoch; once issued, all mutations enforce `active_fence = :epoch`. If a worker without a Redis lease could freely request epochs, it could disrupt valid workers; control authorization and **who may invoke** the SQL authority rather than creating a sequence and assuming system-wide safety.

For problems needing strong guarantees on both granting permission and write ordering, keeping **lease/epoch together in one consistent coordinator** (SQL row transactions, etcd, or ZooKeeper per supported semantics) is usually easier to reason about than coordinating two independent state stores. Once SQL arbitrates write authority, a Redis lease merely cuts duplicate work and must never be treated as the final safety authority.

### 6.4. Which Effects Can and Cannot Be Protected?

| Side Effect | How to Enforce Fencing | Challenges |
| --- | --- | --- |
| Updating a SQL record | `UPDATE ... WHERE active_fence = :fence` in transaction | Must check row count and row contention |
| Updating same-slot Redis String/Hash | Lua comparing watermark and mutating atomically | Failover, eviction, and token authority remain risks |
| Writing versioned object storage | Storage must support CAS/version conditions or consistent manifest guards | Unconditional PUTs can overwrite newer results |
| Sending commands to another service | Target service receives, persists, and checks fencing token | Unenforceable if target API lacks support |
| Sending emails or physical actions | Usually needs outbox, idempotency, and dedicated business workflows | Already-triggered effects cannot be "recalled" |

If a resource cannot reject stale requests, **merely logging or attaching a fencing token to payloads adds zero protection**. For external APIs outside your control, rely on receiver-supported idempotency keys, transactional state tracking, and compensation workflows.

## 7. Java with Spring Data Redis: Issuing and Managing Leases

The snippet below uses `StringRedisTemplate` and `DefaultRedisScript` to invoke acquire/renew/release Lua scripts. Redis Cluster/Sentinel, TLS/ACL, timeouts, and Spring transaction managers depend on the environment. This is a Java 17+ **coordination** example; Redis-sourced fences carry the failover limits discussed in section 5.2.

### 7.1. Minimal Lease Service

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class RedisLeaseService {

    private static final String ACQUIRE = """
        local ttl = tonumber(ARGV[2])
        if not ttl or ttl <= 0 or ttl % 1 ~= 0 or ARGV[1] == '' then
            return redis.error_reply('invalid lease arguments')
        end
        if redis.call('EXISTS', KEYS[1]) == 1 then
            return {0, 0, redis.call('PTTL', KEYS[1])}
        end
        local fence = redis.call('INCR', KEYS[2])
        redis.call('SET', KEYS[1], ARGV[1], 'PX', ttl)
        return {1, fence, ttl}
        """;

    private static final String RENEW = """
        local ttl = tonumber(ARGV[2])
        if not ttl or ttl <= 0 then
            return redis.error_reply('invalid ttl')
        end
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('PEXPIRE', KEYS[1], ttl)
        end
        return 0
        """;

    private static final String RELEASE = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<List> acquireScript = listScript(ACQUIRE);
    private final DefaultRedisScript<Long> renewScript = longScript(RENEW);
    private final DefaultRedisScript<Long> releaseScript = longScript(RELEASE);

    public RedisLeaseService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static DefaultRedisScript<List> listScript(String source) {
        DefaultRedisScript<List> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(List.class);
        return script;
    }

    private static DefaultRedisScript<Long> longScript(String source) {
        DefaultRedisScript<Long> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(Long.class);
        return script;
    }

    public record Lease(String resourceId, String owner, long fence) { }

    private static String holderKey(String resourceId) {
        // resourceId must be validated/normalized; hash tag targets same resource.
        return "jobs:{" + resourceId + "}:lease";
    }

    private static String fenceKey(String resourceId) {
        return "jobs:{" + resourceId + "}:fence-seq";
    }

    public Optional<Lease> acquire(String resourceId) {
        Objects.requireNonNull(resourceId);
        String owner = UUID.randomUUID().toString();
        List<?> result = redis.execute(
            acquireScript,
            List.of(holderKey(resourceId), fenceKey(resourceId)),
            owner, "30000"
        );

        if (result == null || result.size() != 3) {
            throw new IllegalStateException("Unexpected lease reply");
        }
        if (((Number) result.get(0)).longValue() != 1L) {
            return Optional.empty();
        }
        long fence = ((Number) result.get(1)).longValue();
        return Optional.of(new Lease(resourceId, owner, fence));
    }

    public boolean renew(Lease lease) {
        Long result = redis.execute(
            renewScript,
            List.of(holderKey(lease.resourceId())),
            lease.owner(), "30000"
        );
        return Long.valueOf(1).equals(result);
    }

    public boolean release(Lease lease) {
        Long result = redis.execute(
            releaseScript,
            List.of(holderKey(lease.resourceId())),
            lease.owner()
        );
        return Long.valueOf(1).equals(result);
    }
}
```

In Spring Data Redis, `RedisScript` leverages the client's SHA script caching and fallback mechanisms. When running through Redis Cluster, pass all script keys via `KEYS` and place them in the same hash slot. Lua replies are parsed according to the configured serializer and result type for the project.

This minimal sample omits a heartbeat scheduler, retry policy, alerts, or fence-magnitude checks. Production services must add those—and **never** present this sample code as a distributed lock guaranteeing absolute safety across Redis failovers.

### 7.2. Coordinating Work with a Resource Guard

Coordinating workflow (Java pseudocode illustrating the sequence; `reportRepository` must enforce the SQL guard as in section 6):

```java
void runReport(String reportId) {
    var maybeLease = leaseService.acquire(reportId);
    if (maybeLease.isEmpty()) {
        return; // another worker is working; retry per schedule
    }

    var lease = maybeLease.get();
    try {
        boolean registered = reportRepository.registerFence(
            reportId, lease.fence()
        ); // UPDATE ... WHERE active_fence < incoming_fence

        if (!registered) {
            return; // not allowed to write because fence is no longer valid
        }

        while (hasNextChunk(reportId)) {
            if (!leaseService.renew(lease)) {
                throw new LostLeaseException();
            }

            var chunk = computeNextChunk(reportId);
            boolean written = reportRepository.writeChunkIfFenceMatches(
                reportId, lease.fence(), chunk
            ); // SQL guard and write in the same transaction

            if (!written) {
                throw new StaleWorkerException();
            }
        }
    } finally {
        try {
            leaseService.release(lease);
        } catch (Exception e) {
            // Emit metric/alert. TTL still cleans lease if release fails.
            log.warn("Lease release failed for {}", reportId, e);
        }
    }
}
```

**Important review point:** `computeNextChunk` can take a long time or stall **after renewing**. Checking renew right before computing does not guarantee permission still holds at write time; `writeChunkIfFenceMatches` must verify the fence **right at the SQL resource**. If Redis times out on renew, halt rather than continuing work while lease ownership is unknown.

When using a more reliable **SQL-generated fence**, replace `lease.fence()` above with the epoch issued and stored by the SQL authority. Redis still coordinates who starts first, while SQL blocks stale owners from overwriting. If multiple threads write chunks in parallel under **the same fence**, also enforce idempotency and chunk ordering; fencing only orders epochs, not individual operations inside an epoch.

## 8. Safety Limits That Must Never Be Hidden

### 8.1. A Redis Lock Only Guarantees Against the Node's Current State

A single Redis primary executes `SET NX PX`/Lua atomically. Yet failover with asynchronous replication can leave an old holder's lock unreplicated on the promoted replica. The new primary can grant another lock while W1 is still running—so **two workers can simultaneously think they hold the lease**.

You cannot deduce "there will never be two holders" merely from using Redis Cluster or Sentinel. Nor is Redis persistence a consensus protocol. To bound bad writes, the target store must enforce fencing; to issue non-regressing tokens, use a sufficiently strong authority as discussed.

### 8.2. Clocks, TTL, and Process Pauses

- Redis expires keys using the host server's clock. Time sync and infrastructure clock adjustments can affect TTL behavior.
- A worker can experience a GC pause, container freeze, debugger pause, or network partition longer than TTL.
- `PTTL` returns remaining time **when Redis processed the command**, not a minimum time guarantee for Java code running afterward.
- Successful renewal does not make all in-flight network requests atomic, nor inform external resources of lease status.
- A heartbeat timer can slip or halt when CPU/GC stalls; never treat "thread alive" signals as a substitute for fencing.

### 8.3. Sufficient Conditions to Reject a Stale Worker

Effective fencing requires all of the following simultaneously:

1. New tokens are **strictly greater** than old tokens from an authority that cannot arbitrarily roll back.
2. Every critical write **carries the token**.
3. The target resource **persists and checks the token** atomically with the write itself.
4. The guard value at the target resource is durable enough not to reset/evict and re-accept old tokens.
5. Granting permission and registering the fence follow a clear order defining exactly when a new holder may mutate.
6. If effects can be resent, an **idempotency** mechanism handles duplicates.

Missing any one of these leaves you with "paper fencing" that still suffers stale writes.

### 8.4. Should You Use Redlock?

Redlock tries to acquire locks across **multiple independent Redis instances** by quorum within a bounded interval. It differs from a single `SET NX PX` key on a primary with replicas. Evaluating Redlock requires stating assumptions about timing, clocks, network faults, quorum, and token sources. **Even with an improved lease mechanism**, a process paused past expiry can still send stale writes. Therefore, never skip resource fencing or consistency contracts merely because you adopted a more complex locking algorithm.

For low-impact tasks like avoiding duplicate runs of a regenerable report, best-effort Redis leases can fit well. For financial changes, critical inventory, or irreversible actions, prefer consistent authorities and conditional business transactions at the target.

## 9. Failure Matrix to Drill

| Scenario | How to Stage | Expected Safe Outcome |
| --- | --- | --- |
| Two instances acquire concurrently | 100 requests on one resource | On a healthy primary, only one acquisition succeeds at a time |
| Lease holder dies | Kill worker without releasing | Lease expires via TTL; another worker can acquire |
| GC pause longer than TTL | Pause W1 after acquire, let W2 acquire/write, then resume W1 | W1 is rejected by resource guard; does not overwrite newer results |
| W1 releases late | W2 already holds new lease | W1's release script returns 0; W2's lease stays intact |
| W1 renews late | W2 already holds new lease | W1's renew script returns 0; W2's lease is not extended |
| Network timeout after acquire | Let Redis run command but drop reply | Client neither assumes success nor failure; runs recovery policy |
| Timeout during renew | Drop socket during heartbeat | Stops new writes when uncertain; guard still protects |
| Alive but very slow worker | CPU throttling / long computation | Renewals and progress monitored separately; stale work still fenced |
| Failover before replica gets lock | Trigger failover in allowed test env | Detect possible lock/fence loss; resource guard with strong authority blocks stale writes |
| Redis `INCR` rolls back | Restore older sequence snapshot in lab | Never treat Redis token as absolute order; target authority blocks repeated/stale tokens |
| Target does not check fence | Drop `WHERE active_fence = ...` in lab | Reproduces stale overwrite, proving missing guard |
| Long-running SQL transaction | W1 holds transaction while W2 registers fence | Guard/row lock enforces deterministic ordering with no check-then-act outside transaction |
| Duplicate request | Resend same chunk/event | Fencing alone is insufficient; request ID / unique constraint prevents duplicate effect |
| Redis evicts sequence or lease | Apply memory pressure in lab | Detects loss of correctness; never issues reset tokens unprotected |
| External side effect | Simulate sending message/email/HTTP | Idempotency or sink guard applied; never rely on TTL to retract effects |

### 9.1. Metrics to Observe

| Metric | Meaning |
| --- | --- |
| `lease_acquire_success_total` / `lease_acquire_busy_total` | Contention level per resource/policy |
| `lease_acquire_latency_seconds` | Redis latency on the grant path |
| `lease_renew_failure_total` | Worker lost ownership or Redis errored |
| `lease_expired_while_working_total` | Work overran expectations or heartbeats stopped |
| `lease_release_mismatch_total` | Attempted release when owner token no longer matched |
| `fence_register_rejected_total` | Stale/invalid tokens rejected by DB guard |
| `fence_write_rejected_total` | Stale workers attempting writes; key alert signal |
| `fence_duplicate_or_regressed_total` | Signs of source token rollback or repetition |
| `worker_progress_age_seconds` | Worker holds lease without making progress |
| `job_duplicate_effect_total` | Effects applied twice; indicates missing idempotency |
| Redis `INFO replication` / `INFO persistence` | Replication, durability, and failover health |
| JVM GC pause / thread scheduling delay | Root cause of missed renewal intervals |

Measure p99 GC pauses, network latency, and chunk processing times. Never assume "a 30-second TTL is always safe" across every workload. To alert when multiple holders believe they own a resource, combine Redis logs with **SQL row guards** and trace IDs.

## 10. Hands-On Lab: Two Workers Rebuilding the Same Report

**Context:** Two Java instances W1/W2 both want to generate `report-42`. Redis provides a 30-second lease; SQL stores `report_jobs(job_id, active_fence, report_json)`. Each worker generates its own owner UUID. Version one uses Redis `INCR` for fences in a stable environment; then evaluate failover limits and migrating token authority to SQL.

### Part A — Reproducing the Stale-Worker Bug

1. Write two workers contending via `SET lease NX PX`, each producing different report JSON.
2. Have W1 acquire, then **pause** before the SQL write for longer than TTL.
3. Have W2 acquire, generate a new report, and write to SQL.
4. Resume W1 and write without a guard. Observe W1 overwriting W2's result.
5. Explain why running `GET lease` before writing and `DEL` at the end still fails to eliminate this race.

### Part B — Applying Fencing

6. Replace acquire with the Lua script from section 5 to issue owner UUID and increasing fences. Create the guarded SQL table.
7. Register the fence in SQL before workers begin producing effects; require every write to pass `active_fence = :fence`.
8. Repeat the schedule W1 stalls → W2 acquires/registers/writes → W1 wakes up. **W1 must be rejected** without altering the newer report.
9. Have W1 attempt late release and renewal; ensure W2's lease is neither deleted nor extended.
10. Submit the same request/chunk twice within one epoch; identify where extra idempotency is required since fencing does not stop same-epoch duplicate writes.

### Part C — Failures and Evaluating Limits

11. Simulate dropped acquire and renew replies; implement timeouts, retry/backoff, alerts, and stop conditions.
12. Rehearse failover/restore with the Redis sequence in staging to see why monotonic issuance no longer holds.
13. Switch epoch generation to SQL (or an appropriate consistent authority), rerun W1/W2, and count guard rejections.
14. Test a non-SQL side effect (mock HTTP API) that ignores fencing tokens; describe the idempotency or target API contract required.
15. Record TTL, renewal intervals, GC pauses, key expiry times, fence order, and before/after SQL rows.

**Pass criteria:** clear distinction between owner UUID and fencing token; release/renew verify owners atomically; stale worker detected past TTL; resource guard rejects writes with stale fences; able to explain why Redis `INCR` can lose ordering across failover; has a plan for uncertain timeouts, idempotency, and external side effects.

### Self-Check Questions

1. Why can a Redis TTL not automatically stop a stalled Java thread?
2. What is an owner UUID for? Why cannot it replace a fencing token?
3. Why can separate `GET` then `DEL` commands delete the new holder's lease?
4. If W1 verifies its lease is valid right before sending SQL, is that safe enough?
5. When does a new fencing token take effect, and **who** must check it?
6. If Redis just issued token 102 to W2, who has not yet registered it in SQL, what can W1 still do?
7. With `WHERE active_fence = :fence`, why must the check and write share the same transaction?
8. How can a promoted Redis replica reissue a token already issued by the old primary?
9. If an external API only exposes `POST send-email` without idempotency/fencing, can a Redis lease promise "the email is sent only once"?
10. Why do `WAIT` and AOF not automatically turn Redis into a consensus system?
11. If renewals succeed yet the worker stops progressing, what metric does the system need?
12. When is a best-effort Redis lease acceptable, and when is a stronger authority required?

## References

- [Redis — Distributed locks with Redis](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): owner tokens, `SET NX PX`, Lua release, and the Redlock model.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): creating keys with `NX` and `PX`.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): executing Lua scripts on the server and declaring `KEYS`.
- [Redis — PEXPIRE](https://redis.io/docs/latest/commands/pexpire/) and [PTTL](https://redis.io/docs/latest/commands/pttl/): renewing and inspecting TTLs.
- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): incrementing integers on Redis keys.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous replication, failover, and guarantee bounds.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/): waiting for replication ACKs without replacing strong consistency protocols.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, hash tags, and multi-key constraints.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): `RedisScript` and executing Lua from Java.
- [PostgreSQL — UPDATE](https://www.postgresql.org/docs/current/sql-update.html): conditional updates and row counts to enforce fences.
