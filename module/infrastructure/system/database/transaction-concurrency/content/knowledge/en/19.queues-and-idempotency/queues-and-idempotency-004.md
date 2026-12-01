# Time-Bounded Processing Leases and Job Recovery After Failures

In a queue system, a job is typically assigned to a worker for processing. If the worker crashes abruptly, loses connectivity, or hangs mid-flight, the system needs to allow another worker to continue that job. However, if a job is simply marked "processing" without an expiration, it can stay stuck forever after a worker dies.

A **lease** is time-bounded authority to process a resource. A worker receives ownership until an expiration timestamp (`lease_until`). While still working, the worker can extend the lease via heartbeats. If the lease expires before the job completes, the system can revoke the old claim and assign the job to another worker.

Leases enable crash recovery, but it is crucial to understand a key limitation: **lease expiration cannot force an old process to stop running**. An old worker may simply have paused due to GC, a network partition, or CPU overload and wake up after a new worker has already picked up the job. Therefore, the system needs ownership tokens, fencing tokens, and idempotency to prevent stale workers from writing outdated results or causing duplicate side effects.

## 1. How a Lease Differs from an Ordinary Lock

A lock typically represents access held until the owner releases it or the transaction/session ends. A lease adds an expiration timestamp. After that time, the system treats the old ownership as invalid and can grant a new one.

| Concept | Meaning | What Ends Ownership? |
|---|---|---|
| Lock | Access managed by the DBMS or synchronization system | Release, commit/rollback, session close, or system timeout mechanism |
| Lease | Time-bounded authority to use a resource | Expiration, early release, or replacement under the protocol |
| Heartbeat/renewal | Request to extend the current lease expiration | Failure to renew or lease already invalidated |
| Fencing token | Monotonically increasing generation number distinguishing new vs. old owners | A newer token causes older tokens to be rejected at the protected resource |

For example, worker A claims `job-42` for 60 seconds. If A is still working after 45 seconds, it renews the lease for another 60 seconds. If A dies after 20 seconds, the lease remains until expiration; afterward, worker B can reclaim the job.

```text
Time ---------------------------------------------------------->

Worker A:  claim job-42 -------- process -------- disconnect
Lease A:   [===================== expires  ]
Worker B:                                    reclaim --- process
Lease B:                                     [==================]
```

Leases are commonly used for job queues, schedulers, distributed workers, file processing, data synchronization, periodic tasks, and logical resources that should have only one active owner at a time.

## 2. Lifecycle of a Leased Job

A simple model uses these states:

```text
                 claim succeeded
        +------------------------------+
        |                              v
     READY                         LEASED
        ^                              |
        | retry with backoff           | complete and valid ack
        |                              v
     RETRY <--- retryable error      DONE
        |
        | attempts exhausted
        v
      DEAD

LEASED -- lease expired --> can be reclaimed by another worker
```

Common states:

- `READY`: the job is eligible to be claimed once `available_at` has arrived.
- `LEASED`: a worker owns processing rights until `lease_until`.
- `DONE`: the job has been confirmed complete.
- `DEAD`: the job exceeded its attempt limit or hit an unrecoverable error; requires investigation or manual handling.

A system may use a separate `RETRY` state or simply return the job to `READY` with a future `available_at`. What matters is that status, availability time, and ownership are updated consistently.

Basic workflow:

1. A worker requests a ready job.
2. The DBMS grants time-bounded ownership and returns a lease token/generation.
3. The worker commits the claim quickly and executes the work outside the claim transaction.
4. The worker sends heartbeats to renew if necessary.
5. On completion, the worker acknowledges (`ack`) with the exact token it owns.
6. If the worker dies or fails to renew, the lease expires and the job can be reclaimed.
7. If the job fails, the worker can return it to the queue with backoff or move it to `DEAD` according to policy.

## 3. Queue Table Design

The following example uses PostgreSQL for illustration. Adjust data types and syntax for other DBMSs.

