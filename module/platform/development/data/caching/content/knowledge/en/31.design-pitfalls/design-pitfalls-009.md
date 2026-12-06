# Using Distributed Locks as an Absolute Guarantee of Correctness

## 1. What Do Distributed Locks Solve — and What Do They Not Solve?

In **DATA_CACHING**, caching reduces latency and data-source load while still requiring control over **correctness, freshness, and capacity**. When multiple JVMs operate on the same resource, a *distributed lock* is often used so only one worker performs an action at a time: warming a hot key, refreshing a snapshot, rebuilding an index, or running a scheduled job.

The design pitfall arises when teams treat "acquired the lock" as absolute proof that **no other worker is running** and every write by that worker is safe. In a distributed environment, a lock is usually a **time-bounded lease**. Its holder can be paused by GC, OS scheduling, container freezes, network partitions, or process suspension; the lease expires while the paused worker still believes it holds the lock. A second worker acquires a fresh lease and begins executing, then the old worker wakes up and keeps writing.

~~~text
Worker A acquires lock, 5-second lease.
Worker A pauses for 8 seconds.
A's lease expires.
Worker B acquires new lock and writes data version 12.
Worker A resumes, still thinks it owns the lock, and writes version 11.
~~~

**Result:** two workers executed the critical section simultaneously in real time; newer data can be overwritten by the stale worker. Redis `SET key token NX PX ttl` creates an atomic lease on the handling Redis primary, yet **cannot protect the target resource from a stale owner** once the lease expires.

This lesson explains how to use locks within their proper bounds, separate performance optimizations from business guarantees, and protect writes with **fencing tokens, optimistic concurrency, unique constraints, idempotency, and transactions at the authoritative source**.

## 2. "Mutual Exclusion" Must Be Defined Against Time and a Failure Model

In a single process, a mutex normally means only one thread holds the lock at a time. With distributed leases, be explicit about:

- **Safety:** no two accepted operations can jointly violate the resource's invariant.
- **Liveness:** another worker can make progress after a prior worker crashes or loses connectivity.
- **Lease validity:** the window during which the coordinator considers the current owner authorized.
- **Resource enforcement:** whether the target database, storage, or service rejects operations from stale owners.
- **Failure model:** can the system encounter long pauses, packet drops, clock drift, failovers, replication lag, duplicate requests, or process crashes?

A TTL-backed lease mainly supports **liveness**: if an owner dies, the lock expires so others can continue. Yet automatic expiration also means the coordinator can grant a new lock while the old owner **does not yet know its lease was lost**.

Therefore, "only one owner holds the lock" is stated more accurately as: **the coordinator granted a lease to one owner given the state it observed at that instant**. To protect the resource against older owners, the resource itself must validate write authority via versions, fencing, or an equivalently strong synchronization primitive.

## 3. A Lease Is Not Permanent Ownership

Example Redis lock:

~~~redis
SET lock:catalog:product:P42 <random-owner-token> NX PX 5000
~~~

- `NX`: sets the key only if it does not exist on the node handling the command.
- `PX 5000`: 5,000 ms TTL; this is the lease window.
- `random-owner-token`: unpredictable random token distinguishing each acquisition attempt.
- Success indicates the command was accepted; client timeouts leave **the acquisition outcome unknown**.

TTL must exceed typical execution times plus network/processing margins, yet no finite TTL guarantees a process will never pause longer than it. Picking 30 seconds instead of 5 only **lowers the probability** of mid-run expiration; it never eliminates it.

Never use one JVM's local `System.currentTimeMillis()` to decide whether a Redis lease is still valid. Wall-clock time can jump; measure in-process waits with monotonic clocks, while lease authority stays governed by coordinator/resource protocols.

## 4. Failure Timeline: Stale Owner Continues After Lease Expiry

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis lock
    participant B as Worker B
    participant D as Database
    A->>R: SET lock token-A NX PX 5000
    R-->>A: OK
    A->>D: Read state version 11
    Note over A: Process pause / long GC
    Note over R: Lease A expires
    B->>R: SET lock token-B NX PX 5000
    R-->>B: OK
    B->>D: Commit version 12
    D-->>B: Success
    A->>D: Write old result version 11
    Note over D: Without DB version/fence checks, state can regress
~~~

Crucial insight: Redis followed lease semantics properly. B acquired the lock after A expired. The bug occurred because **the database accepted A's write without knowing A lost ownership**.

A test asserting only "Redis refuses a second lock while the key exists" passes yet completely misses the stale-owner race. Always test **resource rejection of old owners**.

## 5. Acquiring a Lock: Inspect Outcomes and Handle Unknowns

A client may acquire via:

~~~redis
SET lock:catalog:product:P42 2e1f8a... NX PX 5000
~~~

Outcomes:
- `OK`: Redis primary accepted `SET` when processed.
- `nil`/not set: key already exists or command failed to acquire per client semantics.
- Timeout/connection reset: **outcome uncertain**; never treat timeout as "lock is free."

On acquisition timeout, the worker must never assume "I don't hold the lock" and run critical work unchecked. Use an **unknown-outcome protocol**: refuse to execute unless ownership is confirmed; retry boundedly or inspect safely using the owner token. If the client retries with a new token, the prior timed-out request might have succeeded and left an orphaned lease until TTL—less efficient, yet far safer than proceeding unguarded.

Practical design:
1. Generate a **fresh random owner token for every acquire attempt**.
2. Send `SET NX PX` with a tight deadline.
3. Enter the critical path only upon explicit confirmation.
4. On unknown outcome, stay out; wait for lease expiry or reconcile per protocol.
5. Emit metrics for `acquired`, `contended`, `timeout/unknown`, `released`, and wait times.

Never rely on a local boolean `locked=true` in place of coordinator confirmation.

## 6. Releasing a Lock: Never Blindly DEL by Key Name

A severe bug:

~~~redis
DEL lock:catalog:product:P42
~~~

Suppose A held a lease, it expired, and B acquired the same key. A wakes up and calls `DEL`, deleting **B's lock**. Two workers can then believe they hold exclusive rights simultaneously.

Use an owner token and atomic compare-and-delete:

~~~lua
-- Only the owner holding the exact current token may delete the lock.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Invoke with:
- `KEYS[1]`: lock key.
- `ARGV[1]`: owner token from this exact acquire attempt.

Comparison and `DEL` run inside one Lua script, so no command interleaves between them on the executing Redis node. Returning `0` means the token is no longer the current owner; **never treat `0` as an error to follow up with a blind `DEL`**.

Compare-and-delete prevents accidentally deleting a new owner's lock. It **does not stop A from writing to the DB after lease expiry**. Release safety and resource-write safety are separate concerns.

## 7. Renewing a Lease: Extend Only If Still Owner

Long jobs may need to renew leases before TTL expires. Never call blind `PEXPIRE lock-key ttl`: A might have lost the lease, B acquired it, and A accidentally extends B's lease.

