# Ordering Cache and Database Updates During Failures

## Learning Objectives

After this lesson, learners will be able to:

- Explain why the order of database writes, cache updates, and invalidations determines consistency during mid-flight failures.
- Distinguish cache-aside, write-through, and write-behind along with the risks when one step succeeds while another fails.
- Choose a write order matching the authoritative data source and freshness requirements.
- Handle race conditions where old data is reloaded into cache after the database updates.
- Design transactional outboxes, idempotent retries, version checks, and reconciliation to repair divergent state.
- Test failure points before/after commit, during invalidation, during retries, and during cache recovery.
- Verify data invariants, SLIs/SLOs, and post-incident recovery evidence.

## 1. Why Update Order Matters

Many systems use a database as the authoritative data source and a cache as a fast-read copy. When a write occurs, the application often has to mutate the database while also updating or invalidating the cache. These two operations rarely execute inside a single atomic transaction. One step may succeed while the other times out, loses connectivity, or terminates when the process stops.

For example, an application updates a product's price from 100,000 to 120,000 VND. The database commits the new price successfully, but the cache delete command times out. If the cache keeps returning the old price, users see outdated data. Conversely, if the application updates the cache first and the database rolls back, the cache displays the new price even though the primary source still stores the old one.

Therefore, the question is not simply "write cache first or database first?" You must determine:

1. Which source is authoritative for the data?
2. What level of stale data does the system tolerate, and for how long?
3. When a step fails, what states can be observed?
4. How do we detect and repair divergent state after the request finishes?
5. Are retries safe, and how do we prevent new data from being overwritten by old data?

For most cache-aside models, the database is authoritative. A common rule is to commit the database first and then invalidate the cache. Even this order still exhibits race conditions and stale windows; it must be combined with versioning, outboxes, retries, and testing.

## 2. Distinguishing Write Patterns

### 2.1 Cache-Aside

The application reads and writes the cache itself. On reads, it checks the cache; on a miss, it reads the database and populates the cache. On writes, it typically updates the database first and then invalidates the cache so the next read fetches fresh data.

Advantages:

- The database remains the authoritative source.
- Cache can be reconstructed from the database.
- The application explicitly controls keys, TTLs, and invalidation.

Risks:

- Database commit succeeds while invalidation fails, leaving the cache stale.
- Invalidation succeeds while database rolls back, clearing cache unnecessarily; this is usually safe for correctness, though it increases read load.
- Concurrent read requests can load old data into the cache after another request has already updated the database.

### 2.2 Write-Through

The application writes through a cache or data-access layer responsible for updating both cache and database. Depending on implementation, the operation may update the database first then cache, or let the cache layer coordinate ordering.

Write-through keeps the cache updated right after writes, yet does not automatically create an atomic transaction across two systems. If the cache write succeeds and the database fails—or vice versa—rollback/repair rules are still required. Call it atomic only when the architecture truly enforces atomicity and can prove it.

### 2.3 Write-Behind / Write-Back

The application writes to the cache first, and a worker or queue writes to the database asynchronously later. This reduces write latency and coalesces updates, but the cache or journal can hold data not yet persisted to the primary source.

Primary risks:

- Cache loses data before the worker persists it to the database.
- Write queues experience backlogs, retries, or dead-lettering.
- Updates are written out of order or repeated multiple times.
- The system returns success to users before data reaches its committed durability guarantee.

Write-behind is appropriate only when the organization accepts those semantics and provides a durable journal, replay, idempotency, backlog monitoring, and recovery procedures. You cannot apply the "always write database before cache" rule to this pattern without rethinking the architecture.

### 2.4 Quick Comparison

| Pattern | Typical Authoritative Source | Common Order | Risk on Mid-Flight Failure |
| --- | --- | --- | --- |
| Cache-aside | Database | Commit DB → invalidate cache | Stale cache if invalidation fails; race when readers reload old values. |
| Write-through | Usually database, per contract | Write DB and update cache via intermediary layer | Non-atomic dual-write; one side succeeds while the other fails. |
| Write-behind | Journal/cache with designed durability, then DB | Write journal/cache → worker persists DB | Data loss or delay if journal/queue lacks durability or replay errs. |