```sql
CREATE TABLE job_queue (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload         JSONB NOT NULL,
    status          TEXT NOT NULL DEFAULT 'READY'
                    CHECK (status IN ('READY', 'LEASED', 'DONE', 'DEAD')),
    priority        INTEGER NOT NULL DEFAULT 0,
    available_at    TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    lease_owner     TEXT,
    lease_token     UUID,
    lease_until     TIMESTAMPTZ,
    lease_epoch     BIGINT NOT NULL DEFAULT 0,
    attempts        INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL DEFAULT 8,
    last_error      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at    TIMESTAMPTZ,
    CHECK (attempts >= 0 AND max_attempts > 0),
    CHECK (lease_epoch >= 0),
    CHECK (
        (status = 'LEASED'
         AND lease_owner IS NOT NULL
         AND lease_token IS NOT NULL
         AND lease_until IS NOT NULL)
        OR
        (status <> 'LEASED'
         AND lease_owner IS NULL
         AND lease_token IS NULL
         AND lease_until IS NULL)
    )
);

CREATE INDEX ix_job_queue_ready
    ON job_queue (priority DESC, available_at, id)
    WHERE status = 'READY';

CREATE INDEX ix_job_queue_expired_lease
    ON job_queue (lease_until, id)
    WHERE status = 'LEASED';
```

Meaning of key columns:

- `lease_owner`: identifier of the worker claiming the job. Used for observability and owner checks.
- `lease_token`: a fresh random token per claim. The worker must present this token on renewal or completion.
- `lease_until`: lease expiration time according to the DB clock.
- `lease_epoch`: fencing token incremented each time new ownership is granted for the same job.
- `attempts` and `max_attempts`: bounds delivery attempts to prevent infinite retries.
- `available_at`: earliest timestamp when the job can be claimed again after backoff.

A random token and a fencing token solve two different problems. A random token identifies the exact current claim instance. A fencing token establishes monotonic ordering between claims so downstream resources can reject commands from stale workers.

## 4. Claiming Jobs Atomically

Do not perform two independent steps—"SELECT a READY job" followed by "UPDATE job to LEASED"—without locking or conditional checks. Two workers could read the same row before either updates it.

In PostgreSQL, you can use `FOR UPDATE SKIP LOCKED` in a single claim statement. Each worker passes `worker_id` and a new UUID as `claim_token`:

```sql
WITH candidate AS (
    SELECT id
    FROM job_queue
    WHERE attempts < max_attempts
      AND (
          (status = 'READY' AND available_at <= clock_timestamp())
          OR
          (status = 'LEASED' AND lease_until <= clock_timestamp())
      )
    ORDER BY priority DESC, available_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS job
SET status = 'LEASED',
    lease_owner = :worker_id,
    lease_token = :claim_token,
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    lease_epoch = job.lease_epoch + 1,
    attempts = job.attempts + 1
FROM candidate
WHERE job.id = candidate.id
RETURNING job.*;
```

What happens?

1. The worker finds a job past `available_at` or an already leased job whose lease has expired.
2. `FOR UPDATE` locks the candidate row inside the claim transaction.
3. `SKIP LOCKED` skips rows locked by other workers, preventing workers from piling up behind the head job.
4. The `UPDATE` sets owner, token, expiration, and increments epoch and attempt count.
5. `RETURNING` returns the claim details to the worker.

The worker must commit the claim transaction right after receiving the row. Do not keep the transaction open while processing the job; the lease lives in the columns and persists after commit. If a worker holds the transaction open too long, it holds unnecessary row locks and prevents other workers from reclaiming on lease expiration.

`SKIP LOCKED` fits queues well because workers can grab other rows instead of waiting on rows in progress. It does not guarantee strict fairness; a frequently locked job can be skipped multiple times. If business logic demands strict FIFO or guaranteed fairness, use a dedicated queue design.

## 5. Extending Leases with Heartbeats

A worker processing a job may need more time than the initial lease. A heartbeat lets the worker prove it is still alive and request an extension.

A heartbeat must be conditional, renewing only if the worker still owns that exact claim and the lease has not expired:

```sql
UPDATE job_queue
SET lease_until = clock_timestamp() + INTERVAL '60 seconds'
WHERE id = :job_id
  AND status = 'LEASED'
  AND lease_owner = :worker_id
  AND lease_token = :claim_token
  AND lease_epoch = :lease_epoch
  AND lease_until > clock_timestamp()
RETURNING lease_until;
```

