# Avoiding Throughput Optimizations That Compromise Correctness

When a database faces heavy load, the first throughput fixes people reach for are lowering the isolation level, dropping locks, shortening transactions, adding connections, adding caches, or offloading work asynchronously. Those techniques can boost speed, yet they can also alter the guarantees the business relies on. A system that handles more requests while allowing negative balances, double bookings, lost updates, or falsely completed jobs has not been successfully optimized.

The core rule is to **identify the data invariants and business outcomes that must be protected first**, and only then choose how to lower the cost of maintaining them. Not every operation needs Serializable isolation or exclusive locks; many workloads run fast using atomic updates, constraints, optimistic concurrency, short transactions, proper indexes, and queues. However, whenever you remove one safeguard, another mechanism must provably preserve the exact same invariant.

This lesson focuses on separating safe optimizations from those that weaken correctness, choosing protection levels by data type, and measuring throughput without ignoring data errors, retries, tail latency, or synchronization lag.

## 1. Define the Optimization Goal Properly

Throughput is the number of work units completed per unit of time, such as committed transactions per second or completed orders per minute. Latency is the time one request takes to finish. The two metrics are related yet not synonymous: raising throughput via batching can raise per-request latency; adding connections can increase queued requests inside the database without improving real throughput.

When evaluating a change, never look only at SQL statements per second. Measure at minimum:

- Successfully completed business transactions per unit of time.
- p50, p95, p99 latency and longest wait time.
- Rates of business errors, constraint violations, deadlocks, and serialization failures.
- Retries per original request and retry success rate.
- Lock waits, transaction duration, and active session counts.
- Read-after-write lag when caches or replicas are involved.
- Data invariants after load stops: zero lost updates, zero breached limits, zero duplicate records, and zero invalid states.

For example, dropping locks might jump an application from 500 to 900 requests/second while producing 20 double-booked reservations. An 80% throughput gain cannot compensate for corrupted business data.

### 1.1. Write Invariants Before Optimizing

An invariant is a condition that must always hold for committed data. Write invariants down explicitly before changing isolation, locks, or data structures.

| Domain | Invariant to Preserve |
|---|---|
| Accounts | Balance must never go negative; a funds transfer must be recorded exactly once |
| Inventory | Stock quantity is non-negative; an order never reserves more than available quantity |
| Room booking | Two reservations for the same room must never overlap in time |
| Registration | An email or identifier maps to at most one account |
| Quotas | Total usage across a group never exceeds its quota |
| Shifts | Every shift must have at least one person on call |
| Job queues | A job has at most one valid owner at a time; no job is lost when a worker crashes |

Next, classify whether each invariant spans a single row, multiple rows, a data range, one transaction, or multiple systems. That scope dictates the right safeguard.

## 2. Optimizations That Easily Break Correctness

### 2.1. Lowering Isolation Levels Without Analyzing Anomalies

Dropping from Serializable to Read Committed can cut blocking or serialization failures. However, if the application relies on multiple reads to check a condition and then writes different rows, the weaker level can permit write skew or phantoms.

For example, two doctors A and B are on call for a shift where at least one must remain on call. T1 reads two doctors on call and takes A off; T2 also reads two doctors on call and takes B off. Because both transactions update distinct rows and the isolation level does not detect predicate conflicts, both can commit, leaving zero doctors on call.

Lowering isolation is safe only after proving operations do not depend on anomalies permitted by the weaker level, or after adding constraints, guard rows, or atomic updates to uphold the invariant.

### 2.2. Removing `SELECT FOR UPDATE` While Keeping Read-Modify-Write

An application might drop a locking read to cut lock waits while keeping the old pattern:

```sql
SELECT balance
FROM account
WHERE account_id = 42;

-- Application computes new balance in memory.

UPDATE account
SET balance = :new_balance
WHERE account_id = 42;
```

Two transactions can both read the old balance, both compute, and overwrite each other—causing a lost update.

