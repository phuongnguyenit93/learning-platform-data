# Verifying Cache Loss Does Not Break Business Invariants

Caches are widely used to cut latency, reduce database accesses, and absorb read load. However, caches can lose data during node restarts, key evictions, TTL expirations, cluster failovers, flushes, or network partitions. If a system relies on a cache to hold business state without a durable backing store or proper recovery protocol, an incident that seems merely performance-related can cause lost orders, oversold inventory, duplicate transactions, or corrupted processing states.

Reliability testing must prove that losing cache does not break business invariants. An invariant is a condition that must always hold true whether requests succeed, fail, retry, run concurrently, or the system restarts. For example: a transaction code is recorded only once; reserved quantity never exceeds sellable quantity; transaction totals never change on retries; a workflow never regresses from a completed state to an older state.

It is essential to identify what data the cache holds and its role on the write path. If the cache stores only reconstructible copies, cache loss primarily impacts latency and origin load. If the cache stores temporary state, reservations, deduplication keys, or write-behind buffers, losing it can directly affect correctness. This lesson guides classifying data, designing cache-loss scenarios, testing concurrency and recovery, and collecting evidence that business logic remains accurate after failures.

## 1. What Is a Business Invariant?

A business invariant is a condition that must remain true across every valid state of the system. Invariants must be expressed so they can be verified through observable data or behavior rather than vague statements such as "orders must be accurate."

Examples:

| Business Domain | Verifiable Invariant |
|---|---|
| Orders | One order ID yields only one valid order-creation outcome |
| Payments | One payment operation is never charged twice |
| Inventory | Reserved quantity never exceeds available quantity |
| Transfers | Sum of debits and credits in a transaction balances |
| Registrations | One user never claims two slots for the same quota if rules permit only one |
| Workflows | State never regresses from completed to pending due to stale cache |
| Access control | Revoked permissions are never re-granted by outdated cache copies |
| Message processing | One logical event never creates duplicate side effects outside contract |

An invariant should include four parts:

1. **Subject:** which data or operation is constrained.
2. **Condition:** the rule or expression that must hold.
3. **Scope:** a single request, transaction, tenant, or the whole system.
4. **Verification timing:** after commit, after retry, after recovery, or continuously throughout.

Example for inventory:

\[
\text{available} = \text{onHand} - \text{reserved}
\]

and:

\[
0 \leq \text{reserved} \leq \text{onHand}
\]

Tests must evaluate invariants after the cache is cleared, after concurrent reserve requests execute, and after the service restarts. Checking only HTTP success responses is insufficient to prove business data remains accurate.

## 2. Distinguishing Cached Data from the Source of Truth

Before injecting faults, list all data held in cache and identify which source holds final authority.

### 2.1. Reconstructible Copy Caches

Examples: product detail pages, catalogs, query results, display configurations, or aggregated data. On cache loss, the system can re-read the source and rebuild entries. Main risks are higher load, higher latency, stale data, or source overload during rebuilds.

### 2.2. Caches Holding Temporary Control State

Examples: short-lived locks, rate-limit counters, sessions, deduplication records, token buckets, or in-flight state. Losing this data can cause an operation to run again, callers to lose sessions, or limits to reset. Determine whether this state can be reconstructed and what side effects losing it may cause.

### 2.3. Caches Acting as Write Buffers

Some architectures use write-behind or in-memory/cache queues to defer writes to durable storage. In that case, cache is no longer merely a performance copy. If data has not been committed or written to a durable log, cache loss can cause business data loss. The design must enforce durable acknowledgement, replication, journals, or outboxes before telling callers an operation was accepted.

### 2.4. Document Data Ownership Explicitly

For each state category, document:

- Which system is the source of truth.
- Whether the cache holds a copy or sole state.
- Where data is created, updated, and invalidated.
- How it can be reconstructed.
- What impact losing cache data causes.
- Who owns post-recovery reconciliation.