Token-checked renewal Lua script:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

- `ARGV[1]`: owner token.
- `ARGV[2]`: new TTL in milliseconds.
- Renew only when the key still holds the caller's token.
- If it returns `0`, the owner must treat the lease as **lost**, halt interruptible work, and never publish results as valid owner.

Still, renewal has limits:
- Processes can pause longer than TTL and miss heartbeats.
- Network responses can drop after renewal succeeded.
- An in-JVM watchdog stops running when the process or container freezes.
- Renewing too close to expiry lets minor jitter lose the lease.
- Unbounded renewals let stuck workers cling to locks and kill liveness.

Configure explicit **renew intervals, operation deadlines, and maximum lease durations**. Whenever work cannot halt instantaneously upon lease loss, resource-side fencing remains mandatory.

## 8. Owner Tokens Differ From Fencing Tokens

Two tokens often confused:

| Token | Purpose | Ordered? | Protects Against |
| --- | --- | --- | --- |
| Random **owner token** | Identifies who may release/renew the current lease | No | Deleting or renewing another owner's lock |
| Monotonic **fencing token** | Identifies newer write generations/authority | Yes, increasing | Resource rejecting stale writes from past owners |

Example:
- A acquires lease with owner token `random-A` and fencing token 41.
- A pauses and lease expires.
- B acquires lease with owner token `random-B` and fencing token 42.
- B writes to resource with fence 42.
- A wakes up and sends fence 41.
- Resource rejects 41 because it already accepted 42.

**Owner tokens never replace fencing tokens:** a random UUID gives the database no way to tell which token is newer. Lexicographical UUID comparison or local timestamps cannot establish reliable cross-process/clock/failover ordering.

## 9. Fencing Tokens Must Come Monotonically From an Appropriate Authority

Fencing tokens must be issued by an authority capable of producing strictly increasing order for **the protected resource or scope**. Architectural options:

- A database sequence/counter backed by verified transaction semantics.
- A consensus/linearizable coordinator providing monotonic revisions.
- A lease-and-fencing service with explicit durability and failover guarantees.

**Never assume Redis `INCR` produces durable fencing tokens across all failovers.** Redis replication is typically asynchronous; an `INCR` acknowledged on a primary before replicating can vanish on failover, causing new tokens to repeat or regress. If using Redis as a token authority, prove persistence/replication/failover assumptions and add resource-side validation rather than trusting `INCR` atomicity on one primary.

Issue tokens within the same authority scope the resource validates. Per-product counters vs. a global sequence trade off contention vs. cardinality. A global sequence simplifies comparison yet can become hot; partitioned counters must ensure resources never compare tokens across unrelated domains.

## 10. The Resource Must Reject Stale Fencing Tokens

Fencing works only if **the destination resource checks the token**. If a worker gets a fencing token and then calls a downstream API that ignores it, the downstream still accepts stale writes.

A table tracking the highest accepted token:

~~~sql
CREATE TABLE protected_resource (
    resource_id        VARCHAR(100) PRIMARY KEY,
    value              TEXT NOT NULL,
    last_fencing_token BIGINT NOT NULL
);
~~~

Conditional update transaction:

~~~sql
UPDATE protected_resource
SET value = :new_value,
    last_fencing_token = :fencing_token
WHERE resource_id = :resource_id
  AND last_fencing_token < :fencing_token;
~~~

- Affected rows = 1: newer token accepted.
- Affected rows = 0: token is stale or the resource does not exist; caller must distinguish via follow-up logic.
- Comparison and update execute in one atomic statement/transaction so no race slips between check and write.

This assumes **every critical write carries a strictly increasing fencing token** used for a single protected publish. If one owner performs multiple writes within one lease, add operation sequence numbers/idempotency or serialize same-fence writes carefully; never change `<` to `<=` without analyzing replays and concurrent requests.

Fencing tokens protect write ordering; they **do not replace business constraints** like non-negative balances, preventing inventory overselling, or preventing duplicate orders.

## 11. Database Constraints and Optimistic Concurrency Are Often Stronger Guards

For business data, the database is usually the right place to enforce invariants:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expected_version;
~~~

If 1 row updates, the reservation succeeded conditionally. If 0 rows update, stock is insufficient or version changed; reload and handle conflict. Pair with appropriate transactions and constraints for multi-row operations.

Other guards:
- `UNIQUE(order_id, request_id)` prevents duplicate orders on retries.
- Foreign keys and check constraints protect integrity and valid ranges.
- Optimistic `WHERE version = :expected` prevents lost updates.
- Atomic `UPDATE ... WHERE available >= quantity` prevents overselling at the source.
- DB transaction isolation/row locks protect multi-record invariants per schema.
- Command-level idempotency keys stop retries from repeating side effects.

Distributed locks can cut contention or serialize jobs, yet **database constraints and transactions must still preserve invariants when locks expire, duplicate workers run, or requests replay**.

## 12. Cache Stampede Locks Differ From Business Correctness Locks

| Goal | Example | Required Correctness |
| --- | --- | --- |
| **Cut duplicate work** | 100 concurrent MISSes for one product detail | Occasional duplicate loads under lease failure are fine if source survives and stale writes are fenced |
| **Guard refreshes** | Single worker refreshes hot snapshot | Version/freshness guards and conditional publish |
| **Serialize jobs** | Rebuild report by partition | Idempotent output, checkpoints, and fencing for side effects |
| **Protect inventory/payments** | Reserve stock, charge funds, grant access | DB/source invariants, transactions, idempotency; locks are advisory only |
| **Leader election** | Single worker runs scheduler | Fencing and resource validation; never rely on local booleans |

When locking solely for **single-flight cache loading**, occasional duplicate loads merely cost extra DB reads. Yet if two loaders fetch different source versions and the older one writes last, correctness still breaks. Protect cache fills with source versions/generations or compare-and-set.

Avoid distributed locks on every GET; per-request locking creates contention and queueing. Within one JVM, Caffeine loader/coalescing suffices; add distributed locks only when metrics justify them.

## 13. Cache Stampede Locking: Bounded Execution Pattern

Conceptual flow:

~~~text
read cache key
  HIT -> return value
  MISS:
    try acquire short lease for this key
      acquired:
        re-read cache (another worker may have filled it)
        if HIT -> release and return
        load source with deadline
        publish only if source version/generation is still valid
        release using compare-and-delete token
      not acquired:
        wait briefly with jitter and re-read cache
        if deadline reached:
          use eligible bounded-stale value or fail fast
~~~

**Always re-read the cache after acquiring the lock.** While waiting, a previous worker may have populated the entry. Skipping the re-read causes needless DB loads.