To reduce locking, convert the arithmetic into an atomic update or use a version column to detect conflicts. Dropping locks without changing the write protocol is an unsafe optimization.

### 2.3. Dropping Constraints Because Inserts Are Slow

Unique constraints, foreign keys, check constraints, and exclusion constraints carry validation overhead, yet they guard data integrity against every caller. Dropping constraints to speed up inserts can turn DBMS-rejected errors into silently committed bad data.

For instance, if an application runs only a `SELECT` check before inserting an email without a unique constraint, two concurrent requests can both see the email absent and both insert. Application-tier checks cannot replace a unique index synchronized against concurrency.

If a constraint is a hotspot, examine indexes, data types, batch sizes, and write models before considering changes. Drop a constraint only when an equivalent safeguard is proven and enforced across every write path.

### 2.4. Using `SKIP LOCKED` for Queries Requiring Complete Data

`SKIP LOCKED` lets queue workers skip rows locked by other workers to grab available work. By design, it returns an incomplete result set relative to the full predicate.

Using it for reconciliation reports, exact counts, invariant checks, or full exports can omit rows currently locked. A tool built for queues does not automatically fit other business queries.

### 2.5. Increasing Connections and Workers Without Bounds

Increasing concurrency helps utilize a database when spare resources remain. Once every worker contends on the same row or index key, more connections only lengthen lock queues and increase context switching, memory pressure, I/O, and retries.

When a database is saturated, admission control and concurrency limits work better than enlarging pool sizes. Base worker counts on measured throughput and contention type, not on CPU count or the maximum connections a driver allows.

## 3. Lost Update Example: High Throughput, Lost Data

Suppose initial balance is 100. T1 adds 10; T2 adds 20. Both read 100 and then write back their computed totals:

```text
T1                                      T2
-----------------------------------     -----------------------------------
SELECT balance -> 100                  SELECT balance -> 100
Compute 100 + 10 = 110                 Compute 100 + 20 = 120
UPDATE balance = 110                   UPDATE balance = 120
COMMIT                                  COMMIT

Final result can be 110 or 120.
One of the two deposits was lost.
```

When the intent is accumulation, let the database perform the addition atomically:

```sql
UPDATE account
SET balance = balance + :amount
WHERE account_id = :account_id;
```

Both updates on the same row are still serialized by the database, yet each addition applies to the latest committed value in write order. The final balance is 130 if both commit.

An atomic update does not enforce every rule automatically. If balance cannot go negative, put that condition inside the statement:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application checks the affected row count. One updated row means the debit succeeded; zero rows means the account is missing or lacks sufficient funds. Do not execute subsequent writes if the update fails.

## 4. Write Skew: Every Row Valid, Global Rule Broken

Single-row atomic updates solve many lost updates, yet are insufficient for multi-row invariants.

Suppose `doctor_on_call` has two rows on call. Each transaction reads `count(*) = 2`, then updates a different row to `on_call = false`. Every individual row remains valid, yet total doctors on call drops to 0.

```sql
SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10
  AND on_call = true;

-- If count > 1, update one doctor to off-call.
```

Two concurrent transactions can both pass the check. Protecting this invariant requires a shared synchronization point or sufficiently strong isolation:

- Maintain `on_call_count` on a guard row and decrement via `UPDATE ... WHERE on_call_count > 1` in the same transaction.
- Lock a representative shift row before counting and updating; every writer must obey the same protocol.
- Use Serializable isolation and retry the entire transaction when the DBMS detects a non-serializable schedule.

Never pick Read Committed solely because it aborts less often if application logic still depends on multi-row counts to make decisions.

## 5. Choosing Safeguards by Invariant Type

Not every operation needs the same isolation level. A narrower safeguard works when it directly enforces the required condition.

