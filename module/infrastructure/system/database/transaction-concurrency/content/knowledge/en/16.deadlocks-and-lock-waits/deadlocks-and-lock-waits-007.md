# Splitting Processing Batches and Shortening Lock-Hold Regions

The more locks a transaction holds and the longer it holds them, the more opportunities there are to conflict with other transactions. A batch processing tens of thousands of records inside a single transaction can increase wait times, deadlocks, recovery log volume, and rollback scope. Splitting work into smaller batches with short transactions and clear boundaries usually helps the system sustain better concurrency.

However, splitting batches is not merely adding `LIMIT` to a query. Each commit creates a new consistency boundary: data can change between batches, part of the work may already be committed when a later batch fails, and multiple workers may compete for the same record. Good design balances batch size, lock hold time, commit overhead, business atomicity, and failure resumability.

## 1. Why Do Large Batches Increase Lock Waits?

Suppose an end-of-day job needs to update the status of 50,000 orders. If all work sits inside one transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'ARCHIVED'
WHERE created_at < :cutoff
  AND status = 'COMPLETED';

-- Many additional processing and validation steps.

COMMIT;
```

The database engine may have to lock a large number of rows, index entries, or related resources throughout the transaction. Requests needing to read or update the same data may have to wait. If the transaction also runs aggregate queries, writes audit rows, executes application logic, or waits on an external service before commit, lock hold duration grows even further.

Large batches also increase several other costs:

- Transaction logs or undo/redo must retain more changes.
- Rollback after a failure can take a long time.
- Deadlocks can involve more resources.
- One slow transaction can block many normal requests.
- A single retry may have to redo a huge amount of work.
- Lock escalation or wide-range locking can occur depending on the database engine.

Splitting into smaller transactions reduces how many resources are typically held simultaneously and allows locks to be released earlier after each commit. Actual benefits depend on queries, indexes, isolation levels, and the database engine's locking mechanism.

## 2. Transaction Boundaries Determine What Commits Together

A transaction should encompass the unit of work that must succeed or fail together. If each order can be archived independently, groups of orders can be processed in separate transactions. If a business rule requires all 50,000 orders to change together or none at all, splitting into multiple transactions changes those semantics.

Before batching, determine:

- Which data unit can commit independently?
- Which changes must succeed together to preserve invariants?
- If batch 4 fails after the first three batches committed, can the system tolerate partial state?
- Can work resume from a checkpoint after a process restart?
- Can data be modified by users or other workers between batches?

For example, updating each order's status may be independent, yet recording the count of processed orders and per-order audit details needs to stay in the same transaction as that order's update. In that case, each batch can commit multiple orders, as long as each order and its dependent records are updated atomically.

If the business requires a globally consistent result, a different design may be needed—such as staging tables, data versioning, a switch flag at the end, or an atomic publish step. Never silently convert a global transaction into partial commits without examining business semantics.

## 3. Choosing Batch Size

Batch size is the number of work units processed in one transaction or one fetch. There is no single optimal number for every system.

| Small Batches | Large Batches |
|---|---|
| Fewer rows locked simultaneously. | Reduces commit count and round trips. |
| Transactions are usually shorter; rollbacks are lighter. | Can achieve higher throughput when per-transaction fixed overhead is high. |
| Increases commit count and may raise overhead. | Holds locks longer and expands conflict scope. |
| Easy to checkpoint and retry a small subset. | A single failure may require redoing a lot of work. |
| May be inefficient if each batch is too small. | Can increase log volume, memory usage, rollback time, and lock escalation risk. |

Start with a moderate size and measure on a representative workload. Scale up or down based on:

- Average and p95/p99 batch duration.
- Rows read, updated, and locked per transaction.
- Lock wait duration and deadlock rate.
- Commit throughput and transaction log pressure.
- Retry, timeout, and partial-failure rates.
- Latency of interactive requests sharing the same database.

Do not optimize solely for records per second. A batch that achieves high throughput while causing user requests to wait or triggering frequent deadlocks is still a poor choice.

## 4. Selecting Records in a Stable Order

A batch must clearly define which records belong to it. Without a stable order, runs may process duplicates, miss records, or repeat many rows.

A query using `OFFSET` looks simple:

```sql
SELECT order_id
FROM orders
WHERE status = 'COMPLETED'
ORDER BY order_id
OFFSET :offset ROWS
FETCH NEXT :batch_size ROWS ONLY;
```

However, when rows are updated or deleted between batches, offset positions can shift. For example, the first batch takes 100 rows and changes their status so they no longer match the condition. If the next batch uses `OFFSET 100` on the newly shortened result set, it can skip the next 100 rows.

For large datasets with a stable identifier key, keyset pagination is usually better suited:

```sql
SELECT order_id
FROM orders
WHERE status = 'COMPLETED'
  AND order_id > :last_order_id