Bounds:
- Bounded lock wait deadline; never block indefinitely.
- Loader timeout plus source bulkhead.
- On lock timeout/unknown, never blindly enter the critical section.
- Owner release must compare tokens.
- Leases can expire mid-load; cache publishes still require version/fencing checks.
- Waiters use jitter to avoid synchronized Redis polling spikes.
- Cap waiting threads or fall back cleanly so thousands of threads never pile up on one key.

For public data permitting bounded staleness, **serve stale while one worker refreshes**—distinguishing soft vs. hard expiry and never applying it to permissions, checkout, or balances.

## 14. Lock Scope and Key Design

Lock keys must match **the exact resource requiring serialization**:

~~~text
lock:cache-fill:productDetailV3:<tenantScope>:<productId>
lock:refresh:catalogSearchPageV5:<queryFingerprint>
lock:inventory-reservation:<sku>
~~~

Never use one service-wide global lock if only one product is hot; that serializes unrelated traffic. Conversely, if an invariant spans **total warehouse capacity**, per-SKU locks fail to serialize updates across SKUs—scope must reflect the true invariant.

- Canonicalize keys identically to source identity; normalize case, encoding, and locale intentionally.
- Include tenant/scope when resources are tenant-isolated.
- Never place raw emails, tokens, or PII inside Redis lock keys.
- HMAC/opaque digests hide inputs without replacing authorization.
- In Redis Cluster with multi-key Lua/MULTI scripts, respect **hash slots** via intentional hash tags.
- Track TTLs, lock namespaces, and owners in a catalog for operational visibility.
- Never let clients supply unverified lock names or tenant scopes.

## 15. Redis Failover: Lock Keys and Counters Can Lose Acknowledged State

Redis replication is usually asynchronous. A primary may acknowledge `SET lock ... NX PX` or `INCR fence` before replicating to the replica later promoted. After failover, acknowledged locks or counters can vanish.

~~~text
Primary P:
  A SET lock=token-A NX PX 5000 -> ACK
  (not yet replicated to replica R)

P fails.
R is promoted without token-A.
B SET lock=token-B NX PX 5000 -> ACK

A still believes its lease is valid.
B also believes it acquired the lock.
~~~

**An atomic command on a Redis primary is not a durable grant across failovers.** Evaluate:
- Standalone, Sentinel, or Cluster topology.
- Replication lag and failover semantics.
- Persistence (AOF/RDB) and durability targets.
- Driver retries and unknown outcomes.
- Whether lock keys and fencing counters share durability/authority.
- Whether the target resource rejects stale owners.

When using Redis locks for **cache stampedes**, occasional duplicate loaders are a tolerable performance tradeoff if fills are version-guarded and the source handles load. When protecting **money, inventory, permissions, or non-idempotent side effects**, a bare Redis lease must never be the sole correctness barrier.

## 16. Redlock and Other Coordinators: Know the Assumptions

**Redlock** acquires leases across multiple independent Redis masters requiring a quorum. While reducing single-primary reliance, safety still hinges on assumptions about independent masters, acquisition timing, bounded clock drift, network delays, lease validity, and halting work once valid time elapses.

Never conclude:
- "Redlock is 100% immune to pauses or network partitions."
- "Having a quorum prevents stale processes from waking up and writing."
- "Local clock shows TTL left, so the resource definitely respects our lease."
- "Redlock replaces database transactions or constraints."

Consensus/linearizable coordinators (e.g., etcd or ZooKeeper per their specific primitives) offer stronger **grant/revision ordering and lease/session semantics** than single Redis primaries. Still, a process can pause past lease expiry and resume executing instructions. Target resources still need **fencing/revision validation** whenever stale writes cause harm.

Pick coordinators from real failure models and operational readiness: behavior on quorum loss, lease/session semantics, fencing tokens, durability, topology, client maturity, and recovery. **Never treat a product name as proof of correctness**; read exact guarantees and test failure modes.

## 17. Issue Fencing Tokens Atomically With Grants, Never Arbitrarily Late

A subtle flaw: a worker acquires a Redis lease, pauses, and expires; upon waking, it fetches a higher sequence number than the newer owner, giving the stale worker **a larger token** despite an expired lease.

Fencing tokens must be generated **atomically alongside ordered grants** from an appropriate coordinator. Workers are authorized only after receiving both grant and token per protocol. Where coordinator and resource lack a suitably strong atomic/linearizable link, explicitly document any remaining race window.

Conceptual contract:

~~~text
coordinator.grant(resource):
  atomically:
    if no valid lease:
      generation = next_monotonic_generation(resource)
      owner = new_owner
      lease = bounded_expiry
      return {owner, generation, lease_deadline}
    else:
      return CONTENDED
~~~

This is a **contract model**, not a literal Redis command. Implementing it via Redis Lua (`INCR + SET NX PX`) requires same-slot keys in Redis Cluster and primary atomicity—yet **failovers can still lose acknowledged counters/leases**. A Redis counter alone does not become a durable monotonic authority.

Never request a fencing token in a separate step **after** entering the critical section. Never synthesize tokens locally from timestamps, PIDs, or random UUIDs.

## 18. Scope of Fencing Protection — and Remaining Windows

A resource tracking `last_fencing_token` rejects tokens smaller than the highest accepted token:

~~~text
A granted generation 41.
A pauses, lease expires.
B granted generation 42.
B registers/writes generation 42 at resource.
A wakes up and sends generation 41.
Resource rejects 41 because 41 < 42.
~~~

Key detail: **the resource must learn generation 42 before B triggers protected side effects**, via a protocol matching the lock grant strength.

If B only acquired lease 42 without registering it at the resource yet, A could still send write 41 before the resource learns about 42. Pure "last-seen token" fencing guarantees stale rejection only **after the newer token is recorded at the resource**—never claim it instantaneously revokes prior owners in every interleaving.

For strict correctness:
- Let the **authoritative resource itself issue/register generations** in the same transaction as coordination.
- Or have the resource verify a **linearizable current epoch/lease** on every protected operation.
- Or rely on database transactions, row locks, and constraints for critical mutations.
- Keep Redis leases strictly as advisory optimization/serialization rather than the deciding authority.

That is why fencing beats owner UUIDs yet remains **no magic bullet** unless token authority, resource registration, and business writes fit together cleanly.

## 19. Database Transaction Protection Example

When lock state and business data live in the same database, a transaction serializes updates on the row itself. Inventory example:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expected_version;

-- App checks affected rows = 1.
-- If 0: ROLLBACK and return conflict / insufficient stock.

INSERT INTO reservation(order_id, sku, quantity, request_id)
VALUES (:order_id, :sku, :quantity, :idempotency_key);

COMMIT;
~~~

This illustrative example needs `UNIQUE(request_id)` or `UNIQUE(order_id, sku, request_id)` matching the business key, plus transaction error handling. Never insert the reservation if the update failed. `SELECT ... FOR UPDATE` works when checking multiple rows before updating, provided transactions stay brief and isolation/deadlocks are understood.