| Invariant Type | Common Suitable Mechanism | Example |
|---|---|---|
| Single-row condition | `NOT NULL`, `CHECK` | `quantity >= 0` |
| Cross-row uniqueness | `UNIQUE` / unique index | One email per account |
| Referential integrity | `FOREIGN KEY` | Order must belong to an existing customer |
| Single-row increment/decrement | Atomic conditional `UPDATE` | Deduct stock if sufficient quantity exists |
| Stale-object detection | Version column / optimistic lock | Never overwrite a form modified by someone else |
| Serialize a hot resource | Row lock / guard row | Update a tenant's quota |
| Non-overlapping intervals | Exclusion constraint, range lock, or Serializable | Room booking |
| Complex multi-row predicate | Serializable or explicit guard protocol | At least one doctor on call |
| Distribute jobs to workers | Atomic claim, lease, token | Queue using `SKIP LOCKED` |

Prefer constraints enforced directly by the DBMS whenever a rule maps cleanly to constraint semantics. For aggregate invariants or complex predicates, choose guards, counters, locking, or Serializable isolation based on real access paths and engine isolation behavior.

## 6. Optimizing Safely with Atomic Updates

Atomic updates collapse read-compute-write into a single statement the database executes atomically on the row.

Inventory deduction example:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

Within the same transaction, create the reservation or order item only if the update affected exactly one row:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;

-- If row count != 1: ROLLBACK and return out-of-stock.

INSERT INTO order_item(order_id, product_id, quantity)
VALUES (:order_id, :product_id, :requested);

COMMIT;
```

The conditional update both enforces non-negative stock and shrinks the read-to-write gap. A transaction is still required to keep inventory deduction and order-item insertion atomic.

Never skip the row count check. If the update affects 0 rows and the application still inserts the order item, data corrupts even though the update statement itself was atomic.

### 6.1. Transferring Funds Between Two Accounts

A transfer must debit one account and credit the other within the same transaction. Locking in a consistent ID order reduces deadlocks when two requests transfer in opposite directions.

```sql
BEGIN;

-- Lock/read in ascending account_id order if a locking read is needed.
SELECT account_id, balance
FROM account
WHERE account_id IN (:from_id, :to_id)
ORDER BY account_id
FOR UPDATE;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :from_id
  AND balance >= :amount;

-- Verify exactly one row was updated.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :to_id;

COMMIT;
```

Real implementations must also verify the destination account exists, `:amount` is positive, source and destination differ, and affected row counts match. Roll back the entire transaction if any step fails. Locking-read syntax and lock-ordering behavior vary across DBMSs.

## 7. Optimizing Safely with Optimistic Concurrency

When conflicts are rare, optimistic locking avoids pessimistic locks most of the time. Each row carries a version incremented on update.

```sql
UPDATE document
SET body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :observed_version;
```

If row count is 0, another transaction modified the row after it was read. The application must report a conflict or re-read and recompute per business rules.

Optimistic locking does not eliminate conflicts; it shifts part of the cost from lock waiting to conflict detection and retries. If the same row is updated constantly, retries can cost more than pessimistic locks or per-key queues.

Every write path must increment the version—including native SQL, batch jobs, and stored procedures. If any write path bypasses the version column, the ORM may fail to detect stale objects.

## 8. Use Constraints Instead of Application Pre-Checks

The "SELECT first, INSERT if absent" pattern is prone to race conditions:

```sql
SELECT user_id
FROM app_user
WHERE email = :email;