Before designing update order, state explicitly which pattern is in use. A system may use cache-aside for catalogs while using write-behind for counters or analytics; do not apply one policy blindly to every key.

## 3. Database-First, Cache-Second Ordering in Cache-Aside

### 3.1 Basic Flow

With the database as authoritative source, a write flow typically includes:

1. Validate the request, permissions, and input data.
2. Write data to the database inside a transaction.
3. Commit the transaction successfully.
4. Invalidate the cache key or update the cache with the new version.
5. Return the result per API contract and cache-error policy.

Diagram:

```text
Data update request
          |
          v
  Validate / authorize
          |
          v
   BEGIN DB TRANSACTION
          |
          v
       UPDATE DB
          |
          v
        COMMIT
          |
          v
  Invalidate/update cache
          |
          v
  Return result per policy
```

If the database commit fails, never update the cache as if new data were accepted. If the database commit succeeds while cache invalidation fails, the database remains the authoritative state; record the incomplete invalidation and trigger repair mechanisms.

### 3.2 Why You Should Not Invalidate Before Commit

Suppose the application deletes the cache first, and then the database transaction fails. Subsequent read requests will miss the cache and re-read the old value from the database. For correctness, the cache can be repopulated with the valid old value, yet the premature invalidation added load and wasted cache efficiency.

A greater risk arises if a flow writes the new value to cache first and the database rolls back. The cache then exposes uncommitted data. Another request could use that value to make wrong business decisions.

Therefore, in standard cache-aside, commit the primary source first and only then invalidate or update the cache. If updating the cache beforehand is required for low latency, explicit consistency and rollback-handling mechanisms are mandatory.

### 3.3 Invalidation Is Usually Safer Than Directly Writing the New Value

After database commit, the application can:

- Delete the cache key so the next request reads from the database.
- Update the cache with the newly committed value.
- Write a new version/generation so old entries are no longer valid.

Invalidation is usually simpler when data spans multiple relations or requires recomputation. However, deleting cache does not guarantee another in-flight request isn't reading old data and repopulating it afterward. Handle race conditions with versions, fencing/generations, or proper synchronization.

## 4. Failure Windows When Writing Database and Cache

Analyze every point where a process can stop or lose connectivity:

| Failure Point | Database State | Cache State | Required Behavior |
| --- | --- | --- | --- |
| Before starting DB transaction | Unchanged | Unchanged | Return error; do not write cache. |
| Inside transaction before commit | May roll back | Unchanged | Roll back/close transaction; do not emit invalidation as committed. |
| DB commit fails | Not confirmed successful | Unchanged | Return error or driver-defined unknown state; do not assume written. |
| After commit, before invalidation | New data durable | Old entry remains | Write outbox or repair task so invalidation runs again. |
| Invalidation times out though server may have processed it | New DB | Cache state unknown | Idempotent retry or check generation; do not assume timeout means undeleted. |
| Invalidation succeeds, response lost | New DB | Cache deleted | Retry delete safely; next read loads from DB. |
| Cache update succeeds while DB commit hasn't happened | Old DB or rolled back | New cache | Avoid this order if DB is authoritative; if it occurs, invalidate/repair immediately. |
| Process dies after commit | New DB | Cache may be stale | Requires outbox/reconciliation independent of the dead process. |
| Cache restarts after invalidation | New DB | Cache empty or re-warming | Bounded cache population without causing stampede. |

A client-side timeout does not prove the server-side operation failed to execute. For example, a `DEL` command may have reached the cache and executed, while the response was lost. Idempotent invalidations can typically be retried safely, provided retries cause no unintended side effects.

## 5. Race Condition: Reading Old Data and Refilling Cache After Update

Writing the database first and deleting the cache still does not solve all cases. Consider this sequence:

1. Request A reads the cache and gets a miss.
2. Request A reads the database, obtaining version 10.
3. Request B updates the database to version 11 and commits.
4. Request B successfully deletes the cache key.
5. Request A finishes slowly and writes version 10 into the cache.
6. Request C reads the cache and receives version 10 data even though the database is at version 11.