Here **the database enforces** non-negative stock and prevents lost updates. A Redis lock can reduce worker contention, yet even if the lock expires and two workers overlap, the database preserves the invariant.

For external side effects (emails, payment gateways), add **outbox/inbox tables, idempotency keys, and state machines**; DB rollbacks cannot undo completed remote HTTP calls.

## 20. Optimistic Concurrency Often Eliminates Distributed Locks

Entity with `version`:

~~~sql
UPDATE product
SET price_minor = :new_price,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND version = :expected_version;
~~~

- A and B both read version 7.
- A updates with expected 7 → version 8.
- B updates with expected 7 → affected rows = 0; B reloads and resolves conflict.
- No stale v7 write ever overwrites v8.

Optimistic locking fits low-to-moderate contention when retries/recomputes are cheap. Across multiple rows, enforce invariants inside the transaction; a single entity version cannot protect invariants spanning multiple entities.

**Distributed locks do not solve stale input conflicts:** if B waited on a lock holding input read prior to waiting, it works from stale data. Re-read/revalidate post-acquire or enforce expected versions in the DB.

## 21. Idempotency: Locks Do Not Turn Retries Into Exactly-Once

Suppose a worker holds a lock, calls a payment provider that charges successfully, and loses the response. The worker times out, the lease expires, and a second worker acquires the lock and retries—double-charging the customer despite a working lock.

Proper design:
- Give every **business command** a stable idempotency key from caller/request scope.
- Persist command status/results under a unique constraint at the source of truth.
- Forward the idempotency key to downstream APIs when supported.
- Retries return the stored outcome without repeating side effects.
- Record outbox/state transitions transactionally, with at-least-once consumers deduplicating.

~~~sql
CREATE TABLE processed_command (
    idempotency_key VARCHAR(160) PRIMARY KEY,
    status          VARCHAR(30) NOT NULL,
    result_payload  TEXT
);
~~~

This minimal schema illustrates the concept; production needs `IN_PROGRESS`/`SUCCEEDED` states, retry/recovery, and retention. **Locks reduce concurrent starts**, while unique/idempotent state prevents duplicate commands under lease loss, retries, and failovers.

## 22. Renewal Fails: How Must the Worker Stop?

If renewal returns `0`, times out, or cannot confirm the owner token:
1. Stop initiating any new side effects.
2. Cancel in-flight cancellable work, without assuming canceling an HTTP future rolls back remote side effects.
3. Never publish new cache entries without version/fence validation.
4. Emit distinct `lease_lost` or `renew_unknown` metrics.
5. Run cleanup only when idempotent and guaranteed not to touch a new owner's resources.
6. Route unacknowledged external side effects to idempotent reconciliation/retry.

**Never** keep running just because a local timer believes TTL remains. If renewal times out on the network, the coordinator may have extended it or not—act conservatively since ownership is unproven.

## 23. Deadlocks, Lock Convoys, and Starvation

Distributed locks introduce liveness hazards:

- **Deadlocks:** acquiring locks in inconsistent orders (A→B vs. B→A), or missing/broken TTLs when owners crash.
- **Lock convoys:** waiters pile up and stampede when released.
- **Starvation:** one worker repeatedly loses jittered retries or hot keys favor callers.
- **Priority inversion:** a slow background job holds a lock needed by interactive requests.
- **Global contention:** an overly coarse lock serializes independent resources.

Mitigations:
- Avoid holding multiple distributed locks; when unavoidable, enforce a global acquisition order.
- Set bounded waits/deadlines, randomized exponential backoff, and max attempt caps.
- Prefer queues or partitioned workers over lock polling when fairness/ordering matters.
- Scope locks precisely to contended invariants rather than global locks.
- Pick bounded leases and capped renewals; monitor hold and wait durations.
- Keep long network calls out of short critical sections whenever possible.
- Never sleep/block servlet or request-executor threads indefinitely.

**Lock TTL expiry is not proof a worker cleaned up.** Track explicit operation states and reconciliation for external side effects.

## 24. Multi-Resource Locks and Redis Cluster Hash Slots

Some workflows touch two resources (e.g., transferring between two accounts). Acquiring locks in opposite orders deadlocks. Enforce a canonical order (such as ascending account ID) or use an authoritative transaction/coordinator primitive.

In Redis Cluster, multi-key Lua scripts or `MULTI` blocks require keys in the same hash slot:

~~~text
lock:{account-42}:owner
fence:{account-42}:counter
~~~

Hash tag `{account-42}` places both keys in the same slot. **Never dump all accounts under one shared hash tag** just to simplify scripts—that creates hot slots and destroys sharding.

For transfers between `account-42` and `account-99`, locks sit on different slots. There is no trivial atomic cross-slot transaction; use **database transactions** or a coordinator supporting the right primitive instead of gluing two Redis locks together and calling transfers atomic.

## 25. Cache Refresh: Locks Do Not Guarantee Publishing the Current Version

A worker holds a refresh lock for `P42` and reads `v8`, while concurrently:
- A writer commits `v9`.
- Invalidation/generation advances to `v9`.
- The worker finishes loading `v8` and PUTs it into the active key.

Even while the lock was still valid, snapshot `v8` went stale mid-flight. **Not every stale write stems from lock expiry**; source mutations during critical sections cause races too.

Safer refresh protocol:
1. Capture active source/index generation before loading.
2. Load a versioned snapshot.
3. Re-verify generation compatibility prior to publishing.
4. Publish via versioned keys or conditional fenced writes.
5. If generation advanced, drop the stale result and schedule a budgeted refresh.
6. Emit idempotent, monotonic invalidation/publish events.

~~~text
Capture generation g8.
Load snapshot v8.
Source commit v9; active generation becomes g9.
Loader v8 tries publish.
Guard sees g9 != g8 -> reject stale fill.
Next loader captures g9 and publishes v9.
~~~

Locks curb concurrent refreshes; **generation/version checks enforce freshness**. Test both mechanisms independently.

## 26. Cache Lock Outages: Choose Stale, Fallback, or Fail-Fast per Data Class

If the Redis lock coordinator goes down, cache loaders can:
- **Skip locking** and load the source (only when source budgets permit duplicate loads safely).
- **Wait/retry** within a tight deadline.
- **Serve stale** for public data within hard stale budgets.
- **Fail fast** when correctness is unverifiable or the source is overloaded.

Never share one fallback across all regions:

| Data Class | Lock Coordinator Fails | Policy |
| --- | --- | --- |
| Public product description | Allow bounded duplicate loads | Source bulkhead, stale policy |
| Search results | Accept documented index lag | Generation guard, bounded fallback |
| Emergency feature flag | Depends on rollback capability | Authoritative config/version |
| Permissions / entitlements | Zero stale after revoke | Authoritative authorization / fail closed |
| Checkout inventory | Never rely on cache locks | DB reservation / atomic invariant |
| Balances / payments | Never commit via stale/cache locks | Authoritative ledger / idempotency |

