# SKIP LOCKED, Fairness, and the Risk of Job Starvation

In a database-backed job queue, multiple workers often scan for ready rows to process at the same time. `SKIP LOCKED` allows a worker to skip rows currently locked by another transaction and pick up other immediately lockable rows. This reduces worker wait time and increases throughput when the queue contains many independent jobs.

In return, `SKIP LOCKED` does not guarantee that every job is processed strictly in arrival order or strict global priority order. An old row can be skipped across many polling cycles; a lower-priority row can be processed earlier; one tenant group can capture more workers than another. Without additional scheduling policies, a queue can achieve high throughput while still lacking fairness.

To understand that limitation, separate two concerns: **locking rows to prevent multiple workers from claiming the same job**, and **scheduling to decide which job or job group should be served first**. `SKIP LOCKED` assists with the first. It does not build a fairness policy for the second.

## 1. How SKIP LOCKED Distributes Work

Suppose the `job_queue` table contains jobs in the `READY` state. Worker A locks the first row to claim it. While A still holds the lock, Worker B runs a claim query with `SKIP LOCKED`; B skips the row locked by A and moves on to the next row.

```text
Queue in priority order:

job 101  priority 100  [locked by Worker A]
job 102  priority  80  [lockable]
job 103  priority  60  [lockable]

Worker A: locks and claims job 101
Worker B: skips job 101, claims job 102
Worker C: skips locked rows, can claim job 103
```

Worker B does not need to wait for A to finish job 101. This is useful when jobs are independent and the goal is to keep workers busy rather than queuing behind the same row.

In PostgreSQL, a locking read can be written as:

```sql
SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY priority DESC, created_at, job_id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

`FOR UPDATE` locks the selected rows. `SKIP LOCKED` causes the query to skip row-lock conflicts instead of waiting. The `ORDER BY` clause orders the rows the query can fetch; it does not force a worker to wait on a locked high-priority row.

### 1.1. Claiming Must Be Tied to a Status Update

Selecting a row, locking it, and transitioning its status must occur within the same transaction or an atomic statement. If the application only reads `job_id`, commits or ends the transaction, and then updates the status in a separate step, another worker can claim the same job.

A PostgreSQL pattern using a CTE and `UPDATE ... RETURNING`:

```sql
WITH candidate AS (
    SELECT job_id
    FROM job_queue
    WHERE queue_name = :queue_name
      AND status = 'READY'
      AND available_at <= clock_timestamp()
    ORDER BY priority DESC, created_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'RUNNING',
    claimed_by = :worker_id,
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + interval '2 minutes',
    lease_token = :lease_token,
    attempts = attempts + 1
FROM candidate AS c
WHERE j.job_id = c.job_id
RETURNING j.job_id, j.payload, j.lease_token, j.lease_until;
```

The worker commits immediately after a successful claim:

```sql
BEGIN;

-- Run the CTE UPDATE statement above.

COMMIT;
```

If `RETURNING` yields no rows, the current claim attempt found no lockable eligible job. That does not prove the queue is empty: matching rows may be locked by other workers or have not yet reached `available_at`.

### 1.2. Database Locks and Job Ownership Are Two Different Things

A row lock exists only for the lifetime of the transaction holding it. When the claim transaction commits, the row lock is released. The `RUNNING` status, lease, and new token represent the processing ownership held by the worker after commit.

Therefore, a claim-then-process queue typically has two phases:

1. A short transaction locks the row, transitions `READY` to `RUNNING`, records worker/token/lease, and commits.
2. The worker processes outside the transaction; upon completion, it opens another transaction to write `DONE` if it still holds the matching lease.

Do not hold a transaction and row lock open throughout a long task merely to prevent other workers from grabbing the row. If a worker hangs while its connection stays open, other workers will keep skipping that row. A time-bounded lease enables job recovery once the old claim expires.

## 2. SKIP LOCKED Does Not Guarantee Strict FIFO

FIFO (First In, First Out) means earlier-arriving jobs are processed before later ones. `SKIP LOCKED` intentionally lets a worker bypass the head row if it is locked. Consequently, it cannot simultaneously guarantee strict global FIFO across the queue.

Example:

```text
Creation order:
  job 101  created at 09:00  [Worker A holds lock]
  job 102  created at 09:01  [claimable]
  job 103  created at 09:02  [claimable]

Worker B uses SKIP LOCKED:
  skips job 101
  claims job 102

Worker C uses SKIP LOCKED:
  can claim job 103
```

Jobs 102 and 103 can finish before job 101 even though they arrived later. This is a deliberate trade-off: the system prioritizes worker utilization over waiting on the first row.

### 2.1. ORDER BY Only Orders Available Candidates

The query:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at, job_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
```

prefers older rows among those lockable during that query execution. If an older row is locked, the worker can pick up newer rows. `ORDER BY` does not turn `SKIP LOCKED` into a global FIFO queue.

If business logic strictly requires jobs to complete in exact order, sorting at claim time is not enough. You need a sequential dispatcher, head-of-queue locking, or partitioning by an ordering key. Those approaches can reduce throughput and create hot spots, so use them only when ordering is a genuine requirement.

### 2.2. Large Batches Can Skew Worker Opportunity

A worker claiming 100 rows per poll can hoard a large chunk of work while another worker gets only a few rows. If processing times vary unevenly, one worker can become overloaded while others sit idle.

Smaller batches generally increase coordination frequency but distribute work more flexibly. Larger batches reduce round-trips and can improve efficiency for short, uniform jobs. Measure processing times and load skew before choosing a batch size.

## 3. Fairness Has Multiple Dimensions

When calling a queue fair, specify fair among whom and over which resources. There are at least three distinct dimensions:

- **Fairness among job rows:** do old or low-priority jobs get a chance to run, or are they repeatedly bypassed?
- **Fairness among groups/tenants:** does one tenant monopolize workers or database resources and force other tenants to wait?
- **Fairness among workers:** does one worker claim large batches and hold most of the work while other workers sit empty-handed?

`SKIP LOCKED` only governs behavior when a row is locked. It does not automatically ensure fairness across all three dimensions. Application-layer scheduling policies must decide ordering, quotas, weights, and concurrency limits.

### 3.1. Lock Manager Fairness Differs from Queue Fairness

A lock manager governs the order in which locks are granted on a resource. A queue scheduler governs which job is selected for processing. A lock manager might prevent lock-request starvation, yet a job can still starve because workers continually skip over it with `SKIP LOCKED`.

Conversely, a scheduler might pick an older job first, yet the claim transaction still waits on a row lock or table lock. When troubleshooting, distinguish between a job waiting to be chosen by the scheduler and a transaction waiting on a database lock.

## 4. Starvation Risk: A Job Bypassed for Too Long

Starvation happens when a job repeatedly fails to make progress while other jobs keep advancing. With `SKIP LOCKED`, a job can be bypassed because:

- Another worker holds a lock or lease on it.
- The owning worker runs too slowly, renews the lease repeatedly, or hangs.
- Low-priority jobs are continually overtaken by newly arriving high-priority jobs.
- Jobs for a low-traffic tenant lose workers to a high-traffic tenant.
- The job repeatedly expires its lease, gets reclaimed, and fails.
- The job is a "poison message" that fails on every execution, causing endless retries without completion.

Overall queue throughput can stay high while an old job makes zero progress. Therefore, measuring jobs completed per second alone is insufficient to conclude a system is fair.

### 4.1. High-Priority Rows Can Starve Low-Priority Rows

Suppose workers always sort by `priority DESC`. If high-priority jobs keep arriving, low-priority jobs may never make it into the claimed set.

```text
09:00  job L (priority 1) created
09:01  job H1 (priority 10) created and claimed
09:02  job H2 (priority 10) created and claimed
09:03  job H3 (priority 10) created and claimed
09:04  job H4 (priority 10) created and claimed
...    job L keeps waiting
```

This is priority-induced starvation. Where business rules allow, you can gradually raise a job's priority with wait time, reserve a slice of capacity for older jobs, or split queues by priority tier.

### 4.2. Long-Locked Rows Can Be Skipped Repeatedly

If Worker A claims job 101 but keeps its transaction open during a long task, other workers will skip job 101. If A never finishes the transaction because it hung or stalled on an external service, the job can remain stuck even as other workers keep completing newer jobs.

The remedy is claiming in a short transaction and committing, using bounded leases, sending heartbeats to renew when appropriate, and reclaiming expired-lease jobs. Once a worker loses ownership, it must not overwrite the result of the worker that reclaimed the job.

## 5. Leases, Tokens, and Recovering Abandoned Jobs

A lease is time-bounded processing authority. When a worker claims a job, it records `lease_until`; if the worker crashes or stops renewing, the job can be reclaimed after the lease expires.

PostgreSQL schema example:

```sql
CREATE TABLE job_queue (
    job_id       bigint PRIMARY KEY,
    queue_name   text NOT NULL,
    tenant_id    bigint,
    payload      jsonb NOT NULL,
    status       text NOT NULL,
    priority     integer NOT NULL DEFAULT 0,
    created_at   timestamptz NOT NULL DEFAULT now(),
    available_at timestamptz NOT NULL DEFAULT now(),
    claimed_by   text,
    claimed_at   timestamptz,
    lease_until  timestamptz,
    lease_token  uuid,
    attempts     integer NOT NULL DEFAULT 0,
    CONSTRAINT ck_job_status
        CHECK (status IN ('READY', 'RUNNING', 'DONE', 'FAILED'))
);
```

Claiming a fresh job or reclaiming an expired-lease job:

```sql
WITH candidate AS (
    SELECT job_id
    FROM job_queue
    WHERE queue_name = :queue_name
      AND (
          (status = 'READY' AND available_at <= clock_timestamp())
          OR
          (status = 'RUNNING' AND lease_until < clock_timestamp())
      )
    ORDER BY priority DESC, created_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'RUNNING',
    claimed_by = :worker_id,
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + interval '2 minutes',
    lease_token = :new_token,
    attempts = attempts + 1
FROM candidate AS c
WHERE j.job_id = c.job_id
RETURNING j.job_id, j.payload, j.lease_token, j.lease_until;
```

The condition for reclaiming expired-lease jobs requires careful policy consideration. If the old job might still be running, a new worker could start processing the same work concurrently. A lease token distinguishes claim instances, but external side effects still require idempotency or fencing tokens at the target system.

### 5.1. Tokens Prevent Stale Workers from Overwriting New Claims

Suppose A claims a job with `token-A`. The lease expires, and B reclaims the job with `token-B`. Later A finishes late and tries to update the status. Filtering on `lease_token` stops A from overwriting a row already reclaimed by B:

```sql
UPDATE job_queue
SET status = 'DONE',
    claimed_by = NULL,
    lease_until = NULL
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :lease_token;
```

The worker must check the affected row count. If it is 0, the worker no longer owns the current lease and must not consider the job completed in the queue.

A random token protects database updates once the token has been replaced. If a stale worker can issue commands to an external system, that system also needs an idempotency key or a monotonically increasing fencing token to reject commands from the old owner.

### 5.2. Heartbeats and Lease Duration

Long jobs may need heartbeats to extend their lease:

```sql
UPDATE job_queue
SET lease_until = clock_timestamp() + interval '2 minutes'
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :lease_token;
```

Treat renewal as successful only if exactly one row is updated. Too short a lease causes jobs to be reclaimed while workers are still processing; too long a lease slows recovery when a worker genuinely dies.

Heartbeats should not keep a job alive forever when the worker makes no progress. Enforce limits on total runtime, renewal count, or progress checks to detect stuck workers.

## 6. Strategies to Improve Fairness

No single policy fits every queue. You can combine strategies depending on ordering requirements, latency targets, and job independence.

### 6.1. FIFO Within the Same Priority Level

Include `created_at` and a stable tie-breaker like `job_id` in `ORDER BY`:

```sql
ORDER BY priority DESC, created_at, job_id
```

This creates deterministic ordering among equal-priority jobs across claimable rows. However, because of `SKIP LOCKED`, a locked older job can still be skipped. This is best-effort FIFO, not strict FIFO.

If strict FIFO is required, locked head rows must not be skipped. Use a sequential dispatcher or head-of-queue coordination locks, accepting that a slow leading job can delay trailing jobs.

### 6.2. Priority Aging

Priority aging raises a job's priority over wait time so older jobs eventually rise to the front.

An illustrative formula:

\[
effectivePriority = basePriority + \left\lfloor\frac{waitAge}{agingInterval}\right\rfloor
\]

Here `waitAge` is elapsed time since the job became ready, not necessarily since job creation. Jobs delayed until `available_at` only start accumulating wait age after that timestamp.

Priority can be computed dynamically in a query for illustration:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'READY'
  AND available_at <= clock_timestamp()
ORDER BY
    priority + floor(
        extract(epoch FROM (clock_timestamp() - available_at)) / 60
    ) DESC,
    created_at,
    job_id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

This illustrates the aging rule rather than serving as a default optimal execution plan. Dynamic expressions in `ORDER BY` can force the DBMS to compute and sort many candidates, making it hard to leverage a priority index. For large queues, consider periodically updating `effective_priority`, bucketing by age, or using a separate scheduler.

Cap the maximum priority and define clearly which jobs age. If every job increases without bound, base priorities can lose meaning.

### 6.3. Reserving Quotas for Old Jobs or Low-Priority Tiers

Instead of relying on a single priority ordering, a scheduler can reserve worker capacity proportions across tiers:

```text
Every 10 claims:
  6 claims for HIGH
  3 claims for NORMAL
  1 claim for LOW or long-waiting jobs
```

Quotas guarantee lower tiers still receive service when higher tiers stay busy. Ratios should reflect SLOs and real capacity. If a tier's quota is lower than its arrival rate, its backlog will still grow.

### 6.4. Weighted Fair Queuing Across Tenants

When multiple tenants share a queue, a high-volume tenant can consume most workers. Weighted fair queuing or per-tenant round-robin distributes capacity according to weights.

Example:

```text
Tenant A: weight 5
Tenant B: weight 3
Tenant C: weight 2

A scheduling cycle can allocate roughly 5:3:2 claim turns
for A, B, and C when all three have pending work.
```

A straightforward implementation has the scheduler pick the next tenant by quota/deficit, then have the worker claim a job from that tenant's queue using `SKIP LOCKED`. This decouples tenant-level fairness from row-level lock contention.

Weights need not equal raw job counts if processing costs differ. If one job from A takes 10 minutes while one job from B takes 10 ms, fairness by claim count can be unfair in CPU, worker time, or database load. Use weighted deficit round-robin based on estimated cost where needed.

### 6.5. Partitioning by Ordering Key

Some workloads require preserving order among jobs for the same entity—for example, all events for the same account must run sequentially, while different accounts can run in parallel.

You can partition the queue by `account_id`, `tenant_id`, or another logical key. Within each partition, only the leading eligible job can be claimed; across partitions, workers use `SKIP LOCKED` to pull from ready partitions.

```text
Partition account 42: job A -> job B -> job C  (sequential)
Partition account 77: job D -> job E           (sequential)
Partition account 91: job F -> job G           (sequential)

The worker pool can process all three partitions concurrently.
```

This preserves per-key order without serializing the entire queue. Clearly define which statuses "block the next job," and ensure all producers follow the same partitioning rule.

## 7. Fairness Can Trade Off Against Throughput

`SKIP LOCKED` improves throughput because workers do not wait on locked rows. Yet skipping rows can perturb order. Stricter FIFO reduces bypassing, but a slow job at the head of the queue can cause head-of-line blocking.

| Policy | Advantage | Trade-off |
|---|---|---|
| `SKIP LOCKED` with priority | Less worker waiting, prioritizes ready high-score jobs | Locked or low-priority jobs can wait a long time |
| Strict FIFO | Predictable order, minimal bypassing | A slow head job can stall the entire queue |
| Priority aging | Old jobs gradually gain priority | Ordering shifts over time; queries/indexes are more complex |
| Tier quotas | Every tier gets service opportunities | Can leave workers idle in one tier while another still has work if quotas are rigid |
| Weighted fair queuing | Allocates capacity across tenants by weight | Requires a scheduler and cost estimation; more complex to implement |
| Partition by key | Preserves order within business scope, parallel across keys | A hot key remains a serialization bottleneck |

Do not optimize solely for jobs/second. A queue can achieve high throughput while violating SLOs for old jobs or small tenants. Measure both latency and fairness.

## 8. Poison Jobs and Retries Can Stall a Row for Long Periods

A job with a corrupt payload, invalid state, or a persistently failing handler can be reclaimed repeatedly. If the job returns to `READY` immediately after each failure, it can consume claim turns and worker capacity over and over.

Apply a dedicated job retry policy:

- Increment `attempts` consistently either on claim or on recorded failure.
- Set `available_at` in the future with backoff so failing jobs do not immediately jump back to the front.
- Bound the maximum number of attempts.
- After exceeding the threshold, move the job to `FAILED` or a dead-letter queue for investigation.
- Record `last_error`, error timestamp, and worker ID if needed for auditing.
- Support manual replay after fixing the root cause.

Example retry scheduling update:

```sql
UPDATE job_queue
SET status = CASE
        WHEN attempts >= :max_attempts THEN 'FAILED'
        ELSE 'READY'
    END,
    available_at = clock_timestamp() + :retry_delay,
    claimed_by = NULL,
    lease_until = NULL,
    lease_token = NULL,
    last_error = :error_message
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :lease_token;
```

In production systems, `FAILED` may be named `DEAD`, `RETRY`, or moved to a separate dead-letter table. Retain attempt history if needed for audits or root-cause analysis.

## 9. Idempotency When Jobs Are Reclaimed

`SKIP LOCKED` prevents two workers from claiming the same row while a lock is held. It does not guarantee end-to-end exactly-once execution.

Example:

1. Worker A claims a job and commits `RUNNING`.
2. A sends a payment request to an external service.
3. The payment service processes it successfully.
4. A crashes before marking `DONE`.
5. The lease expires; worker B reclaims the job and sends the payment request again.

The database cannot roll back a payment already accepted by an external service. Queues of this style typically provide at-least-once semantics; handlers must be idempotent.

Safeguards:

- Use a stable idempotency key derived from `job_id` or a business identifier.
- Put a unique constraint on the deduplication key in the outcome-recording table.
- Use a transactional outbox/inbox when coordinating a database and a message broker.
- Use monotonically increasing fencing tokens if the target system can reject stale-owner commands.
- Mark `DONE` only when the worker still holds the valid lease token.

Fairness must never be improved by bypassing ownership checks. A late-finishing stale worker must not overwrite a new worker's outcome; idempotency and ownership protection remain independent requirements.

## 10. Monitoring Long-Skipped Jobs

`SKIP LOCKED` does not necessarily expose a built-in counter showing how many times each row was skipped. Track starvation using proxy metrics and monitoring queries that do not use `SKIP LOCKED`.

### 10.1. Oldest READY Job Age

```sql
SELECT
    queue_name,
    min(available_at) AS oldest_available_at,
    clock_timestamp() - min(available_at) AS oldest_ready_age,
    count(*) AS ready_count
FROM job_queue
WHERE status = 'READY'
  AND available_at <= clock_timestamp()
GROUP BY queue_name
ORDER BY oldest_ready_age DESC;
```

High job age alongside high `ready_count` can indicate insufficient processing capacity, unfair prioritization, or a group of jobs neglected by the scheduler. This query does not claim rows and does not intentionally skip row locks.

### 10.2. RUNNING Jobs with Expiring or Overdue Leases

```sql
SELECT
    job_id,
    queue_name,
    claimed_by,
    claimed_at,
    lease_until,
    attempts
FROM job_queue
WHERE status = 'RUNNING'
ORDER BY lease_until, claimed_at;
```

Overdue-lease jobs require investigation: did a worker die, did heartbeats fail, did execution exceed expectations, or is the job being repeatedly reclaimed?

### 10.3. Wait-Time Distribution by Tenant and Priority

Measure queue wait from `available_at` to `claimed_at`, then aggregate p50/p95/p99 by tenant, priority tier, and job type. If one tenant consistently exhibits much higher p99 than others, the scheduler may be allocating workers unevenly.

Useful metrics:

| Metric | Meaning | Signal to Watch |
|---|---|---|
| Oldest READY age | Longest-waiting unclaimed ready job | Age climbing steadily while queue still shows throughput |
| Queue wait p50/p95/p99 | Time from readiness to claim | Sharp p99 spikes or wide gaps across tenants |
| Completion share by tenant | Share of completed work per tenant | One tenant consuming capacity beyond intended weight |
| Attempts per job | Number of claims/processing tries | Abnormally high attempts or poison jobs |
| Lease expiration count | Number of expired leases | Stalled workers, overly short leases, or unstable tasks |
| Empty claim with READY rows | Claims returning empty despite ready jobs | Many rows locked or claim filters too narrow |
| Longest RUNNING age | Longest duration in `RUNNING` | Workers failing to complete or broken heartbeats |
| Dead-letter count | Jobs moved to inspection state | Persistent handler failures or invalid input data |

An empty claim poll does not prove the queue is empty. If monitoring queries show `READY` rows while workers repeatedly get empty claims, many rows may be locked, not yet due, or mismatched with queue/tenant filters.

## 11. Indexes and Claim Query Performance

Many workers polling concurrently can make claim queries CPU/I/O-intensive if they scan many rows only to skip most of them due to locks. Suitable indexes locate candidates faster.

PostgreSQL partial index example:

```sql
CREATE INDEX idx_job_queue_ready
ON job_queue (queue_name, priority DESC, created_at, job_id)
WHERE status = 'READY';
```

This index accelerates queue filtering and priority sorting for `READY` rows. The `available_at <= clock_timestamp()` predicate still needs evaluation; depending on data distribution and plans, you may need a different index or separate handling for delayed jobs.

If a query reclaims expired `RUNNING` jobs, that is a different candidate set and may need its own index, such as `(queue_name, lease_until, job_id)` with predicate `status = 'RUNNING'`. Do not lump every status into a single index without measuring.

Inspect actual execution plans and measure:

- Rows/index entries examined before finding a batch.
- Share of `READY` jobs actually claimable.
- Number of workers contending on the same queue.
- Claim duration and transaction hold duration.
- Frequency of long-skipped jobs or expired leases.
- Index maintenance overhead as jobs transition from `READY` to `RUNNING`/`DONE`.

Good indexes find candidates quickly, but they do not create fairness on their own. Scheduler policy still decides who gets served.

## 12. Avoiding Starvation Without Breaking Business Ordering

Some systems cannot arbitrarily let later jobs overtake earlier ones. For instance, events updating the same account must run in order. Using `SKIP LOCKED` globally across the queue could allow a worker to skip a locked older event and run a later one first, violating business ordering.

The solution is distinguishing workload classes:

- Independent jobs where approximate ordering is acceptable: `SKIP LOCKED` fits well.
- Jobs requiring order per logical key: partition by key and allow only the leading job in each partition to be claimed.
- Jobs requiring strict global FIFO: use a sequential dispatcher or head-of-queue serialization, accepting head-of-line blocking.

A partitioned design lets multiple accounts process concurrently while preserving order within each account. Ensure the next job in a partition cannot be claimed while the prior job is `RUNNING`, `RETRY`, or otherwise incomplete per business rules.

## 13. When Not to Use SKIP LOCKED

Do not use `SKIP LOCKED` when a query must return all matching rows or verify an invariant across the entire dataset.

Unsuitable examples:

- Reconciliation reports needing every transaction for the day.
- Queries counting the exact number of pending orders.
- Checking that no reservations overlap.
- Exporting a complete list of all records for a tenant.
- Processing events that require strict global FIFO.

`SKIP LOCKED` intentionally skips locked rows. Results depend on lock state at query time and do not represent a complete set of all rows matching the predicate. For reports, use appropriate consistent-read semantics. For data invariants, use constraints, range locks, or `SERIALIZABLE` depending on the DBMS.

## 14. Differences Across DBMSs

Do not assume every DBMS shares identical semantics or syntax:

| DBMS | Common Mechanism | Notes |
|---|---|---|
| PostgreSQL | `FOR UPDATE SKIP LOCKED` | Skips row-lock conflicts; table locks follow standard rules. Intentionally incomplete results. |
| MySQL InnoDB | `SELECT ... FOR UPDATE SKIP LOCKED` in supported versions | Lock scope depends on indexes, isolation level, and access paths; check gap/next-key locks. |
| Oracle | `SELECT ... FOR UPDATE SKIP LOCKED` | Useful for multiple consumers; cursor syntax and limits depend on version. |
| SQL Server | `READPAST` combined with locking hints in certain queue patterns | `READPAST` has limitations and is not strictly equivalent to `SKIP LOCKED`; may not skip page locks. |

The SQL examples in this article primarily use PostgreSQL. When implementing, consult documentation for your exact DBMS version and isolation level. Never swap in a similarly named hint and assume identical fairness or lock-scope guarantees.

## 15. Designing a Fair Queue

Before implementing, define these requirements clearly:

1. **Are jobs independent?** If jobs can run in any order, `SKIP LOCKED` may fit. If per-key order is needed, partition.
2. **Who does fairness apply to?** Jobs, tenants, workers, priority classes, or ordering keys?
3. **Is strict FIFO required?** If so, `SKIP LOCKED` breaks that guarantee when skipping a locked head row.
4. **Is ownership time-bounded?** Design leases, heartbeats, and reclamation.
5. **Can stale workers overwrite new ones?** Use lease tokens/fencing and verify ownership on completion.
6. **Can failing jobs clog the queue?** Use backoff, max attempts, and dead-lettering.
7. **Do old jobs gain priority?** Consider aging or low-tier quotas.
8. **Can large tenants crowd out small tenants?** Use weighted fair queuing or per-tenant quotas.
9. **Is starvation observable?** Track oldest READY age, queue wait percentiles, lease expirations, and completion share.
10. **Is business ordering preserved?** Test multiple workers against both shared ordering keys and distinct keys.

## 16. Composite Policy Example

Suppose a multi-tenant system gives each tenant a logical queue. Requirements are:

- Independent jobs within the same tenant can run concurrently.
- Large tenants must not monopolize all workers.
- Long-waiting jobs gradually gain higher priority.
- Running jobs have leases; if a worker dies, jobs can be reclaimed.
- Events sharing the same `account_id` must stay ordered.

A design could include:

1. A scheduler selects the tenant using weighted round-robin or deficit round-robin.
2. Within the chosen tenant, the query uses `SKIP LOCKED` to claim an eligible job.
3. Effective priority increases with wait age so old jobs are not starved by new arrivals.
4. Jobs are partitioned by `account_id`; only the first incomplete job in a partition can be claimed.
5. Claim transactions stay short, updating `RUNNING`, lease, and token before committing.
6. Workers process outside the transaction; heartbeats renew the lease while making progress.
7. Upon completion, the worker updates `DONE` conditioned on the matching token.
8. On transient failure, the job is scheduled back to `READY` with backoff; permanent or retry-exhausted failures move to dead-letter.
9. Dashboards track oldest job age and p95/p99 queue wait by tenant, priority, and partition.

This design pairs `SKIP LOCKED` throughput with scheduler-level fairness. Quotas, aging rules, and partitioning must be tuned to real workloads; no single configuration fits every workload.

## 17. Key Points to Remember

- `SKIP LOCKED` improves a worker's ability to keep moving when head rows are locked, but does not guarantee global FIFO or global priority.
- `ORDER BY` sorts claimable candidates; locked older rows can still be skipped so newer jobs run first.
- Fairness among jobs, tenants, and workers are separate concerns requiring scheduler policies beyond locking clauses.
- Starvation can occur when low-priority jobs, old jobs, or low-volume tenants are repeatedly bypassed.
- Claim in short transactions, using leases and tokens to recover abandoned jobs and block stale workers from overwriting newer claims.
- Priority aging, tier quotas, weighted fair queuing, and ordering-key partitioning help balance processing opportunity.
- Strict FIFO can cause head-of-line blocking; high throughput may require accepting that locked rows are skipped.
- Poison jobs need backoff, attempt limits, and dead-lettering so they do not repeatedly consume claim turns.
- `SKIP LOCKED` does not guarantee exactly-once; redelivered jobs require idempotency and possibly fencing tokens for external side effects.
- Monitor oldest READY age, queue wait p95/p99, lease expirations, attempts per job, and completion share by tenant to catch unfairness hidden by high throughput.
- Never use `SKIP LOCKED` for reports or checks requiring a complete result set.

`SKIP LOCKED` is an effective work-distribution tool when jobs can run independently and workers should keep working rather than waiting on a locked row. To prevent jobs from being skipped indefinitely, pair it with fairness policies aligned with business ordering, tenants, and priorities, while monitoring job age, leases, and outcomes. Throughput is only part of queue quality: every valid job also needs a fair chance to make progress within the timeframes your business requires.