This is a stale repopulation race. The cache was invalidated on time, yet a slow reader wrote stale data back after invalidation.

### 5.1 Version or Generation Checks

Attach monotonically increasing versions to records and cache entries. When writing to cache, accept values only if their version is no lower than the current version or published generation. Request A holding version 10 must not overwrite version 11.

Example entry:

```json
{
  "productId": "P-1042",
  "version": 11,
  "price": 120000,
  "updatedAt": "2026-12-10T03:15:00Z"
}
```

Versions should originate from the authoritative source—such as database row versions, sequences, or generations. Do not use client timestamps as versions if client clocks are untrusted.

### 5.2 Conditional Write / Compare-and-Set

The cache layer can write an entry only if the current generation still matches the generation observed by the reader. If the generation changed, the reader must discard the stale result and re-read or skip writing to cache.

This check must execute atomically at the cache to guarantee compare-and-set. A separate `GET` followed by `SET` still leaves a race window between the two commands.

### 5.3 TTL Is a Secondary Safeguard

TTL limits how long an entry can persist, yet does not stop stale data from appearing within that TTL window. Short TTLs shrink the impact window; they do not replace version checks, durable invalidation, or reconciliation.

## 6. Transactional Outbox to Never Lose Invalidations

### 6.1 The Dual-Write Problem

If an application commits to the database and then calls the cache directly, a gap exists between the two steps. The process can die after commit and before invalidation. In-request retries cannot help once the process has stopped and nothing knows which cache key needs deleting.

Transactional outbox solves dual-write gaps by saving the business change and an invalidation event inside the same database transaction:

1. Update the business record.
2. Insert an outbox event containing entity ID, version, and invalidation type.
3. Commit both inside the same transaction.
4. A worker reads the outbox and sends invalidations to the cache.
5. The worker marks the event processed upon receiving proper acknowledgement.

Diagram:

```text
             DB transaction
          +-------------------+
          | UPDATE product    |
          | INSERT outbox     |
          +-------------------+
                    |
                  COMMIT
                    |
                    v
              Outbox worker
                    |
                    v
             Invalidate cache
                    |
                    v
          Mark event processed
```

If the process stops after commit, the outbox event remains in the database for another worker to handle later. If the cache times out, the worker retries per policy. This provides eventual delivery grounded in durable outbox persistence and continuing workers—not an atomic transaction across database and cache.

### 6.2 Events Must Be Idempotent

An outbox worker may emit the same event multiple times if the cache processed it before the worker marked it complete. Consumers must therefore handle duplicates safely.

Operations generally compatible with idempotency:

- Deleting a cache key multiple times.
- Setting a generation to a specific version if the operation never decreases versions.
- Updating an entry only when the incoming version is newer than the current one.

Avoid events like "decrement counter by one" without an event ID or deduplication; retries could decrement multiple times.

### 6.3 Ordering and Old Events

If two updates to the same entity create versions 11 and 12, the version 12 event may reach the cache before version 11. The older version 11 event must not regress the cache. Consumers should compare versions/generations and ignore older events.

With simple key deletion, deleting by entity is generally idempotent, yet a delayed old event can wipe a newly populated entry. While this normally preserves correctness if the next read fetches the DB, it causes cache churn and extra load. Generations or versioned keys avoid unnecessary deletions/writes.

## 7. Handling Unknown Outcomes and Retries

### 7.1 DB Commit with Unknown Outcome

If connectivity drops during commit, the application may not know whether the database committed. Never automatically write cache assuming success or failure.

Safe workflow:

1. Look up the transaction ID / idempotency key or business key in the primary source.
2. Inspect commit status or audit/transaction logs if available.
3. If commit succeeded, proceed with cache invalidation/update for the saved version.
4. If rollback is confirmed, do not update cache; allow retries per contract.
5. If still unknown, keep a pending/unknown status and reconcile before repeating operations with side effects.

### 7.2 Cache Invalidation Timeouts