-- If not found, INSERT.
```

Two transactions can both read an empty result. A `UNIQUE` constraint is the ultimate line of defense:

```sql
CREATE TABLE app_user (
    user_id bigint PRIMARY KEY,
    email   varchar(320) NOT NULL,
    CONSTRAINT uq_app_user_email UNIQUE (email)
);
```

The DBMS serializes competing inserts so only one unique value commits. Applications can use upserts or catch unique violations per business rules, rather than dropping constraints just to avoid concurrency errors.

Constraints protect not only the current application; they also safeguard data when admin scripts, batch imports, other services, or new code write directly to the database.

## 9. Shorten Transactions Without Breaking Atomicity

Long transactions hold locks longer, pin snapshots longer, and occupy connections longer. Shorten them by moving work that does not belong inside the transaction boundary outside:

- Perform pure computations before opening the transaction if inputs do not need transactional protection.
- Build payloads, validate formatting, and call independent read services before the transaction if they trigger no irreversible side effects.
- Inside the transaction, perform only reads/writes needing atomicity, invariant checks, and outbox writes.
- Commit early once durable state is recorded.
- Send emails, make HTTP calls, or publish messages via workers/outbox post-commit.

Never move a step outside the transaction if it belongs to the invariant. For example, never commit inventory deduction first and insert order items in a second transaction if business rules require both changes to succeed or fail together.

### 9.1. Outbox for External Side Effects

When a transaction updates an order and needs to emit an event, write the event to an outbox table in the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'PENDING';

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderConfirmed', :payload);

COMMIT;
```

A worker reads the outbox and publishes the message after commit. Order update and event intent are atomic in the database. Messages may be delivered more than once if the worker loses responses; consumers require idempotency/deduplication.

Never send HTTP requests or emails pre-commit assuming a database rollback can undo them. A database cannot roll back an external system that already accepted a request.

## 10. Optimize Indexes and Execution Plans to Shrink Lock Footprints

A query using a suitable index generally inspects fewer rows, runs faster, and holds locks for less time. This optimization boosts throughput while preserving invariants untouched.

Example:

```sql
SELECT order_id
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PENDING'
ORDER BY created_at, order_id;
```