If the statement returns one row, the lease was renewed. If it returns zero rows, the worker no longer holds valid ownership: the token may have been replaced, the job may have finished, or the lease may have expired.

When a heartbeat fails, the worker must stop generating new side effects and must not keep writing as if it were still the owner. If an in-flight operation cannot be halted immediately, every result sent to the target system must still be protected by a fencing token or idempotency.

### Choosing Heartbeat Interval and Lease Duration

Too short a lease can expire while a worker experiences a GC pause, CPU spike, or transient network blip. Another worker will reclaim the job while the old worker may still continue. Too long a lease delays recovery after a worker dies.

Practical guidelines:

- Choose a lease duration significantly longer than the expected heartbeat interval.
- Renew well before expiration, leaving headroom for network and DB latency.
- Add jitter so many workers do not heartbeat simultaneously.
- Monitor heartbeat latency, renewal failure rates, and lease expirations while jobs are still running.
- Tune based on the real distribution of processing times, not just the average.

For example, a job that usually runs for a few minutes might use a 60-second lease with heartbeats roughly every 20 seconds. Treat this only as a starting point for measurement, not a universal default for every workload.

## 6. Confirming Completion Only While Still Holding the Lease

A worker must not mark a job `DONE` based solely on `job_id`. An old worker could finish after its lease expired and another worker reclaimed the job. Validate owner, token, epoch, and expiration:

```sql
UPDATE job_queue
SET status = 'DONE',
    completed_at = clock_timestamp(),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE id = :job_id
  AND status = 'LEASED'
  AND lease_owner = :worker_id
  AND lease_token = :claim_token
  AND lease_epoch = :lease_epoch
  AND lease_until > clock_timestamp()
RETURNING id;
```

If one row is returned, completion succeeded. If no row is returned, the worker lost ownership or the lease expired; it must not overwrite the state of the new claim.

For a job whose data output lives in the same database, write the result and update `DONE` in the same transaction, checking token/epoch before writing. Updating `DONE` in a separate transaction after writing the result leaves a gap where a new worker could start again.

## 7. Reclaiming and Reassigning Jobs After Failures

When a worker dies, it cannot send a release or failure notice. The system relies on `lease_until` to detect abandoned work.

There are two common patterns:

- **Direct claim of expired jobs:** the claim query treats `LEASED` jobs with `lease_until <= now` as eligible candidates and replaces owner/token/epoch atomically.
- **Dedicated sweeper/reaper:** a periodic process finds expired leases and moves jobs back to `READY` or to `DEAD`; workers then claim `READY` jobs.

Direct claiming saves an update step and avoids intermediate states. A separate reaper is useful when recording audit logs, classifying jobs that exceeded attempt limits, or running custom cleanup policies.

### Reclaiming with a New Token

When worker B reclaims a job that A allowed to expire, B must receive a new `lease_token` and a higher `lease_epoch`. Never reuse an old token.

```text
Claim 1:
  owner = worker-A
  token = token-A
  epoch = 12
  lease_until = 10:01

Lease expires.

Claim 2:
  owner = worker-B
  token = token-B
  epoch = 13
  lease_until = 10:03

Worker A wakes up:
  token-A / epoch 12 is no longer valid.
```

Replacing the token and incrementing the epoch must happen atomically with the claim. Updating owner and token in separate statements creates a window where ownership data is inconsistent.

### Moving Exhausted Jobs to DEAD

If a job has reached `max_attempts` and its final lease expires, the system should stop redelivering it indefinitely. A reaper can transition it to `DEAD`:

```sql
UPDATE job_queue
SET status = 'DEAD',
    last_error = COALESCE(last_error, 'Lease expired after final attempt'),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE status = 'LEASED'
  AND lease_until <= clock_timestamp()
  AND attempts >= max_attempts;
```

The `lease_until <= clock_timestamp()` predicate ensures the job transitions only if the lease is actually expired at update time. If a worker just succeeded in renewing, the predicate is re-evaluated once the DBMS resolves row contention.