Timeouts can occur before the command reaches the cache or after the cache processed it while the response was lost. For key deletion, retrying is usually safe since deleting a nonexistent key preserves nonexistence. However, if updating values or incrementing versions, ensure idempotent semantics.

Track separate metrics for invalidations attempted, succeeded, failed, retried, and the age of unprocessed outbox events. If cache failures persist, open a circuit breaker on the cache while retaining the durable invalidation backlog.

### 7.3 Bounded Retries with Backoff

Continuous retries can add load to a recovering cache or database. Use exponential backoff, jitter, and maximum retry counts or durations. With an outbox, keep events pending for workers to retry asynchronously instead of blocking user requests indefinitely.

When retries exhaust, move events to an alerting/investigation state rather than silently dropping them. Dead-letter or poison-event handling must retain minimal payload, event ID, and failure reason for controlled replay.

## 8. Distinguishing Behavior When Cache and Database Fail

| Scenario | Database | Cache | Expected Behavior |
| --- | --- | --- | --- |
| DB update fails before commit | Unchanged | Unchanged | Return error; do not publish new version or update cache. |
| DB commit succeeds, cache down | New | May be stale | Record outbox; serve per freshness policy; retry invalidation. |
| DB down, cache healthy | Cannot confirm new writes | Holds old data | Do not fake write success; read-only/stale only if business permits. |
| Cache write fails after DB commit | New | Miss or stale | DB stays authoritative; record repair event and do not fail DB transaction if contract committed. |
| Cache update succeeds, DB rolls back | Old | May be new | Avoid this order; if it happens, invalidate or restore entry from DB. |
| DB failover during write | Unknown or new | Likely unchanged | Verify commit via idempotency/transaction ID before retrying and updating cache. |
| Outbox worker stops | New | May be stale | Events remain pending; alert on backlog age and resume once worker recovers. |
| Cache restarts after invalidation | New | Empty | Bounded warm-up; do not reload entire dataset simultaneously. |

When the database is unavailable, cache can continue serving reads if policy allows, but must reflect freshness and avoid using stale data for operations requiring live state. For writes, never return false success if authoritative commit cannot be confirmed.

## 9. Designing Update-Order Tests

### 9.1 Define Invariants Before Injecting Faults

Example for products:

- The database is the authoritative source.
- Cache entries must carry the exact or closest committed version per the consistency contract.
- Never return cached values older than a minimum version required by the request.
- Every update carries a unique transaction ID / idempotency key.
- Invalidation events must eventually be processed or raise explicit alerts when pending too long.

For financial data, permissions, or inventory, invariants must be stricter; stale reads may be prohibited in certain flows.

### 9.2 Fault Points to Test

| Scenario | Fault Injection Point | Result to Verify |
| --- | --- | --- |
| DB rollback | Error inside transaction before commit | Cache contains no uncommitted values. |
| Process crash after commit | Kill process before invalidation command | Outbox event survives and another worker handles it. |
| Cache timeout | Cache unresponsive during invalidation | DB commit is not misreported as failed; invalidation retries. |
| Lost response | Cache runs DEL while client times out | Retries cause no wrong state; metrics reflect uncertain outcome. |
| Stale reader race | Reader fetches old data before update, writes cache after update | Versioning/generations stop old data from overwriting. |
| Outbox duplicate | Worker sends event multiple times | Idempotent consumer; neither regresses versions nor repeats side effects. |
| Out-of-order events | Newer version event arrives before older event | Cache does not regress version; old event ignored or handled safely. |
| DB failover | Connection lost during commit | Transaction verified before retry; no duplicates created. |
| Cache restart | Cache loses all entries | Repopulation bounded without triggering stampedes. |
| DB unavailable | Cannot write primary source | Do not update cache as if write succeeded; read fallback follows policy. |

### 9.3 Testing Procedure