A well-matched composite index might be:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders(customer_id, status, created_at, order_id);
```

Column order must align with predicates and actual plans. Indexes alone do not make Serializable or locking reads behave identically across DBMSs; they narrow the access path and can narrow the protected lock range.

When tuning, inspect:

- Index seek vs. scan.
- Seek predicates vs. residual predicates.
- Estimated vs. actual row counts.
- Join order and intermediate row counts.
- Actual lock modes and ranges acquired in the DBMS.
- Index maintenance overhead on inserts/updates/deletes.

Never create indexes wholesale without measuring. Indexes consume space and slow writes, and an index with the wrong column order may not help the target predicate.

## 11. Choose Isolation by Invariant, Not by Slogan

No single isolation level is optimal for all operations. Categorize workloads:

| Operation Type | Potentially Suitable Level/Mechanism | Conditions to Verify |
|---|---|---|
| Dashboard reads tolerating slight lag | Snapshot/MVCC read or cache | Staleness acceptable to business |
| Increment/decrement a counter | Atomic update | Update predicate enforces bounds; check row count |
| Updating a form editable by others | Optimistic version | Conflicts surfaced or merged properly |
| Modifying a hot row needing serialization | Pessimistic row lock or atomic statement | Short transactions, timeouts, and lock order |
| Multi-row aggregate checks | Guard/counter or Serializable | Every writer follows protocol; retry full transaction |
| Preventing overlapping intervals | Exclusion/range protection/Serializable | DBMS and indexes truly guard the predicate |
| Claiming independent jobs | Atomic claim with `SKIP LOCKED`, leases | Partial claim results acceptable and at-least-once handled |

Read Committed may be completely sufficient for a single atomic `UPDATE`. Serializable may be necessary for a multi-predicate rule. Pick according to the invariants that must hold and actual DBMS semantics—never raise or lower isolation merely to hit a throughput target.

## 12. Snapshots, Caches, and Replicas: Faster Reads Can Serve Stale Data

Caches and read replicas offload read traffic from the primary, yet can return data that does not yet reflect the latest commits.

Before using caches or replicas, classify read requirements:

- **Eventual consistency acceptable:** product listings, summary dashboards, or analytics that can lag by a few seconds if business permits.
- **Read-your-writes:** users must see their own just-committed writes; route reads to the primary or wait for replica replay up to the commit position.
- **Strong consistency:** balances, limits, or sensitive permissions must read from a source with matching consistency guarantees.

A commit on the primary does not mean asynchronous replicas have already replayed the change. A local cache does not automatically invalidate when another service updates the database. Define explicit freshness contracts, version/event invalidation, and read-your-writes routing.

Never make strong-invariant decisions—such as "is there enough stock?"—from a stale cache and then write to the database without re-verifying via an atomic update or constraint.

## 13. `SKIP LOCKED` Fits Only Work That Can Be Temporarily Skipped

`SKIP LOCKED` lets multiple workers claim distinct rows without waiting on locked ones. It fits queues where jobs are independent and processing later jobs ahead of busy ones is acceptable.

Never use `SKIP LOCKED` for:

- Reports needing every row matching a predicate.
- Exact counts or financial reconciliations.
- Checking "no such row exists" to uphold an invariant.
- Event streams requiring strict global FIFO order.

Queues need leases, tokens, retries, idempotency, and dead-letter handling to recover from worker crashes or failed jobs. If strict per-account ordering is required, partition by account and allow claiming only the head job per partition—never skip earlier rows to process later ones.

## 14. Batching and Chunked Commits: Balancing Throughput Against Atomic Boundaries

Batching cuts round trips and commit overhead, yet grows transaction size, lock hold time, and rollback volume.

For instance, updating 10,000 rows in one transaction saves round trips yet holds locks long and generates large logs. Splitting into 100 batches of 100 rows trims per-step lock hold time, yet changes semantics: if batch 7 fails, the first six batches are already committed.

Before batching, establish what the business requires:

- **Atomic all-or-nothing:** all rows must commit together; you cannot arbitrarily commit batch by batch.
- **Progressive processing:** partial completion is acceptable; requires checkpoints, progress state, and idempotency.
- **Eventually complete:** workers can resume after crashes; requires retries and recovery mechanisms.

When batching, persist checkpoints or stable keyset cursors, update batch state inside the same transaction, and ensure reruns create no duplicate effects. Avoid `OFFSET` over continuously changing datasets if it could skip or duplicate rows.

## 15. Retries Are Bounded Recovery, Not Error Hiding

Deadlock victims and serialization failures usually require rolling back and retrying the entire transaction. However, infinite or immediate retries can trigger retry storms.

A baseline policy:

```text
for attempt in 1..MAX_ATTEMPTS:
    try:
        BEGIN
        read fresh state
        check invariants
        apply changes
        COMMIT
        return success
    catch retryable_concurrency_error:
        ROLLBACK
        if attempt == MAX_ATTEMPTS:
            return retry_exhausted
        delay = random(0, min(MAX_DELAY, BASE_DELAY * 2^(attempt - 1)))
        wait outside transaction