`DEAD` jobs should retain error details, attempt counts, timestamps, and the final failure reason. Have an operational workflow to inspect, fix data, or re-enqueue jobs in a controlled manner.

## 8. Lease Expiration Cannot Stop an Old Worker

This is the most critical limitation of distributed leases. Suppose A receives a 60-second lease and pauses for 90 seconds. After 60 seconds, B reclaims the job and starts processing. When A resumes, both A and B can be running at the same time.

```text
Time ---------------------------------------------------------->

Worker A: claim ---- long pause ---------------- wakes up ---- write?
Lease A:  [=========== expires
Worker B:                         reclaim ---- process ------- write
Lease B:                          [==========================]
```

The DBMS can reject A's heartbeat or ACK, but that cannot by itself stop A from calling an external API, writing to another system, or sending a message. A lease is only authority recognized by the lease manager. To protect downstream resources, you need a mechanism where the downstream system also checks current ownership.

## 9. Fencing Tokens Prevent Old Workers from Overwriting

A **fencing token** is a monotonically increasing generation number issued each time ownership is granted for a resource. The worker receives the token on claim and sends it with every write to the protected resource. The target resource accepts a token only if it is greater than the previously accepted token.

Example:

1. A receives epoch 12.
2. A's lease expires.
3. B receives epoch 13.
4. B writes with epoch 13; the target resource stores epoch 13.
5. A wakes up and sends a write with epoch 12.
6. The target resource rejects it because `12` is less than the latest epoch `13`.

A target table can enforce a fencing token like this:

```sql
UPDATE protected_resource
SET value = :new_value,
    last_fence = :fence
WHERE resource_id = :resource_id
  AND last_fence < :fence;
```

If zero rows are updated, the token is stale or the resource does not exist. In practice, checking and updating must be atomic; if multiple valid writes are allowed within the same epoch, you can use `last_fence <= :fence` combined with an appropriate owner/request sequence check. The design must clearly specify how many operations an epoch may send.

### Fencing Tokens Must Be Scoped to the Protected Resource

If multiple jobs modify the same account, a per-job incrementing epoch is insufficient to order ownership over that account. The token must increment monotonically per protected resource—for example, `account:42`—and every system writing to that account must validate the token.

A fencing token works only if the target system persists and checks it. Sending a number that the target API ignores provides no protection. For external systems without fencing support, you may need idempotency keys, versioned/conditional writes, or a single serialization coordinator.

## 10. Leases and Idempotency

Leases naturally lead to **at-least-once processing**: a job can be redelivered if a worker finishes the side effect but dies before sending ACK, or if the ACK is lost in transit. A system cannot rely on leases alone to ensure work executes exactly once.

Example:

1. Worker A calls a payment gateway successfully.
2. A dies before updating the job to `DONE`.
3. The lease expires and worker B reclaims the job.
4. B calls the payment gateway again.

Without idempotency, the customer can be charged twice.

### 10.1. Use Stable Idempotency Keys

Every business effect needs a stable key tied to the semantic operation, such as `charge:order-123`, not a fresh UUID generated on each retry. Worker A and B must use the same key for the same charge request.

The target system stores processed keys and their results. When receiving the same key again, it returns the prior result instead of executing the effect a second time. For external APIs, use the provider's idempotency mechanism and understand their key retention window.

### 10.2. Unique Constraints for Same-DB Effects

If the effect and job state reside in the same database, you can use a deduplication table with a unique key:

```sql
CREATE TABLE processed_effect (
    effect_key TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    result JSONB
);
```

Within a transaction, the application inserts `effect_key`; if the key already exists, it does not reapply the effect. Inserting the idempotency record and applying the business change must happen in the same transaction. If the record is committed separately before the data change, a failure between steps could mark the operation as processed without the effect taking place.

### 10.3. Transactional Outbox for External Side Effects

If you must update the DB and emit a message, write the business change and the outbox event in the same transaction. A separate publisher reads the outbox and sends the message; the receiver processes idempotently by event ID.