Without identifying the source of truth, pass criteria cannot be established for a cache-loss test.

## 3. Types of Cache Loss to Test

Cache loss does not mean only wiping all keys. Different conditions produce different outcomes:

| Scenario | Description | Risk to Test |
|---|---|---|
| Eviction | Some keys dropped due to memory pressure | Rising misses, lost temporary state |
| TTL expiration | Keys expire over time | Concurrent refreshes, freshness/slowness |
| Process restart | Cache node or application restarts | Lost in-memory state, warm-up |
| Full flush | Entire cache namespace or database cleared | Cache stampede, origin overload |
| Node failure | One cluster node drops | Keys partitioned on failed node, failover |
| Cluster failover | Primary/replica switch | Replication lag, unsynced writes |
| Network partition | Application cannot reach cache | Fallback, split-brain, write errors |
| Partial corruption | Subset of entries fail schema or value checks | Reading invalid data |
| Namespace/key migration | Key prefix or version changes | Mass misses, reading wrong version |
| Cache capacity exhaustion | Unable to write new entries | Cache bypass, write-path errors |

Scenarios should separate total cache loss from losing a subset of keys. Full flushes test cold-cache resilience; selective evictions test reliance on specific keys; network partitions test how the service behaves when the cache is unreachable while the data source stays healthy.

## 4. Why Cache Loss Can Break Invariants

A cache miss itself should never alter business data. Risk arises when logic relies on cache to decide whether an operation may proceed, or when fallback/retry fails to preserve the same semantics as the normal path.

Common bugs:

- Two requests both see a cache miss and both create the same record.
- Cache holds inventory counts, is cleared, and reloads from an unsynchronized replica.
- Idempotency keys live only in cache; cache loss causes retries to charge payments again.
- Locks in cache vanish; two workers execute the same job concurrently.
- Cache invalidation is lost; old values are written back after source commit.
- Write-behind buffers are lost before data reaches durable storage.
- Cache failover switches to a replica missing the latest writes.
- Service falls back to default values and accidentally permits invalid actions.

Therefore, inspect both final persisted data and decisions made while the cache was unavailable.

## 5. Cache-Aside and the Read Path After Cache Loss

In cache-aside, the application reads the cache first; on miss, it reads the source and writes the result to cache. When cache is lost, initial requests go down to the source.

Conceptual read flow:

~~~text
value = cache.get(key)
if value exists and is valid:
    return value

value = source.read(key)
cache.put(key, value)
return value
~~~

The fallback path must preserve business rules:

- If the source is unreachable, never synthesize plausible-looking default values.
- If the source is a replica, check version or consistency requirements.
- If many requests miss together, avoid generating unbounded concurrent load.
- If data does not exist, negative caching must enforce its own TTL and invalidation.
- If `cache.put` fails after `source.read` succeeds, the response must still reflect the accurate source result per contract.

The cache may be unable to accept writes while the source remains readable. In that case, the application can return the result directly and record a cache write failure metric; never turn an optimization failure into a business failure if the contract allows bypass.

## 6. Write Path and Protecting Data Correctness

A common cache-aside pattern writes the source first and then invalidates the cache:

1. Commit the change to the source of truth.
2. Invalidate related cache keys.
3. Subsequent requests read fresh data from the source and repopulate the cache.

This order reduces the chance of caching uncommitted values, yet still suffers race conditions if invalidation is lost or an in-flight stale read writes back to cache after commit.

### 6.1. Invalidation Race

Example:

1. Reader A reads version 10 from the database.
2. Writer B commits version 11.
3. Writer B deletes the cache key.
4. Reader A finishes late and writes version 10 into cache.
5. Subsequent requests receive version 10 even though the source is at version 11.

Solutions include versioned keys, version-based compare-and-set, fencing tokens, or writing cache entries tagged with source version to reject stale versions. Tests must force this exact race ordering using barriers instead of relying on sleeps.