ORDER BY order_id
FETCH FIRST :batch_size ROWS ONLY;
```

After processing a batch successfully, save `last_order_id` as the checkpoint. The next run starts after that last ID. An index matching the filter predicate and sort key is needed, such as a composite index on `(status, order_id)` if query plans and workload show it fits.

Keyset pagination avoids the cost of skipping many rows at large offsets and is less prone to position shifting. Still, it does not automatically solve all data mutations:

- If a row with an ID smaller than the checkpoint transitions into an eligible state after the cursor has passed it, the current batch run can miss that row.
- If filter criteria change during execution, the dataset is no longer fixed.
- If multiple workers run concurrently, a simple global checkpoint may not represent each worker's progress.

Define the workset at a point in time, use queue states, snapshots, or an intentional rescan rule. Do not treat `last_id` as proof that every eligible record was processed if eligibility can change dynamically.

## 5. Shortening the Window from Lock Acquisition to Commit

Lock hold duration depends not only on row count. It also depends on everything happening after the transaction acquires locks and before commit.

A long transaction often looks like:

```text
BEGIN
  read and lock rows
  compute in application
  call HTTP service
  wait for response
  write multiple tables
  write logs/audit
COMMIT
```

If the HTTP service takes several seconds, locks may remain held throughout that entire duration. A database transaction should not hold locks while waiting on users, networks, files, or an independent service if the steps can be safely separated.

A usually better structure:

```text
Read required data
Compute or call external services before holding locks

BEGIN
  acquire required locks
  re-verify conditions and version
  write small, necessary changes
COMMIT

Emit side effects post-commit via a safely retryable mechanism
```

The critical requirement is that data can change between the read step and the write step. Therefore, upon entering the final transaction, re-verify conditions via version checks, conditional update statements, or appropriate locks. Never use stale read results to write without verification.

## 6. Using Set-Based Updates Instead of Row-by-Row Loops

When the same transformation applies to many rows, a single set-based statement is usually more efficient than the application loading each row and issuing many individual `UPDATE` statements.

For example, marking a group of expired records:

```sql
UPDATE reservation
SET status = 'EXPIRED'
WHERE status = 'ACTIVE'
  AND expires_at < :now;
```

The advantage is fewer round trips and letting the optimizer choose a suitable plan. However, a huge statement can still update hundreds of thousands of records in one transaction and hold locks for a long time. Set-based does not automatically mean small-batch.

You can combine keyset conditions or a pre-selected ID set to bound each update:

```sql
UPDATE reservation
SET status = 'EXPIRED'
WHERE reservation_id IN (
    SELECT reservation_id
    FROM reservation
    WHERE status = 'ACTIVE'
      AND expires_at < :now
      AND reservation_id > :last_id
    ORDER BY reservation_id
    FETCH FIRST :batch_size ROWS ONLY
);
```

This is a conceptual example; row-limiting syntax inside subqueries and locking behavior vary by database engine. Ensure the selected ID set and the update statement execute with appropriate semantics under concurrent transactions.

## 7. Batching While Protecting Data Across Multiple Workers

With multiple workers, merely running `SELECT` to fetch a group of IDs and committing before processing can let multiple workers pick the same records. An explicit work-claiming mechanism is required.

A common pattern uses queue states:

```text
PENDING -> PROCESSING -> DONE
                  \-> RETRY/FAILED