1. Record baseline: DB version, cache version, hit ratio, invalidation lag, outbox backlog, and latency.
2. Create test data with explicit transaction IDs and versions.
3. Run normal updates, verifying DB commit and cache invalidation.
4. Repeat with fault injection at each selected window.
5. Read concurrently from multiple clients to catch stale reads and race conditions.
6. Stop/restart workers or cache per scenario; verify events stay durably saved.
7. Run retries/replays; confirm idempotency and ordering.
8. Run reconciliation comparing DB versions with cache versions or generations.
9. Remove faults and watch invalidation lag, outbox age, cache hits, and source load stabilize.
10. Verify SLIs/SLOs and business invariants before concluding.

Execute fault injection only within authorized environments and scopes. Bound duration, intensity, targets, and stop conditions; never risk losing production data to test a write-order hypothesis.

## 10. Example Implementation: Database Commit with Outbox

Java/Spring example illustrating updating a record and inserting an invalidation event within the same transaction:

```java
@Transactional
public Product updatePrice(String productId, BigDecimal newPrice) {
    Product product = productRepository.findByIdForUpdate(productId)
        .orElseThrow(ProductNotFoundException::new);

    product.setPrice(newPrice);
    product.setVersion(product.getVersion() + 1);
    productRepository.save(product);

    outboxRepository.save(new CacheInvalidationEvent(
        UUID.randomUUID(),
        "PRODUCT",
        productId,
        product.getVersion()
    ));

    return product;
}
```

The transaction commits only when both the product update and outbox event succeed. A worker reads committed events and invalidates the cache:

```java
public void handle(CacheInvalidationEvent event) {
    cacheClient.invalidateProduct(event.productId());
    outboxRepository.markProcessed(event.eventId());
}
```

This abbreviated snippet omits event claiming/leasing, retries, backoff, transaction boundaries around marking processed, and duplicate handling. In production implementations:

- Workers must claim events safely when multiple workers run.
- If cache invalidation succeeds while marking processed fails, the event will redeliver; operations must be idempotent.
- If cache invalidation fails, the event stays pending and retries per policy.
- Events need versions so old events do not regress cache state.
- Bound concurrent event processing to prevent load spikes on the cache.
- Track metrics and alerts for outbox backlog, oldest event age, and retry counts.

## 11. Post-Incident Reconciliation and Repair

Even with an outbox, systems need the ability to detect cache divergence. A reconciliation worker can pull recently modified entities and compare generations/versions between database and cache. Full scans are not always necessary regularly; use the outbox, change logs, or partitions to scope work.

A repair workflow:

1. Fetch entity ID and authoritative version from the database.
2. Read the version/generation in cache if an entry exists.
3. If cache version is lower or unknown, conditionally invalidate or update it.
4. If cache version is higher than database, investigate because the cache may hold uncommitted data or the DB read hit a stale replica.
5. Record repair results and keep an audit trail.
6. Measure time from DB commit to cache convergence.

Do not overwrite cache automatically based solely on timestamps. Use versions or commit sequences with clear semantics. If the database reads from an async replica, reconciliation must account for replica lag so it does not push stale versions back into cache.

## 12. Metrics and Evidence to Monitor

| Group | Metrics / Evidence | Meaning |
| --- | --- | --- |
| Database write | Commit success/failure, transaction latency, rollbacks, unknown outcomes | Shows whether the authoritative source accepted changes. |
| Cache write/invalidation | Attempts, successes, failures, timeouts, retries, evictions | Measures cache update outcomes. |
| Version consistency | DB version, cache version, stale read counts, generation mismatches | Detects outdated data or cache version regressions. |
| Outbox | Pending count, oldest event age, processing rate, retries/DLQ | Measures convergence lag and worker throughput. |
| Read path | Hit/miss, stale hits, source fallbacks, read latency | Evaluates impact on users and primary source. |
| Source protection | DB QPS, CPU, connection pool wait, query latency | Detects invalidation failures or outages overloading DB. |
| Correctness | Missing/duplicate transactions, business invariants, reconciliation results | Confirms data stays accurate despite partial failures. |
| Recovery | Time to cache convergence, queue drain, SLI recovery | Measures time to return to steady state. |