### 6.2. Transactions and Outboxes

When source mutations and invalidation events must be coordinated, a transactional outbox saves events within the business transaction. A dispatcher publishes events after commit; consumers handle them idempotently. If the process stops after commit and before publishing, the event stays in the outbox for replay.

An outbox alone does not guarantee instant cache freshness. It provides durable event delivery so the cache converges; freshness windows and delayed-event behavior still must be defined.

## 7. Invariants Must Not Rely Solely on Cache

Conditions with business impact must be enforced at a source with matching consistency guarantees:

- Unique constraints or durable idempotency records to prevent duplicate creations.
- Transactions or atomic conditional updates to protect balances and inventory.
- Version checks to stop newer states from being overwritten by older copies.
- Durable queues/outboxes so accepted events are never dropped.
- Workflow state machines to reject invalid transitions.
- Authorization checks against sources with sufficient freshness, not arbitrary caches.

Cache can accelerate state reads or provide admission hints, but must never be the sole safeguard for critical invariants if losing the cache eliminates that protection.

### 7.1. Atomic Reservation

For inventory, instead of reading quantities from cache and decrementing in application code, use transactions or conditional updates at the source:

~~~sql
UPDATE inventory
SET reserved = reserved + 1
WHERE sku = :sku
  AND reserved + 1 <= on_hand;
~~~

Then inspect the affected row count. If zero rows updated, the reservation is rejected. Cache may serve display counts, while reservation decisions must rely on atomic operations at the authoritative source.

### 7.2. Durable Idempotency

For order creation or payments, idempotency keys must be stored alongside results or operation states somewhere immune to cache flushes. Retrying the same key must return the existing outcome or in-progress status—never create a new side effect.

## 8. Cache Data Loss Under Concurrent Requests

After a full flush or node restart, many requests can read the same key simultaneously. If all call the source, the origin can overload. If all compute and write state concurrently, duplicates or lost updates can happen.

Measures to evaluate:

- Single-flight / request coalescing so one request loads a key while others wait or use stale data per policy.
- Bounded concurrency for cache rebuilds.
- TTL jitter to avoid simultaneous key expirations.
- Dedicated rate limits on the origin during cold-cache phases.
- Atomic writes or versioned compare-and-set.
- Admission control when the source hits thresholds.

Single-flight eliminates duplicate work only within its coordination scope. If separate processes keep separate local locks, each process can still hit the source once. Define coalescing scope explicitly: thread, process, node, or cluster.

## 9. Locks, Leases, and Fencing When Cache Is Lost

Some systems use distributed locks in cache to ensure only one worker executes a task. If a lock key is evicted or lost during failover, a second worker may assume the lock was released.

Locks in cache must be treated as bounded coordination helpers, not sole proof that a side effect occurs only once.

### 9.1. Expiring Leases

Leases cap how long a worker holds execution rights. Workers must renew leases while active; if a lease expires, another worker can take over. Handle cases where an old worker keeps running after lease expiration.

### 9.2. Fencing Tokens

A fencing token is a monotonically increasing sequence number attached to each lock grant. The data source rejects operations from workers presenting tokens older than the latest accepted token. This stops old workers from writing after their authority expired.

### 9.3. Testing Lock Loss

Have two workers contend for one job. Let worker A acquire the lock, then flush the cache or partition the cache before A finishes. Let worker B acquire a new lease and process. Verify the business source accepts only valid fenced/idempotent operations and final results are never overwritten by worker A.

## 10. Cache Loss and Idempotency

If idempotency records live only in cache, a cache flush can make the system forget a completed operation. Callers retrying the same request will trigger the side effect again.

Tests must:

1. Send an operation with idempotency key `K`.
2. Confirm the side effect committed and the result was saved.
3. Clear the cache holding idempotency records.
4. Retry with the same key `K`.
5. Verify the durable source or operation store returns the original result.
6. Reconcile actual side-effect counts.