```

A worker fetches a batch of `PENDING` records, marks them as owned by that worker, and commits quickly. Long-running processing takes place outside the lock-holding transaction. Upon completion, the worker opens a short transaction to persist results and transition the status to `DONE`.

On database engines supporting `SKIP LOCKED`, you can use a pattern like:

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
FETCH FIRST :batch_size ROWS ONLY
FOR UPDATE SKIP LOCKED;

UPDATE job_queue
SET status = 'PROCESSING',
    claimed_by = :worker_id,
    claimed_at = :now,
    lease_until = :lease_until
WHERE job_id IN (:selected_job_ids);

COMMIT;
```

Syntax order of `FETCH` and `FOR UPDATE` varies by product; some engines use `LIMIT`, some use `TOP` or other syntax, and not every engine supports `SKIP LOCKED`. This is an illustrative template that must be adapted to your database engine's documentation.

`SKIP LOCKED` lets a worker skip rows currently locked by another worker to pick up other work. It is useful for queues, but unsuitable when business logic requires every read to see a complete or strictly ordered result set. Skipped rows can be picked up in a subsequent cycle.

## 8. Leases, Worker Crashes, and Reclaiming Work

If a worker marks a record `PROCESSING` and crashes abruptly, the record could stay stuck forever without a reclamation mechanism. A lease sets an expiration time on processing ownership:

- `claimed_by` indicates which worker owns the claim.
- `lease_until` indicates when the claim expires.
- The worker renews the lease when needed if the job is still running.
- Another worker can reclaim the job once the lease expires, following synchronization rules.

Upon finishing, the worker may persist the result only if the claim still belongs to it. A claim token or version can prevent an old worker from overwriting results after its lease expired and another worker reclaimed the job.

Completion condition example:

```sql
UPDATE job_queue
SET status = 'DONE',
    completed_at = :now
WHERE job_id = :job_id
  AND status = 'PROCESSING'
  AND claimed_by = :worker_id
  AND claim_token = :claim_token;
```

If affected row count is 0, the worker no longer owns the active claim and must not overwrite the other worker's result. The claim token should change on every reclaim to avoid ABA issues when status returns to `PROCESSING`.

## 9. Retries, Idempotency, and Checkpoints

Batching means earlier batches may already have committed before a subsequent batch fails. The system must know which batches completed and how to re-run safely.

Key principles:

- Persist the checkpoint in the same transaction as the batch result if the checkpoint represents committed progress.
- Enforce unique keys or idempotency keys for tasks that may be re-dispatched.
- Design write operations so re-running does not duplicate outcomes.
- Distinguish transient retryable errors from business errors that cannot self-heal.
- Limit retry counts and use backoff so multiple workers do not retry in lockstep bursts.
- Track counts of succeeded, failed, and pending records.

For example, if each order must generate one invoice, placing a unique constraint on `invoice.order_id` prevents creating two invoices for the same order. When a batch re-runs, the operation can check whether the invoice already exists and proceed according to business rules.

Never persist a checkpoint before results commit. If the checkpoint advances ahead of data, the process may skip work that did not actually finish. If data committed but the checkpoint was not updated, work may re-run; hence idempotency remains essential.

## 10. External Side Effects and the Transactional Outbox

A batch may update the database and then send emails, call payment APIs, or publish messages. If side effects execute while the transaction is open, locks may be held across network waits. If sent before commit and the transaction rolls back, external systems received an event with no corresponding database state. If committed first and the process crashes before sending, the event can be lost.

A transactional outbox solves this by writing business data and the event-dispatch request in the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'SHIPPED'
WHERE order_id = :order_id
  AND status = 'READY';

INSERT INTO outbox (event_id, event_type, aggregate_id, payload, status)
VALUES (:event_id, 'ORDER_SHIPPED', :order_id, :payload, 'PENDING');