```

Retry only errors explicitly classified as recoverable. Never retry business rejections like insufficient funds, out of stock, or non-transient unique violations. Enforce deadlines, retry budgets, and jitter. Never sleep inside a transaction or hold a connection during backoff.

If commit succeeded yet the response was lost, the outcome is ambiguous. Use an idempotency key to look up the operation before resending; never assume a connection error means the transaction did not commit.

## 16. Measuring Trade-Offs Under Controlled Concurrent Load

Before/after optimization comparisons must use identical data, workloads, settings, and durations. Scaling threads without controlling key distribution yields results unrepresentative of production.

A benchmark plan should cover:

1. **Contention-free workload:** transactions updating distinct rows to establish baseline throughput.
2. **Low-contention workload:** requests occasionally hitting shared keys to observe early contention behavior.
3. **Hot-key workload:** most requests touching one account/row to measure serialization limits.
4. **Range/predicate workload:** inserts/updates falling inside ranges other transactions read or lock.
5. **Burst and steady state:** test both sudden spikes and sustained load.
6. **Failure injection:** trigger deadlocks, timeouts, worker crashes, or dropped connections to verify retries and recovery.

For each scenario, record successful committed throughput, p95/p99 latency, lock waits, abort/retry rates, connection pool waits, and invariant verification results.

### 16.1. Do Not Benchmark Only the Happy Path

An optimization might speed up successful transactions while causing conflict errors to soar. If a benchmark counts only HTTP 200 responses or executed statements, it can double-count retried or duplicated attempts.

Count unique business outcomes: one created order, one recorded payment, one valid reservation, or one completed job. Separate original requests from retry attempts.

## 17. Testing Correctness with Two or More Concurrent Transactions

Sequential unit tests cannot catch lost updates, write skew, or phantoms. Test using multiple independent connections coordinated via barriers/latches.

### 17.1. Testing Lost Updates

1. T1 and T2 both read the same initial value.
2. Both compute from that value.
3. Let T1 write and commit.
4. Let T2 write afterward.
5. Verify atomic updates or version checks preserve both changes or reject one conflict for application handling.

### 17.2. Testing Write Skew

1. T1 and T2 both count rows matching a predicate.
2. Both transactions update different rows.
3. Let both attempt to commit.
4. Verify guards, counters, or Serializable isolation preserve the invariant.

### 17.3. Testing Phantoms

1. T1 reads a range or confirms no matching row exists.
2. T2 inserts or updates a row so it matches the predicate.
3. Let T1 re-read or commit.
4. Verify constraints, range protection, or Serializable isolation uphold the rule.

### 17.4. Testing Retries and Idempotency

1. Force a transaction failure via deadlock or serialization conflict.
2. Verify the old transaction rolls back.
3. Retry the full unit of work with fresh data.
4. Simulate a lost response after commit.
5. Resubmit with the same idempotency key.
6. Verify only one business effect is recorded.

After each test, query the database to verify final invariants. Never consider a test passed merely because no exception was thrown.

## 18. Optimizing per DBMS While Preserving Semantics

Engines use different internals, so no single SQL pattern or lock hint behaves identically across all DBMSs.

| DBMS | Common Mechanisms | What to Preserve When Optimizing |
|---|---|---|
| PostgreSQL | MVCC, row locks, SSI under Serializable, `SKIP LOCKED`, exclusion constraints | SIREAD/SSI is not a gap lock blocking inserts; retry SQLSTATE `40001`/`40P01` on full transactions |
| MySQL InnoDB | MVCC, record/gap/next-key locks, locking reads, unique/FK | Lock footprint depends on indexes and isolation; `READ COMMITTED` and `REPEATABLE READ` differ |
| SQL Server | Locking, row versioning/RCSI, Snapshot Isolation, key-range locks | Check RCSI, snapshot settings, lock escalation, and hint semantics like `READPAST` |
| Oracle | Consistent reads via undo, row locks, Serializable | Handle `ORA-08177`, row locks, and implicit DDL commits per Oracle rules |

When porting or tuning on an engine, inspect version, settings, execution plans, and lock diagnostics. Similar isolation level or lock hint names do not guarantee identical outcomes.

## 19. Example: Optimizing Bookings Without Allowing Double Bookings

A weak implementation looks like:

```sql
BEGIN;

SELECT count(*)
FROM reservation
WHERE room_id = :room_id
  AND starts_at < :requested_end
  AND ends_at > :requested_start;

-- If count = 0, INSERT.

COMMIT;
```

If multiple transactions concurrently observe `count = 0`, they can all insert overlapping intervals. Boosting throughput by dropping locks or lowering isolation makes this bug even easier to hit.

In PostgreSQL, an exclusion constraint directly expresses the invariant:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE reservation (
    reservation_id bigint PRIMARY KEY,
    room_id        bigint NOT NULL,
    starts_at      timestamptz NOT NULL,
    ends_at        timestamptz NOT NULL,
    CONSTRAINT ck_reservation_time CHECK (ends_at > starts_at),
    CONSTRAINT ex_room_no_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
);
```