```text
Business transaction:
  UPDATE order
  INSERT outbox(event_id, payload)
  COMMIT

Publisher:
  read unsent outbox
  send message(event_id)
  mark as sent

Consumer:
  check whether event_id was processed
  apply effect once by idempotency key
```

The publisher can also send duplicates if it crashes after sending but before marking the event as sent. Thus, the outbox ensures events are not lost between DB commit and publish, while the consumer still needs idempotency.

## 11. Retry, Backoff, and Dead-Letter Policy

Not every error should be retried the same way. Classifying errors prevents infinite loops and system overload:

| Error Type | Typical Appropriate Handling |
|---|---|
| Network timeout or temporary service outage | Bounded retries, exponential backoff, and jitter |
| DB deadlock/serialization failure | Roll back transaction and retry the entire unit of work if safe |
| Invalid input data | Move to DEAD or return a business error; do not retry the same payload endlessly |
| Missing permissions/misconfiguration | Halt or move to DEAD for operator intervention |
| Worker crash or lease expiration | Allow reclaim after expiry; use new token and fencing |
| Unknown error after external side effect occurred | Query by idempotency key before retrying |

Exponential backoff can take the form:

```text
delay = min(max_delay, base_delay * 2^attempt) + jitter
```

Bound attempt counts, total elapsed time, and maximum delay. Never retry all failed jobs immediately, as that can cause a retry storm while a downstream dependency is degraded.

Moving a job to `DEAD` does not mean forgetting about it. Track metrics on DEAD job count, oldest job age, failure reasons, and redrive workflows. When re-enqueuing a DEAD job, decide whether to keep or reset attempt counters, preserve audit history, and ensure idempotency still uses the same effect identifier.

## 12. Clocks and Expiration Timestamps

Leases require a single authoritative time source. If worker A checks leases using host A's clock and worker B uses host B's clock, clock skew can give two workers conflicting views of when a lease expires.

For leases stored in a database, use the DB clock inside SQL statements to compute and validate expirations. For instance, PostgreSQL uses `clock_timestamp()` for real wall-clock time at execution. `CURRENT_TIMESTAMP`/`now()` in PostgreSQL is fixed to transaction start time; in long transactions, that value becomes stale. This is another reason to keep claim transactions short and pick the right time function.

Clarify these rules:

- Does a lease expire at `lease_until <= now` or strictly `< now`? Pick one convention and apply it consistently.
- Can a heartbeat renew an already expired lease? The safe rule rejects renewals after expiry.
- Should an ACK be accepted after expiry if no one has reclaimed yet? Strict rules reject it; the worker must treat its lease as invalid.
- How do DB failover or clock adjustments affect active leases? Use a monotonic/stable time source and appropriate recovery rules.

Never use a worker-supplied timestamp as sole proof that a lease is valid. Workers can have clock drift or deliver delayed requests. The DBMS/lease service must evaluate expiration using its authoritative clock.

## 13. Leases Across DBMSs and Queue Systems

A lease is a design pattern; different DBMSs provide different primitives for claiming and locking rows.

### PostgreSQL

- `SELECT ... FOR UPDATE SKIP LOCKED` works well for multiple workers claiming distinct rows.
- CTEs, UPDATE, and `RETURNING` can be combined into a single statement for atomic claims.
- `clock_timestamp()` checks expiry against current DB time.
- Row locks only protect the claim transaction; longer-lived leases are represented by owner/token/expiry columns after commit.

### MySQL/InnoDB

- MySQL 8.0 supports `SELECT ... FOR UPDATE SKIP LOCKED` with InnoDB for queue patterns.
- Claim and status updates must occur in the same transaction.
- Use `CURRENT_TIMESTAMP(6)` or a version-appropriate time function, and keep transactions short.
- Verify isolation level, indexes, and storage engine carefully; do not assume syntax or behavior matches PostgreSQL identically.

### SQL Server

- Hints such as `UPDLOCK`, `READPAST`, and `ROWLOCK` are commonly used in queue claim patterns.
- `READPAST` skips certain held row locks but not every lock type; page locks and isolation/RCSI settings affect behavior.
- `UPDATE ... OUTPUT` can update status and return the claimed row in a single operation.
- Test against your exact version, isolation level, and database settings; hints do not replace tokens, expirations, and ownership checks.