If an architecture intentionally uses cache for deduplication, prove deduplication data is reconstructed from durable logs or uses long enough retention with failover handling. The TTL of idempotency records must exceed the retry/replay window committed by the business.

## 11. Sessions and Temporary State

Cache loss can erase sessions. Distinguish:

- Sessions holding only reconstructible UI state.
- Sessions holding shopping carts or uncommitted progress.
- Sessions holding authentication or permission data.
- Sessions holding workflow state already confirmed to the user.

When sessions vanish, the system can prompt re-authentication or restore from durable storage. Never infer whether a user completed or did not complete a transaction solely from the session cache.

For critical temporary state, persist checkpoints or durable operation IDs. Callers can resume by querying operation status rather than depending on in-memory sessions.

## 12. Cache Failover and Replication Lag

Cache clusters may employ primary/replica topologies or sharding. When switching primaries, a replica might lack the latest writes. A cache key updated on the primary but not yet replicated can disappear after failover.

Verify:

- Does write acknowledgement mean local memory only or replicated?
- How is replica lag measured and bounded?
- On failover, can clients read an older version?
- Do cache clients retry writes against the new node?
- Can split-brain or dual-primary writes occur?
- Are key expirations and evictions consistent across nodes?

Do not assume all cache products share identical durability semantics. Document the actual persistence, replication, and failover settings of your platform; tests must run against the deployed configuration.

## 13. Safe Cache Warm-Up and Reconstruction

After cache loss, rebuilding can burden the origin heavily. Warm-up needs guardrails:

- Populate prioritized key groups rather than scanning all data.
- Bound QPS and concurrency to the source.
- Use controlled batch sizes.
- Never load data from replicas exceeding freshness/consistency budgets.
- Record versions and timestamps of new entries.
- Pause or throttle warm-up if source latency or error rates cross gates.

Cache warm-up should be resumable or safely repeatable. If warm-up fails midway, subsequent runs must never duplicate business data or regress versions.

### 13.1. Prioritizing Keys by Impact

Preload frequently accessed keys or those on critical paths. Priorities must come from telemetry and business requirements rather than assuming all old keys need immediate loading.

### 13.2. Do Not Turn Warm-Up into an Overload Source

Warm-up can contend for connections and I/O with live requests. Use dedicated quotas, rate limits, and backpressure. Speed up only when the source has headroom and live traffic SLIs remain stable.

## 14. Verifying Invariants After Cache Loss

Do not check only that the cache repopulated. Verify business state independently of the cache:

- Read directly from the source of truth or trusted reconciliation queries.
- Check unique keys and side-effect counts.
- Recompute totals for balances, inventory, or workflow states.
- Cross-check outboxes, broker offsets, and event IDs.
- Verify no version regressions occurred.
- Scan for pending/unknown operations needing reconciliation.
- Confirm no stale workers continued writing after failover.

For large datasets, use invariant queries, checksums, aggregate counts, or targeted samples. Explicitly document check scope and limits; never claim full dataset correctness if only a small sample was inspected.

## 15. Designing a Cache-Loss Test Matrix

| Scenario | Impact | Invariant to Verify |
|---|---|---|
| Full cache flush | Cold cache and rising source QPS | No duplicate/lost writes; source preserves invariants |
| Evict inventory key | Re-read quantity from source | No reservations exceed on-hand |
| Lose idempotency cache | Caller retries committed operation | Only one side effect per key |
| Lose distributed lock | Two workers may execute together | Fencing or idempotency stops bad writes |
| Cache partition | App cannot read/write cache | Fallback does not alter business semantics |
| Cache failover with replica lag | Latest keys may be lost | Versions do not regress past policy; source remains right |
| Lost invalidation event | Cache holds old copy | Freshness limits and version checks protect decisions |
| Concurrent cache misses | Many requests load same key | No duplicate operations or source overload |
| Mid-flight warm-up failure | Cache only partially populated | Safely repeatable without losing source data |
| Partial corruption | Entries fail schema/value checks | Invalid entries rejected, unused for decisions |
| Restart during write-behind | Unflushed buffer | No loss of acknowledged operations |
| Session cache loss | Session state disappears | Committed operations remain queryable and unduplicated |