Track by entity class or operation type when useful, avoiding raw keys or high-cardinality IDs as metric labels. Use logs/traces with correlation IDs to inspect specific transactions.

## 13. Example: Updating Order Status During Cache Timeout

Suppose a database stores order status and cache serves the read API. Transitioning an order from `PENDING` to `CONFIRMED` proceeds as follows:

1. Database updates status and increments version from 7 to 8.
2. In the same transaction, the app inserts outbox event `OrderChanged(orderId, version=8)`.
3. Transaction commits successfully.
4. Cache is timing out, so the worker cannot yet invalidate the version 7 entry.
5. Read API may see cached version 7 briefly.
6. Outbox worker retries; once cache recovers, it invalidates the key or updates generation to 8.
7. Subsequent read requests load version 8 from the database.

Between step 4 and step 6, the system must enforce its freshness policy. For an order-tracking page, brief staleness may be tolerable if the UI indicates delayed updates. For confirming shipment or payment, the system must read the authoritative source or require minimum version 8.

Tests must prove:

- Database and outbox commit together.
- Cache timeouts do not falsely fail the database transaction.
- Outbox events survive process crashes.
- Retries create no duplicate events or side effects.
- Cache never regresses to version 7 after receiving version 8.
- Critical requests do not act on stale state to perform irreversible actions.
- Outbox backlogs and stale reads return within limits after cache recovery.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing cache before DB commit | Cache can expose uncommitted data. | For cache-aside, commit DB first then invalidate/update cache. |
| Committing DB then calling cache with no repair | Process crash between steps leaves cache stale indefinitely. | Use transactional outbox or equivalent durable invalidation. |
| Assuming two writes are atomic | One side succeeds while the other fails. | Define transaction boundaries clearly and handle partial failures. |
| Retrying without idempotency | Events or side effects execute multiple times. | Event IDs, idempotent handlers, and deduplication. |
| Relying solely on TTL for staleness | Wrong data can still be served for the entire TTL. | Versioning/generations, invalidation, and reconciliation. |
| Old reader repopulating cache after invalidation | Cache reverts to old data. | Conditional writes, version checks, or generation keys. |
| Outbox worker marking processed before invalidation | Events lost if process stops between steps. | Mark only after processing; accept duplicates and keep handlers idempotent. |
| Not monitoring outbox age | Prolonged invalidation delays go undetected. | Alert on oldest event age and convergence SLOs. |
| Cache restart causing simultaneous warm-up | Database suffers stampede. | Bound concurrency, single-flight, and step-up warm-up. |

## 15. Pre-Acceptance Checklist

- [ ] Identified cache-aside, write-through, or write-behind and the authoritative data source.
- [ ] Order of DB commit and cache update/invalidation is explicitly documented.
- [ ] Partial failures after each step have concrete behaviors and recovery paths.
- [ ] Ambiguous commit outcomes are reconciled using transaction IDs / idempotency keys.
- [ ] Invalidations have finite retries, backoff, and idempotent semantics.
- [ ] Outbox or durable mechanism prevents losing invalidations after process crashes.
- [ ] Events include versions/generations and handle duplicates or out-of-order delivery.
- [ ] Stale reader races are tested with safeguards preventing cache version regressions.
- [ ] TTL is treated as a secondary safeguard rather than replacing consistency mechanisms.
- [ ] Reconciliation exists to detect and repair cache-database divergence.
- [ ] Faults were injected before/after commit, during invalidation, during retries, and on cache recovery.
- [ ] Metrics cover commits, invalidations, outbox lag, stale reads, source load, and convergence time.
- [ ] Business invariants and SLIs/SLOs are verified after system convergence.

## Conclusion

The order of updating cache and database must derive from the authoritative data source and business consistency requirements. With cache-aside, typically commit the database first and then invalidate the cache; a transactional outbox prevents losing invalidation requests when processes stop, while versioning/generations and conditional writes prevent slow readers from writing stale data back. Retries must be idempotent, uncertain states must be reconciled, and reconciliation must measure cache convergence time. Reliability testing must cover every failure window between steps, verify final data, and prove the system recovers within committed limits.