Conceptual SQL Server example:

```sql
;WITH candidate AS (
    SELECT TOP (1) *
    FROM dbo.JobQueue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE Status = 'READY'
      AND AvailableAt <= SYSUTCDATETIME()
    ORDER BY Priority DESC, AvailableAt, JobId
)
UPDATE candidate
SET Status = 'LEASED',
    LeaseOwner = @workerId,
    LeaseToken = @claimToken,
    LeaseUntil = DATEADD(SECOND, 60, SYSUTCDATETIME()),
    LeaseEpoch = LeaseEpoch + 1,
    Attempts = Attempts + 1
OUTPUT inserted.*;
```

This illustrates READY rows; to reclaim expired jobs, extend the predicate to cover `Status = 'LEASED' AND LeaseUntil <= SYSUTCDATETIME()` and ensure jobs are not handed out past their attempt limit. `OUTPUT` returns rows after the UPDATE. Define transaction boundaries and error handling in the application.

### Message Brokers

Some brokers provide built-in visibility timeouts, acknowledgement deadlines, or delivery leases. A worker receives a message and must ACK before the deadline; otherwise, the broker redelivers it. Even when the broker manages redelivery, the application still needs idempotency because messages can be delivered multiple times. Never assume broker delivery gives exactly-once semantics for external side effects.

## 14. Common Mistakes When Implementing Leases

| Mistake | Consequence | Prevention |
|---|---|---|
| Only storing `status = 'PROCESSING'` without expiry | Jobs get stuck if workers die | Store `lease_until` and implement reclamation |
| Claiming via SELECT then separate UPDATE | Two workers can claim the same job | Atomic claim via row locks/conditional update |
| Not rotating token on reclaim | Old worker can ACK on behalf of new worker | Fresh random token and incremented epoch per claim |
| Checking lease only in queue, not at target resource | Old worker can still write after expiry | Fencing tokens or conditional writes downstream |
| Heartbeat renewing after expiry | Stale owner can resurrect lost authority | Require lease still valid and token matching on renewal |
| ACKing by job ID alone | Old worker can mark a reclaimed job DONE | ACK must verify owner, token, epoch, and expiry |
| Keeping transaction open during entire job | Holds row locks and connections too long | Commit claim fast, process outside transaction |
| No idempotency | Retries can duplicate payments/messages/effects | Stable idempotency key and unique constraint at receiver |
| Lease too short or too long | False reclaims or slow recovery | Measure real processing times, heartbeats, and latency |
| Infinite retries | Retry storms and endlessly looping poison jobs | Bound attempts, use backoff, and move to DEAD queue |

## 15. Designing a Safe Lease Workflow

Before implementing, clearly answer:

1. **Job identity:** does the job ID remain stable across all retries?
2. **Ownership:** how are worker ID and claim token generated, stored, and validated?
3. **Duration:** how long is the lease, what is the heartbeat cadence, and which clock is authoritative?
4. **Atomic claim:** is it impossible for two workers to claim the same job simultaneously?
5. **Renewal:** only the current owner can renew; are renewals after expiry rejected?
6. **ACK/release:** are token and epoch checked; what happens if ACK fails?
7. **Reclaim:** what atomic operation lets another worker take over an expired job?
8. **Fencing:** does the downstream resource reject stale tokens?
9. **Idempotency:** if the job runs again, will business side effects repeat?
10. **Retry/dead-letter:** how are attempt limits, backoff, auditing, and redrive designed?
11. **Observability:** do you track metrics for lease expirations, renewal failures, job age, attempts, and duplicate suppression?

Leases enable a system to recover jobs when workers stop responding and reassign them after a timeout. However, leases cannot stop an old worker from running and cannot by themselves guarantee that an effect happens once. A reliable design requires atomic claims, fresh ownership tokens per claim, conditional heartbeats, authenticated ACKs, fencing tokens at protected resources, and idempotency for any repeatable side effect. Combined with backoff, retry limits, and dead-letter policies, queues can recover from crashes while preserving data correctness.