COMMIT;
```

Another worker reads the outbox in batches, delivers events, and marks them sent. The delivery worker must support retries and consumers must be idempotent because messages can be delivered more than once. The business transaction does not hold locks while waiting on external services.

## 11. Things You Should Not Arbitrarily Split

Batching narrows the scope of a single transaction, but it is not always appropriate:

- If an invariant requires multiple rows to change atomically, keep them in the same transaction or redesign the invariant.
- If a report requires a consistent snapshot across the entire dataset, batches run at different timestamps can produce inconsistent aggregate results.
- If users must see a global change appear all at once, staging followed by publishing via a version-switch operation may be required.
- If a later batch depends strictly on the exact result of an earlier batch, persist progress state and enforce ordering.
- If rows are skipped due to lock contention, ensure a follow-up scan guarantees they are not left behind.

One approach for reports is capturing the ID list or a watermark at start time, then processing batches over the fixed set. Yet an ID snapshot does not freeze each row's contents; if contents change during processing, use versioning, suitable snapshot isolation, or copy the needed data.

## 12. Reducing Deadlocks Across Multi-Batch Processing

Smaller batches generally reduce simultaneous locks, but they do not eliminate deadlocks. Two workers can still lock rows within a batch in different orders or contend on implicit locks via indexes, FKs, triggers, and related tables.

Helpful measures:

1. Sort IDs in a global order before updating.
2. Maintain the same table access order across all workers.
3. Add suitable indexes to avoid scanning and locking too many rows.
4. Never hold locks during heavy computation or external I/O.
5. Split large batches into short transactions while preserving atomic business units.
6. When a deadlock occurs, roll back and retry the entire aborted batch or unit of work.
7. Use jitter/backoff so workers do not immediately collide again at the same instant.

If a batch contains multiple IDs, sorting the list before locking helps the application maintain consistent order. However, `ORDER BY` in a query is not a guarantee of physical lock ordering on every database engine. Verify via documentation, lock metadata, and deadlock graphs.

## 13. Designing a Batch-Processing Worker End to End

A typical workflow for a job queue:

```text
1. Claim batch
   BEGIN
     select a group of PENDING rows in a stable order
     lock/claim rows, assign worker and lease
   COMMIT

2. Process outside the claim transaction
   process each job
   do not hold queue locks while calling external services

3. Persist result
   BEGIN
     verify claim_token still belongs to worker
     write result and DONE status
     write outbox if an event must be emitted
   COMMIT

4. Advance checkpoint / report metrics
   record processed and error counts
   continue claiming next batch
```

If processing a job updates multiple tables, changes in step 3 must share one transaction. If a job hits a transient failure, transition it to `RETRY` or let the lease expire under a bounded policy; never keep a transaction open waiting to retry.

## 14. Monitoring and Tuning Batch Size

Do not pick a batch size once and forget it. Workloads shift with data volume, indexes, worker count, and interactive traffic.

Monitor these metrics:

| Metric | What to Observe |
|---|---|
| Batch duration | p50/p95/p99 duration of a single batch. |
| Rows affected | Number of rows read, claimed, updated, and deleted. |
| Lock wait | Duration and frequency of lock waits. |
| Deadlock | Frequency, resources, and transaction pairs causing deadlocks. |
| Commit rate | Transactions committed per second and log overhead. |
| Retry rate | Share of batches or jobs needing re-execution. |
| Queue age | How long jobs wait before being processed. |
| Interactive latency | Impact on user requests sharing the same database. |

If batch duration is long and lock waits rise, try shrinking batch size or shortening in-transaction processing. If batches are too short and commit overhead dominates runtime, gradually increase batch size. Change one variable at a time and measure under representative load to see actual impact.

## 15. Pre-Batching Checklist

- [ ] Identified the business unit that can commit independently.
- [ ] Understood partial state if earlier batches commit while a later batch fails.
- [ ] Chosen batch size balancing lock hold time, throughput, and commit overhead.
- [ ] Used a stable record selection order and appropriate checkpointing.
- [ ] Avoided `OFFSET` on mutating result sets where rows could be skipped.
- [ ] Added a claim mechanism when multiple workers process the same queue.
- [ ] Added leases/tokens to reclaim work if a worker dies or loses ownership.
- [ ] Verified versions or write conditions before saving results derived from older reads.
- [ ] Designed retries, idempotency, and checkpoints consistent with commit boundaries.
- [ ] Separated external I/O from lock-holding transactions.
- [ ] Kept updates requiring atomicity within the same transaction.
- [ ] Monitored lock waits, deadlocks, batch duration, retries, and user-facing latency.

Splitting batches bounds how many resources are held simultaneously and allows locks to be released earlier. Effectiveness is only achieved when each batch has clean business boundaries, stable record selection, short transactions, and safe retry recovery. Tune batch sizes using operational metrics while safeguarding invariants and consistency across commits.