**When skipping locks during an outage**, enforce source concurrency/rate limits against stampedes—never let 100% of callers bypass locks unboundedly.

## 27. Spring Data Redis Example: Proper Owner-Token Acquire and Release

Minimal adapter using Spring Data Redis `RedisTemplate`:

~~~java
public final class RedisLeaseLock {
    enum LockAttempt { ACQUIRED, CONTENDED, UNKNOWN }

    private static final DefaultRedisScript<Long> RELEASE_SCRIPT =
            new DefaultRedisScript<>("""
                if redis.call("GET", KEYS[1]) == ARGV[1] then
                    return redis.call("DEL", KEYS[1])
                end
                return 0
                """, Long.class);

    private final StringRedisTemplate redis;

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public LockAttempt tryAcquire(
            String key, String ownerToken, Duration lease) {
        Boolean acquired = redis.opsForValue()
                .setIfAbsent(key, ownerToken, lease);
        if (acquired == null) {
            return LockAttempt.UNKNOWN;
        }
        return acquired ? LockAttempt.ACQUIRED : LockAttempt.CONTENDED;
    }

    public boolean release(String key, String ownerToken) {
        Long deleted = redis.execute(
                RELEASE_SCRIPT, List.of(key), ownerToken);
        return Long.valueOf(1).equals(deleted);
    }
}
~~~

This is **illustrative code**; supply imports, `StringRedisTemplate` serializer config, a Spring Data Redis version supporting `setIfAbsent(key, value, Duration)`, script resources, and exception handling. Never paste into production without verifying driver and cluster behavior.

Key details:
- `ACQUIRED`: Redis confirmed `SET NX` succeeded.
- `CONTENDED`: key already exists.
- `UNKNOWN`: adapter got an indeterminate result (e.g., null response in pipelined/transactional modes); never map to `CONTENDED`.
- Exceptions/timeouts: **unknown outcome**; never enter the critical path. Production APIs must separate `CONTENDED`, `ACQUIRED`, and `UNKNOWN` instead of collapsing errors into `false`.
- Release script deletes only matching tokens; `false` means the lease already expired or ownership was lost.
- This code **issues no fencing tokens**, performs no business version checks, and does not stop stale DB writes.

Production wrappers also need deadlines, metrics, error taxonomies, lease-loss cancellation, bounded retries, CSPRNG owner tokens, and resource-side protocols. Never wrap a business method in `tryAcquire` and assume invariants are safe.

## 28. Lock Call Pattern: Re-Read, Deadline, Release, and Resource Guard

Java pseudocode:

~~~java
String token = secureRandomOwnerToken();
LockResult result = lockClient.acquire(lockKey, token, lease, deadline);

if (result != LockResult.ACQUIRED) {
    return handleContendedOrUnknown(result, deadline);
}

try {
    // Re-read mandatory because an earlier worker may have populated the cache.
    ProductSnapshot cached = cache.getIfPresent(cacheKey);
    if (cached != null && isUsable(cached)) {
        return cached;
    }

    SourceSnapshot source = repository.loadWithVersion(productId);

    // Guard must execute at the authoritative publish/resource boundary.
    return cachePublisher.publishIfCurrent(
            cacheKey, source, capturedGeneration);
} finally {
    lockClient.releaseIfStillOwner(lockKey, token);
}
~~~

`LockResult`, `SourceSnapshot`, `capturedGeneration`, and `publishIfCurrent` are illustrative abstractions. On `unknown`, never enter `try`. If a process pause expires the lease mid-try, `finally` runs late; **resource guards protect against stale owners**.

Avoid holding locks across slow multi-hop network calls, which increase expiry risk, contention, and partial side effects. Structure work into:
- Read-only computation outside critical sections where possible.
- Short source transactions checking invariants and committing.
- Version/generation-guarded cache publishing post-commit.
- Idempotent cleanup and releases.

## 29. Why Redisson Watchdogs Are Not an Absolute Guarantee

Libraries like Redisson auto-renew leases via a background watchdog while the client appears healthy. This helps avoid TTL expiration on long tasks **so long as the watchdog runs and reaches the coordinator**.

Failure modes remain:
- Stop-the-world JVM GC pauses exceeding lease TTL.
- Suspended containers/VMs or CPU starvation.
- Network partitions blocking renewal packets.
- Redis failovers altering lock state.
- Process crashes or blocked watchdog executors.
- Paused workers resuming side effects post-expiry.

Watchdogs aid liveness and cut operational noise, yet **cannot prove stale owners will never write**. Always read exact library docs for version semantics, watchdogs, fair locks, reentrancy, interruption, fencing support, and failovers—never infer guarantees from method names.

## 30. Match Primitives to Invariants, Not Habit

| Need | Suitable Primitive | Why |
| --- | --- | --- |
| Coalesce cache MISSes in one JVM | Caffeine loader/compute/single-flight | No network coordination required |
| Cut duplicate cache fills across replicas | Redis lease + versioned/conditional publish | Occasional duplicates under failure are tolerable when source survives |
| Update one versioned row | Optimistic locking / conditional `UPDATE` | Enforced directly at the storage layer |
| Deduct inventory / reserve stock | DB transaction + check/unique constraints | Invariants enforced at source |
| Multi-row invariant | DB transaction/locking/isolation | A Redis lock never spans a DB transaction |
| Scheduler leader | Lease + fencing/checkpoints/idempotent jobs | Old workers can resume after pauses |
| Cross-service coordination | Consensus coordinator/revisions + resource fencing | Stronger grant ordering |
| Payments / external side effects | Idempotency + outbox/inbox/state machines | Locks never create exactly-once |

**Not every critical section wants a distributed lock.** When an atomic SQL statement or unique constraint protects the invariant, adding Redis locks adds latency, timeouts, deadlocks, and failure modes without extra correctness.

Conversely, locks help **cut contention**, batch expensive rebuilds, or pin partitioned jobs—treat them as optimization/coordination while letting the resource enforce correctness.

## 31. Failure Matrix: What Happens When Locks Fail?