Once the constraint enforces non-overlap, the application no longer relies solely on `SELECT count(*)` to decide. Transactions stay short, and exclusion violations map cleanly to a "time slot already booked" outcome. On other DBMSs, choose key-range locks, guard rows, or Serializable isolation matching engine semantics.

## 20. Warning Signs That Optimization Weakened Correctness

After rolling out a performance change, watch for these signals:

- Duplicate rows or unexpected disappearances of unique violations after dropping unique constraints.
- Summary counters drifting out of sync with detail records.
- Inventory or balances breaching limits even though all requests report success.
- One transaction overwriting committed changes from another.
- Jobs processed twice or marked `DONE` when external side effects never finished.
- Report totals shifting depending on which worker currently holds locks.
- Read-after-write occasionally returning stale data from caches or replicas.
- Throughput climbing while retries, aborts, or tail latency spike rapidly.
- Data-corruption errors appearing only under heavy load and never in sequential unit tests.

Correlate these signs against transaction timelines, execution plans, lock graphs, and configuration history. Never bump timeouts or retries merely to mask symptoms.

## 21. Decision Checklist Before Applying an Optimization

For every proposed performance change, answer in sequence:

1. **Where is the current bottleneck?** CPU, I/O, lock waits, connection pool, network, hot rows, or a retry storm?
2. **Which invariant is involved?** State explicitly what must always hold post-commit.
3. **How does the current transaction protect that invariant?** Constraints, row/range locks, versions, Serializable, or application protocol?
4. **Which semantics does the optimization change?** Isolation, visibility, lock footprint, transaction boundaries, cache freshness, or delivery guarantees?
5. **What replaces the old safeguard?** Atomic updates, unique/exclusion constraints, guard rows, tokens, outboxes, or version checks?
6. **Can any write path bypass the new mechanism?** Check batches, admin scripts, workers, other services, and native SQL.
7. **Do concurrency tests prove it holds?** Reproduce lost updates, write skew, phantoms, duplicate requests, or worker crashes as relevant.
8. **Does the benchmark measure business outcomes or raw technical counts?** Count valid commits, not mere attempts.
9. **Can the change be rolled back?** Prepare observability and reconciliation if a canary detects drift.

If you cannot name which invariant is being protected, do not remove locks or constraints simply to shave wait time.

## 22. Key Takeaways

- Throughput is meaningful only while committed results continue satisfying business invariants.
- Weakening isolation, dropping locks, or removing constraints can introduce lost updates, write skew, phantoms, duplicates, or corrupted state.
- Atomic conditional updates often eliminate read-modify-write while protecting single-row conditions; always check affected row counts.
- Optimistic locking trades part of wait cost for conflict detection; every write path must increment versions.
- Dedicated constraints like UNIQUE, FOREIGN KEY, CHECK, and exclusion constraints protect data inside the database across all callers.
- Multi-row invariants need guard rows/counters, range protection, or Serializable isolation; counting before writing does not protect concurrency by itself.
- Shorten transactions by moving non-database work post-commit while keeping changes needing atomicity in the same transaction.
- Proper indexes shrink scans and lock hold times; verify actual execution plans and lock footprints.
- Caches, replicas, and async processing are safe only when consistency lag is business-approved and read-your-writes is handled where needed.
- `SKIP LOCKED` fits worker queues that can skip busy rows, not reports needing complete results or strict FIFO.
- Small batches shorten per-step lock duration while giving up all-or-nothing atomicity; use checkpoints and idempotency when splitting transactions.
- Retries need error classification, attempt caps, backoff/jitter, and full transaction re-execution.
- Benchmarks must measure valid commits, tail latency, lock waits, retries, and post-load invariants under concurrent load.

True throughput optimization lowers the cost of reaching the exact same business outcome, or alters consistency contracts intentionally with explicit stakeholder approval. If an optimization strips away invariant protection, higher throughput merely hides bugs until data or customers suffer the fallout. Treat correctness as an upfront requirement, then measure and optimize execution mechanics around it.