## 16. Creating Reproducible Faults

To test race conditions, inject faults at deterministic points:

1. Create data and record the initial version.
2. Place a barrier after a request observes a cache miss, before reading the source or writing cache.
3. Have a writer commit a new version and emit invalidation.
4. Release the reader to finish.
5. Verify the cache does not regress to the old version.

For locks:

1. Worker A acquires a lease and receives a fencing token.
2. Clear cache or expire the lease while A is still processing.
3. Worker B acquires a new token and performs its operation.
4. Let A resume writing.
5. Verify the source rejects operations carrying the old token.

Use latches, barriers, or test hooks to synchronize execution points. Random sleeps can help surface races in stress testing, yet cannot serve alone as proof of a specific ordering.

## 17. End-to-End Example: Cache Loss in an Ordering Flow

Suppose the product page reads inventory from cache while the ordering API creates reservations in the database. Cache holds display counts plus helper keys to offload traffic.

### 17.1. Baseline

- Source of truth is the inventory and reservation tables.
- Cache holds versioned inventory copies.
- Write API uses transactions or conditional updates.
- Every order request carries an idempotency key.
- Reservations have durable IDs and statuses.

### 17.2. Inducing the Incident

1. Load inventory version 80 into cache.
2. Send an order request and confirm the reservation committed.
3. Flush cache or disconnect the cache node.
4. Send multiple concurrent order requests for the same SKU.
5. Retry a committed request using the same idempotency key.
6. Allow cache to rebuild from source while traffic continues.

### 17.3. Reconciliation

- Total reservations never exceed on-hand inventory.
- Each idempotency key yields a single business outcome.
- Zero duplicate reservations caused by cache misses.
- Rebuilt cache holds no version lower than committed source versions.
- Rejected requests return proper error codes; zero partial reservations written.
- Queues, retries, and database pools return to steady ranges.

### 17.4. Pass Criteria

Cache loss may slow responses or lower cache hit ratio, yet inventory, order, and payment invariants remain intact. After warm-up, the cache converges to source versions without bursts overloading dependencies.

## 18. Example: Cache Loss When a Payment Operation Already Committed

A payment request uses idempotency key `K`. The provider confirmed the transaction and the service persisted the result durably, yet the cache lookup entry for `K` is flushed before the caller receives a response. The caller times out and retries `K`.

The test must prove:

- The operation store or database still holds the committed result.
- Retrying `K` returns the prior operation's result or status.
- No new payment command is sent to the provider.
- If the provider result is still undetermined, the service maintains a pending/unknown status and reconciliation continues.
- Logs correlate request attempts, operation IDs, provider transaction IDs, and cache events.

If the system stores key `K` solely in cache with no durable record, this is a design flaw to catch—never treat a cache miss as proof that an operation never happened.

## 19. Observability and Evidence

To assess whether cache loss impacted business logic, collect metrics across cache, source, and business outcomes.

### 19.1. Cache and Rebuild

- Hits, misses, evictions, expirations, and write failures.
- Counts of lost or invalid keys.
- Cache node restarts/failovers and replication lag.
- Rebuild QPS, concurrency, duration, and failures.
- Warm-up progress and populated key counts.
- Cache versions/epochs and source versions.

### 19.2. Data Source and Invariants

- Commit/rollback counts.
- Unique constraint conflicts.
- Reservation, payment, order, or operation counts.
- Duplicate events and idempotency hits.
- Version regressions and stale reads.
- Pending/unknown transactions.
- Invariant query or checksum results.

### 19.3. Load and SLIs