| Failure | Coordinator View | Worker View | Risk | Mitigation |
| --- | --- | --- | --- | --- |
| Owner process crash | Lease remains until TTL expires | Process gone | Liveness delay | Sensible TTL, bounded retries |
| Long GC / pause | Lease expires, granted to new owner | A resumes thinking it owns lock | Stale owner | Fencing / resource guards |
| Acquire ACK lost | `SET` may have succeeded | Timeout/unknown | Unprotected execution or lock leak | Never enter critical path on unknown |
| Release ACK lost | `DEL` may have run | Timeout | Lock may be free | Compare-token, never blind `DEL` |
| Renew timeout | Renew may or may not have run | Lease unconfirmed | Acting past ownership | Act conservatively, halt side effects |
| Redis primary failover | Lock/counter may vanish in async rep | Two workers think they own lock | Dual owners | Resource-side invariants/fencing |
| Clock drift | Lease timing assumptions break | Local clock misjudges time | Miscomputed lease window | Never trust local wall clocks |
| Network partition | Client unreachable | Timeout while process keeps running | Stale side effects | Deadlines, fencing, source guards |
| Duplicate request | Lock may partially serialize | Retry after dropped response | Repeated side effects | Idempotency / unique keys |
| Old event / replay | Cache update arrives out of order | Consumer writes older version | Cache regression | Monotonic versions/generations |
| Slow source | Lock held long or expires | Waiters pile up | Convoy / stampede | Source bulkheads, deadlines, stale policy |
| Cache outage | Cannot acquire lock | Callers fall back en masse | DB overload | Bounded fallback / rate limits |

**A failure matrix must capture both coordinator and worker perspectives.** Their divergent views create the stale-owner race.

## 32. Observability: Measure Leases and Protected Resources

Lock dashboards should track:

| Group | Metric | Meaning |
| --- | --- | --- |
| Acquisition | acquired/contended/error/unknown rates | Are locks acquired cleanly and outcomes known? |
| Wait | wait duration p50/p95/p99 | Contention and convoys |
| Hold | lease hold duration, work duration | Is work approaching or exceeding lease TTL? |
| Renewal | success/failure/unknown, renewal margin | Risk of losing leases mid-flight |
| Ownership | lease-lost events, stale tokens rejected | Do workers keep running past ownership? |
| Resource | optimistic conflicts, fence rejections, constraint violations | Are correctness barriers actively firing? |
| Cache | duplicate fills, source QPS, rejected stale publishes | Are locks actually curbing stampedes? |
| Reliability | Redis reconnects/failovers, pool waits, timeouts | Is the coordinator healthy? |
| Liveness | waiter counts, max waits, job progress/checkpoints | Are workers starving? |

Logical metric names:

~~~text
app.lock.acquire.duration{lock_family,outcome}
app.lock.hold.duration{lock_family}
app.lock.renew.total{lock_family,outcome}
app.lock.lease_lost.total{lock_family}
app.lock.stale_owner_rejected.total{resource_family}
app.lock.waiters{lock_family}
app.cache.fill_duplicate.total{cache}
app.cache.stale_publish_rejected.total{cache}
app.source.load.duration{source,outcome}
~~~

Keep labels bounded: `lock_family`, `resource_family`, `outcome`, backend, region. **Never put raw resource IDs, tenant IDs, user IDs, or lock keys** in metric labels, and never log owner tokens.

Never track acquisition success alone. A lock service can report 100% acquire success as leases expire and re-issue while **stale owner writes** corrupt data. Monitor resource rejections, duplicate work, freshness, and business invariants.

## 33. Alerts and Thresholds Tied to Contracts

Alert signals:
- Lease hold p99 nearing or exceeding TTL.
- Rising renewal failures/unknowns.
- Rising lock acquire timeouts/unknowns alongside request p99.
- Waiters climbing or wait duration exceeding caller deadlines.
- Unusual spikes in stale fencing rejections (indicating pauses or lease contention).
- Rising optimistic conflicts or unique constraint violations.
- Rising duplicate cache fills or source QPS after lock outages.
- Rising source version mismatches or stale publish rejections.
- Repeated Redis failovers/reconnects.

Avoid one threshold for all lock families. Cache-fill locks may budget 50 ms wait; batch job locks hold longer with heartbeats and checkpoints. **Caller SLOs, TTLs, operation durations, and recovery objectives** must be designed together.

A stale-owner rejection alert can signify **the guardrail is doing its job**, not a bug to silence by deleting fencing. Investigate why workers stalled or lost leases rather than stripping token checks to make dashboards prettier.

## 34. Deterministic Testing: Prove Expired Leases Do Not Protect Writes

Core test sequence:

~~~text
1. Worker A acquires lease token-A, fencing generation 41.
2. A reads source v7, then pauses at a latch before protected write.
3. Advance fake coordinator clock / expire lease per test harness.
4. Worker B acquires generation 42.
5. B registers fence 42 and commits source/resource v8.
6. Release latch so A resumes with generation 41.
7. Resource rejects A's write.
8. Independent read confirms state remains v8.
~~~

Avoid random sleeps. Use:
- Fake clocks/tickers in lock adapter test doubles.
- Redis Testcontainers for `SET NX PX` and Lua release semantics.
- `CountDownLatch`/barriers pausing workers cleanly between acquire, source read, and publish.
- Separate DB transactions verifying resource fencing and optimistic versions.
- Bounded-timeout executors cleaned up in `finally`.

**Note:** advancing an application fake clock does not advance Redis's real TTL clock. Separate unit simulations from integration tests against real backends.

## 35. Test Matrix Covering Key Interleavings

| Test | Sequence | Expectation |
| --- | --- | --- |
| Same-key contention | A holds lease, B acquires | B gets contended during lease |
| Owner token release | A expires, B acquires, A releases | A cannot delete B's lock |
| Owner token renewal | A expires, B acquires, A renews | A cannot extend B's lock |
| Mid-work expiry | A pauses, B acquires | Resource rejects stale A after B registers fence |
| Acquire ACK loss | Redis runs `SET`, client times out | A refuses critical path on unknown |
| Release ACK loss | Redis runs `DEL`, ACK lost | Retries cannot delete a new owner's lock |
| Renew ACK loss | Renew succeeds, response lost | Worker stops treating lease as valid |
| Redis failover | Lock/counter un-replicated | Resource invariants still hold |
| Fencing monotonicity | B token > A token | Resource rejects A after seeing B's fence |
| Counter rollback | Simulate authority restore to stale counter | Reject duplicate/regressed tokens; incident path |
| Duplicate command | Same request retries | Idempotency prevents duplicate side effects |
| Stale refresh publish | Load v8, source moves to v9 | Cache blocks v8 from entering active generation g9 |
| Cache stampede | N replicas MISS same hot key | Bounded source load; duplicate work measured |
| Coordinator unavailable | Lock service down | Fallback, stale serving, or fail-fast per data class |
| Multi-resource locks | Concurrent A→B and B→A | Canonical ordering or deadlock prevention |

A **"single winner on acquire"** test is not enough. Test pauses, expiry, failovers, lost ACKs, and protected resources.

## 36. Testing Redis Release Scripts and Spring Adapters

Integration tests against an isolated Redis test instance should verify:

1. A's `SET NX PX` succeeds; B gets contended on the same key.
2. A releases with matching token → key deleted.
3. A releases with old token after B acquired → B's key stays intact.
4. A renews with old token after B acquired → B's TTL stays untouched.
5. A's lease expires, B acquires, A wakes up → stale write blocked by fencing.
6. Redis command timeout records `unknown`, never `contended` or `acquired`.
7. Lua scripts execute cleanly in Redis Cluster respecting hash slots.
8. Driver reconnects/failovers never mislead clients into assuming ownership on indeterminate outcomes.

Example release check:

~~~text
SET lock:k token-A NX PX 1000 -> OK
Advance/test wait until A expires.
SET lock:k token-B NX PX 5000 -> OK
EVAL compare-delete token-A -> 0
GET lock:k -> token-B
~~~

Use Testcontainers or isolated test instances; never run TTL tests or flushes on shared production Redis. When waiting on real time for expirations, use generous timeouts and polling rather than exact millisecond assertions.

## 37. Testing Business Invariants Independently of Locks

For inventory, run concurrent commands expecting the same initial state:

~~~text
Initial inventory = 1.
Launch 20 distinct reservation requests concurrently.
Every request attempts atomic DB update:
  available >= 1 AND version = expected
Expected:
  exactly one reservation succeeds;
  available never becomes negative;
  each requestId is unique/idempotent.
~~~

Run against a DB engine and isolation level matching production. This proves the **source invariant**, not that Redis eliminated concurrent workers. Test both variants:
- Without locks.
- With locks plus forced mid-critical-section lease expiry.

Both must uphold the invariant. If tests pass only while the Redis lock holds, correctness rests on a fragile lease.

For payments, simulate lost provider responses after charging and retry with the same idempotency key. For jobs, simulate a stale worker resuming post-expiry and confirm checkpoints/unique operation IDs block duplicate execution.

## 38. Runbook When the Lock Coordinator Has Issues

When Redis/coordinator health degrades:
1. Identify affected lock families, critical paths, and data classes.
2. Separate `CONTENDED` from `ERROR`/`UNKNOWN`; avoid infinite retries.
3. For cache-load deduplication locks, fall back to bounded source concurrency or policy-approved stale public values.
4. For business-mutation locks, **never bypass locking and write freely** unless DB/source invariants fully protect correctness on their own.
5. Inspect lease hold durations, renewal failures, Redis failovers, replication lag, and worker pauses/GC.
6. Check resource-side fences, optimistic conflicts, and unique constraints—not just Redis keys.
7. If stale side effects are suspected, halt new workers cleanly, audit source state, and reconcile idempotently.
8. Once the coordinator recovers, avoid thundering waiter retries; ramp up with backoff.
9. Confirm business invariants, source QPS, duplicate operations, and stale cache publishes stay clean before closing the incident.

**Never wipe all lock keys to clear contention** while workers keep running; that grants fresh leases while old owners remain active. Use graceful shutdown/drain, stop new intake, await/cancel workers safely, and reconcile per design.

## 39. Case Study: Price Sync Job Overwrites Newer Snapshot

A price-sync job runs on two replicas using a 10-second Redis lease. Worker A reads price table v15 and pauses in GC. The lease expires; Worker B acquires it and publishes v16. Worker A resumes and writes v15 into the cached snapshot table.

~~~text
T0 A acquires lease.
T1 A reads source v15.
T2 A pauses 15 seconds.
T3 lease expires.
T4 B acquires, reads v16, publishes v16.
T5 A resumes, publishes v15.
T6 API reads stale v15 although source is v16.
~~~

### Why the Lock Was Not Enough

- Redis legitimately granted a fresh lease to B after A's TTL elapsed.
- Owner tokens only stopped A from deleting B's lock—they could not stop A's DB/Redis `SET`.
- Watchdog renewals halted during the long pause.
- Calling `DEL` after A finished could not undo the regressed snapshot.
- Cache TTL kept v15 alive for minutes longer.

### Remediation

1. Give source snapshots monotonic `priceVersion` values.
2. Have refresh workers capture source generation/version upfront.
3. Allow cache publishes only for versions >= active version using atomic compare-and-publish.
4. For DB side effects, enforce optimistic versioning/fencing directly in the DB.
5. Make event/outbox invalidation idempotent so old events never roll generations backward.
6. Emit `stale_publish_rejected`, `lease_lost`, and source version mismatch metrics.
7. Add a latch-driven test verifying the A-pause / B-publish / A-resume interleaving.

**Required outcome:** A may keep running after waking up, yet every stale-generation write from A is rejected by the resource. Correctness never assumes processes halt cleanly before TTL expires.

## 40. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Treating `SET NX PX` as an absolute mutex | Stale owners post-lease-expiry | Resource fencing / DB invariants |
| Stretching TTL to "prevent" overlap | Poor liveness without preventing long pauses | Deadlines + fencing |
| Releasing via `DEL key` | Old owner deletes new owner's lock | Compare-and-delete with token |
| Blind `PEXPIRE` renewal | Extends another owner's lease | Compare-token renewal script |
| Calling UUID owner tokens "fencing tokens" | No new-vs-old ordering | Monotonic grant generations |
| Fetching fence after work starts | Stale owner can grab a newer token | Issue token atomically with grant |
| Treating Redis `INCR` as failover-durable | Counters can regress or vanish | Durable/linearizable authority |
| Checking fencing in app while resource skips it | Downstream still takes stale writes | Enforce at resource |
| "Last-seen" fencing without registration awareness | Overclaiming immediate revocation | Register new epoch per protocol |
| Using locks instead of DB constraints | Overselling/lost updates on lease faults | Atomic transactions / constraints |
| Using locks instead of idempotency | Duplicate charges/jobs on retries | Idempotency keys / unique state |
| Not re-reading cache post-acquire | Redundant source loads | Double-check after lock |
| Infinite lock waits | Thread exhaustion | Deadlines, bounded wait/backoff |
| One global lock for all keys | Contention and convoys | Resource-scoped locks |
| Bypassing locks unboundedly during outages | Source stampedes | Bulkheads / rate limits / stale policies |
| Treating watchdogs as safety proof | Pauses/networks outlast renewals | Fencing / resource guards |
| Treating Redlock as failure-proof | Ignores clock/network assumptions | Read failure model, fence, and test |
| Acquiring multi-resource locks in arbitrary order | Deadlocks | Canonical order / DB transactions |
| Old events overwriting new caches | Version regression | Generation guards / idempotent consumers |
| Testing only single-winner acquisition | Misses stale-owner races | Pause/expiry/failover/ACK-loss tests |

## 41. Design and Operations Checklist

~~~yaml
# Illustrative architecture checklist; not directly runnable config.
service: DATA_CACHING
chapter: Design Pitfalls
topic: Using distributed locks as an absolute guarantee of correctness
lock:
  purpose: explicitly-performance-or-correctness-coordination
  scope: matches-protected-resource-invariant
  ownerToken: random-per-acquire
  lease: bounded-with-deadline
  acquireUnknown: never-enter-critical-path
  release: atomic-compare-and-delete
  renew: compare-owner-token
  maxHold: defined
  wait: bounded-with-jitter