- Source QPS and connection pool wait.
- p50/p95/p99 latency.
- Error/timeout rates.
- Queue depth and oldest age.
- Retry attempts per logical operation.
- CPU, memory, disk, and I/O.
- Error budget burn and recovery duration.

Attach experiment IDs, request IDs, operation IDs, appropriately protected cache keys, and source versions to evidence. Never log secrets or sensitive payloads just to trace caches.

## 20. Pass Criteria

A cache-loss test can specify criteria such as:

- Source of truth is defined for all business-impacting state.
- Cache misses/flushes do not bypass transactions or constraints protecting invariants.
- Retrying the same operation ID / idempotency key creates no duplicate side effects.
- Losing locks or leases never lets old workers overwrite new workers.
- Rebuilt cache data does not regress versions outside consistency policies.
- Invalidation races do not resurrect stale copies beyond freshness budgets.
- Cache stampedes are bounded so the source continues serving critical flows.
- Write-behind reports accepted only after durable acknowledgement per contract.
- Warm-up is repeatable without mutating business data.
- Invariants are checked independently of cache after faults and recovery.
- SLIs, backlogs, and resources return to targets within defined deadlines.
- Evidence links faults, requests, commits, cache states, and final outcomes.

Do not require cache hit ratio to snap back to baseline immediately while the system conducts controlled rebuilds. The primary objective is business correctness and availability within committed bounds; cache performance is evaluated separately.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating flush-prone cache as source of truth | Business state lost on cache loss | Define durable source or journal mechanism |
| Using cache as sole duplicate guard | Retries after flush duplicate side effects | Persist idempotency durably |
| Reading stock from cache then decrementing non-atomically | Overselling stock | Conditional updates/transactions at source |
| Invalidating without handling old readers | Old versions written back | Versioned keys, CAS, or fencing |
| Treating lost distributed lock as safe release | Two workers process concurrently | Leases, fencing tokens, and idempotency |
| Rebuilding all keys simultaneously | Cache stampede and source overload | Bounded warm-up, coalescing, and quotas |
| Falling back to default values | Permits invalid decisions | Return unavailable or explicit degraded state |
| Checking only cache after flush | Misses business invariant violations | Reconcile source and side effects |
| Ignoring write-behind buffers | Confirmed writes lost | Durable logs and explicit acknowledgements |
| Not testing replica lag | Cache reloads stale versions | Version checks and consistency gates |

## 22. Pre-Conclusion Checklist

- [ ] Defined business invariants and how to verify them independently of cache.
- [ ] Classified caches as copies, temporary state, or write buffers.
- [ ] Identified sources of truth and durable acknowledgements.
- [ ] Tested eviction, TTL, restart, flush, node failure, and network partitions as applicable.
- [ ] Fallback read paths do not invent bad defaults or read replicas beyond policy.
- [ ] Write paths preserve transactions, unique constraints, and idempotency.
- [ ] Invalidation races and version regressions were tested.
- [ ] Concurrent misses and cache stampedes are bounded.
- [ ] Locks/leases enforce fencing or equivalent side-effect safeguards.
- [ ] Sessions and committed operations remain queryable after cache loss.
- [ ] Warm-up enforces quotas, readiness, and repeatability.
- [ ] Write-behind guarantees durable persistence before confirmation.
- [ ] Reconciled source data, side effects, and workflows after faults.
- [ ] SLIs, retries, queues, and dependencies recovered within limits.
- [ ] Evidence carries experiment IDs, versions, timestamps, and operation IDs.

Losing cache must never alter business truth. To prove this, identify the source of truth, enforce invariants where consistency guarantees match, and test fallback, retry, concurrency, lock, and rebuild paths. A cache may temporarily lose hit ratio or require warm-up time, yet confirmed operations must stay queryable, retries must never duplicate side effects, and reconstructed data must never regress versions. Independent post-fault reconciliation provides the strongest evidence that the cache remains strictly a bounded supporting layer within design limits.