fencing:
  requiredForStaleOwnerSensitiveWrites: yes
  token: monotonic-and-issued-with-grant
  authority: durable-linearizable-or-resource-native
  resourceChecksToken: atomic
  newEpochRegisteredBeforeProtectedWork: yes
  oldOwnerRejected: tested
businessCorrectness:
  sourceOfTruth: authoritative
  optimisticVersionOrConstraint: enforced
  idempotency: stable-command-key
  sideEffects: outbox-inbox-or-state-machine
cache:
  stampedeLock: optimization-only
  fill: source-version-or-generation-guard
  stalePolicy: per-data-class
  fallback: bounded
failureModes:
  - process-pause-and-long-gc
  - network-partition
  - acquire-release-renew-ack-loss
  - redis-failover-and-replication-lag
  - lease-expiry-mid-work
  - duplicate-request-and-replay
observability:
  - acquire-contended-error-unknown
  - wait-and-hold-duration
  - renew-and-lease-lost
  - fencing-rejections
  - optimistic-conflicts
  - duplicate-cache-fills
  - source-qps-and-stale-publish
tests:
  - compare-and-delete-owner-token
  - compare-and-renew-owner-token
  - stale-owner-after-expiry
  - fencing-and-resource-atomicity
  - redis-failover-unknown-outcome
  - duplicate-side-effect-idempotency
  - cache-refresh-version-guard
  - source-invariant-with-and-without-lock
~~~

Before deploying a distributed lock to production, answer:

1. Does the lock only reduce duplicate work, or is it part of business correctness?
2. Which resource is protected, and what is the exact invariant?
3. If an owner pauses longer than TTL, where could the stale worker still write?
4. Are owner tokens restricted to release/renew, or mistaken for fencing tokens?
5. Which authority issues fencing tokens, and does monotonicity survive failovers?
6. Does the target resource atomically reject stale tokens?
7. Is the new generation registered before or after the worker begins side effects?
8. If acquire, renew, or release times out with an unknown outcome, what does the worker do?
9. Are blind `DEL` releases or blind `PEXPIRE` renewals eliminated?
10. Do critical sections hold leases too long across DB or network calls?
11. Do DB constraints, optimistic versions, and idempotency keys guard invariants independently?
12. When Redis is down, does source fallback respect QPS and concurrency bounds?
13. Do cache fills re-read after acquiring and verify versions before publishing?
14. Have tests paused an owner, expired its lease, granted a new owner, and resumed the old one?
15. Have tests injected failovers, lost ACKs, duplicate requests, and out-of-order events?
16. Are stale-owner rejections and resource conflicts emitted as metrics confirming fencing works?
17. When locking multiple resources, are acquisition order and transaction semantics explicit?
18. Does a runbook handle quorum loss or Redis failover without wiping lock keys broadly?

## 42. Self-Check Questions

1. Why is a TTL-based distributed lock a lease rather than permanent ownership?
2. Distinguish safety from liveness in a locking protocol.
3. What race arises when Worker A pauses past TTL and B acquires the lock?
4. What does `SET key token NX PX ttl` guarantee on a Redis primary?
5. Does an acquisition timeout prove the lock was not created?
6. Why must you never release via `DEL lock-key`?
7. What does compare-and-delete Lua protect against, and what does it leave unprotected?
8. What can blind `PEXPIRE` renewal do to a new worker's lock?
9. How does an owner token differ from a fencing token?
10. Why are UUIDs or local timestamps unreliable as fencing tokens?
11. What happens to Redis `INCR` counters across primary failovers?
12. Where must fencing tokens be enforced?
13. What race window exists in last-seen-token fencing before the resource sees the new token?
14. Why must fencing tokens bind to grants rather than being requested after work begins?
15. How do database constraints and optimistic locking preserve invariants if a lock expires?
16. Why do locks not replace idempotency when a payment provider charges before a dropped ACK?
17. When is Caffeine single-flight sufficient without a distributed lock?
18. Why must you re-read the cache after acquiring a stampede lock?
19. Contrast a cache-stampede lock with an inventory-correctness lock.
20. Which assumptions does Redlock rely on, and why is it not an absolute guarantee?
21. Does a consensus coordinator solve stale processes continuing after lease expiration?
22. What do Redisson watchdogs help with, and what can they still not guarantee?
23. How do overly broad lock scopes cause contention and convoys?
24. How do deadlocks happen when two workers lock multiple resources in opposite orders?
25. If renewal times out, why should the worker treat the lease as potentially lost?
26. Can a stale cache refresh publish v8 after the source committed v9 even while its lease is still active?
27. How do generation/version guards protect freshness differently from locks?
28. During a Redis lock coordinator outage, can public descriptions and payment state share the same fallback policy?
29. Which metrics expose lock contention, expired leases, and rejected stale owners?
30. Design a latch-based test reproducing A-pause, B-commit, and A-resume.
31. How do you test that A's old release token leaves B's lock untouched?
32. How do you test Redis ACK loss without misassuming the command outcome?
33. Why is testing only "one winner per acquire" insufficient?
34. Give an example of an invariant better enforced by an atomic DB `UPDATE`.
35. When a job triggers external side effects outside the DB, how do outbox/inbox/state machines and idempotency work together?
36. Analyze a stale-owner incident and propose an appropriate resource-side guardrail.

## 43. Conclusion: Locks Coordinate Work; Resources Guard Correctness

**Using distributed locks as an absolute guarantee of correctness** is a dangerous pitfall because TTL-backed locks are **leases**. Processes pause past leases, lose connectivity, miss renewals, or wake up after failovers; new workers acquire valid leases while old workers keep running. Owner tokens keep releases and renewals safe without stopping stale writes. Redis `SET NX PX`, Redlock, and watchdogs must all be understood within their failure models and assumptions.

In **DATA_CACHING**, locks are often valuable to curb duplicate cache fills, refresh jobs, or rebuilds. Even so, cache publishes must still be fenced by source versions, generations, or conditional writes so stale loaders never overwrite newer snapshots. Whenever locks touch inventory, payments, permissions, or non-idempotent side effects, **database constraints, transactions, optimistic concurrency, resource-enforced fencing, idempotency, and outbox/inbox patterns** are what actually uphold invariants.

Design leases with deadlines, random owner tokens, atomic compare-and-delete/renew, bounded waits, capped retries, and clear observability. When fencing is required, bind monotonic tokens to grants and enforce registration/validation at the resource while respecting pre-registration windows. Test by pausing workers, expiring leases, granting new owners, injecting failovers/ACK losses, and asserting source state never regresses.

**A good distributed lock keeps concurrent work orderly; a correct system still protects data when leases expire, coordinators fail, and stale workers unexpectedly resume.**
