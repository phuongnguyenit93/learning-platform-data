# Rejecting or Delaying New Requests in Spring Batch

## 1. When Adding Requests Only Makes the System Slower and More Error-Prone

A data service running Spring Batch receives file-processing requests from an API and a scheduler. Normally, four workers finish roughly 40 files/minute. When a partner suddenly sends 1,500 files, the manager keeps launching jobs, each job spawns partitions, and workers race to read/write PostgreSQL. Active connections hit the ceiling, lock waits spike, broker queues lengthen, and retries trigger more retries. After 20 minutes, fewer files finish than when the system admits only a sustainable workload.

At that moment, the critical question is **not** "how many more threads can we spawn?" but rather:

> **Once the system reaches its safe capacity limit, should a new request be rejected immediately or accepted to be processed later? Who is responsible for ensuring requests are neither lost nor run twice?**

That is the problem of **admission control** and **backpressure**.

The lesson **"Rejecting or Delaying New Requests"** belongs to the **Backpressure** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module teaches how to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models; learners measure bottlenecks, ensure thread safety, preserve retry/restart semantics, operate jobs, and choose architectures suited to real resources.

After this lesson, you will be able to:

1. Distinguish **reject**, **delay**, **queue**, **throttle**, **retry**, and **pause consumer**.
2. Choose policies for APIs, schedulers, managers, partition handlers, workers, and brokers under one shared resource budget.
3. Return HTTP `429`/`503` and `Retry-After` accurately without confusing `202 Accepted` with `JobExecution.COMPLETED`.
4. Build a **bounded executor** and understand the limits of a semaphore/queue existing in only one JVM.
5. Design a **durable job-request queue** with idempotency keys, leases, retries, expiry, dead-lettering, and fencing when required.
6. Apply backpressure to remote partitioning/chunking without breaking checkpoints or causing duplicate processing.
7. Set timeouts, backoff/jitter, per-tenant fairness, and wait-time SLAs/SLOs.
8. Write overload, crash, double-submit, and recovery tests with business reconciliation.

**Example versions:** Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, Spring JDBC, HikariCP, and PostgreSQL. Some snippets target Spring Batch Integration/remote workers and brokers; exact APIs/behaviors depend on version, transport, and deployment config. General principles carry over to Spring Batch 6.x, yet always verify actual APIs and orchestration semantics rather than copying 5.x settings blindly.

## 2. Why Is an Unbounded Queue Not Backpressure?

Suppose the sender produces requests at rate `\lambda=100` requests/second, while the system completes only `\mu=40` requests/second. If it continues accepting every request:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t
\]

After 60 seconds, backlog grows by roughly `(100-40)×60=3,600` requests (assuming near-steady rates and zero errors). Each request also consumes metadata, memory, queue storage, messages, logs, and observability overhead.

~~~mermaid
flowchart LR
    A["Producer: 100 req/s"] --> Q["Unbounded queue +60 req/s"]
    Q --> M["Manager / dispatcher"]
    M --> W["Workers: 40 req/s"]
    W --> D[(Database / downstream)]
~~~

**A queue only shifts when execution happens.** It creates zero new processing capacity. If intake persistently exceeds service rate, backlog, queue age, and wait time climb until another resource runs out.

In a relatively steady-state system, Little's Law gives:

\[
L=\lambda W
\]

where `L` is average requests in the system, `\lambda` is actual throughput, and `W` is average residence time. The formula describes steady-state averages; **never use it to predict bursts precisely, unboundedly growing queues, or systems in retry storms**.

### Four Ways to Respond When Downstream Cannot Keep Up

| Strategy | Behavior | Suitable When |
|---|---|---|
| **Reject immediately** | Refuses new work; returns temporary error with retry guidance | Capacity is exhausted, caller can retry, and no durable queue is promised |
| **Accept and delay durably** | Persists request to durable storage and returns a receipt; processes later | Work must be retained, queue wait is acceptable, and recovery exists |
| **Pause/throttle upstream** | Slows request intake, polling, consumer concurrency, or producer pace | Source is controllable and data must not be dropped |
| **Shed lower-priority work** | Rejects/defers less critical work per SLA | Clear priority tiers and fairness bounds exist |

**A rejected request must never be recorded as an accepted job.** Conversely, an accepted-for-delay request needs a **durable ownership record** and queryable status even if the API process crashes.

## 3. Exact Meanings of Reject, Delay, and Retry

### 3.1. Reject: No Processing Obligation Accepted

Suppose a batch-launch API is out of capacity or quota. The API returns:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"code":"ADMISSION_LIMIT","message":"Capacity temporarily unavailable"}
~~~

This response illustrates the **protocol**. `Retry-After: 30` advises retrying after roughly 30 seconds—**it is not a guarantee** that capacity will be free at second 30. Clients still need exponential backoff, jitter, retry budgets, and idempotency keys.

In HTTP:

- `429 Too Many Requests` fits when a client/tenant exceeds its rate or quota.
- `503 Service Unavailable` fits when the service overall lacks capacity or has a dependency outage; it may also carry `Retry-After`.
- `409 Conflict` fits when a request conflicts with state/business rules—**not** as a substitute for `429` under overload.
- `400`/`422` indicate invalid payloads per API contract; **never** retry them as load errors.
- With the same idempotency key and **identical payload**, return the existing receipt/status if already accepted; never spawn a second job just because the client retried.

### 3.2. Delay: Obligation Accepted, Execution Deferred

A system backed by a durable queue can return:

~~~http
HTTP/1.1 202 Accepted
Location: /batch-requests/8b2f...
Content-Type: application/json

{
  "requestId": "8b2f...",
  "state": "QUEUED",
  "message": "Accepted for later processing"
}
~~~

`202 Accepted` **does not mean the job is `COMPLETED`**. Return it only after the request is durably saved/queued per contract. The API should provide a status endpoint, cancellation if supported, and expected deadlines/SLOs. If durable persistence fails, never return `202` and hold the request only inside JVM memory.

### 3.3. Retry: Another Attempt, Not a New Admission

A client retrying the same logical request must reuse **the same idempotency key**. If a receipt already exists, return that receipt or current status rather than creating a new `JobInstance`. Worker chunk retries or broker redeliveries are **recovery mechanisms for already-accepted execution**, distinct from a client submitting **a brand-new job**.

**Never retry infinitely:** if 100 workers hit Hikari timeouts and retry immediately, connection wait lines and DB locks only worsen. Use bounded attempts, exponential backoff + jitter, retryable classification, and monitoring for DLQ/`FAILED` requests.

## 4. Choosing Reject vs. Delay Based on Contract and Resources

No single policy fits every workload:

| Context | Preferred Choice | Constraints to Specify |
|---|---|---|
| Low-stakes preview API where caller can retry | **Reject** when quota/capacity is full | HTTP `429`/`503`, `Retry-After`, idempotency |
| Accounting file that must be processed | **Durable delay** within budget | Receipt, queue TTL, overdue alerts, idempotent workers |
| Time-sensitive job valid only before cutoff | Delay **with deadline** or reject once unfinishable | Avoid returning `202` only to expire silently |
| Nightly scheduler avoiding overlaps | Delay next schedule or coalesce by business key | Distinguish duplicate schedule skips from lost business input |
| One tenant floods jobs | Per-tenant rate limit/quota | Fairness; prevent one tenant from hogging the queue |
| PostgreSQL saturated on locks/WAL/IO | Lower worker concurrency and curb admission | Pool/DB telemetry, not just CPU |
| Broker outage | Accept only if durable independent storage works | Outbox or durable request table; otherwise reject |
| Replayable upstream source | Throttle producer or pause poller | Proper offsets/checkpoints/lease ownership |

### 4.1. Three Preconditions Before Returning 202

1. **Persisted:** request and input reference/snapshot are written durably enough for another process to recover.
2. **Discoverable:** a request ID/idempotency key exists so callers can look it up after timeouts or API crashes.
3. **Recoverable:** a dispatcher/worker can pick it up after node death, with deadlines, retries, failure states, and monitoring.

If any condition is missing, never advertise "reliably accepted" merely because `executor.execute(...)` or `messageChannel.send(...)` returned without throwing.

### 4.2. Two Very Different Ways to Delay

~~~text
In-memory delay:
HTTP -> ThreadPoolExecutor.queue -> worker task
       (process crash => queue lost)

Durable delay:
HTTP -> DB transactional acceptance/outbox -> committed receipt
     -> dispatcher/broker -> worker -> JobRepository/Business DB
       (process crash => system can recover)
~~~

An in-memory queue may suffice for expendable side tasks, but **is not a durable job queue**. Even durable brokers require checking message persistence, publisher confirms, ACKs/redelivery, retention, and linkage to request records.

## 5. Placing Admission Control at the Right Layers

~~~mermaid
flowchart LR
    C[API clients / scheduler] --> A["Admission: quota, deadline, capacity"]
    A -->|Reject| R["429 / 503"]
    A -->|Durable accept| Q[(Request store / durable queue)]
    Q --> M["Manager dispatcher"]
    M --> P["Partition manager"]
    P --> B[(Request broker)]
    B --> W["Workers: bounded concurrency"]
    W --> D[(Business DB)]
    W --> J[(Shared JobRepository)]
    D --> H["Capacity signals / feedback"]
    J --> H
    H -.-> A
    H -.-> M
~~~

### 5.1. API Edge / Scheduler

Responsible for authentication, idempotency, tenant quotas, request deadlines, and deciding whether to **accept the obligation or reject**. If a scheduler triggers on schedule when execution cannot start yet, persist the schedule request/receipt instead of merely logging "scheduled."

### 5.2. Manager / Job Launcher

Bounds active `JobExecution`s, manager partition steps, in-flight partition requests, and broker dispatch rates. Calling `JobLauncher` successfully **does not prove writer capacity exists**. When accepted work waits to launch, keep it `QUEUED` rather than spawning thousands of `STARTED` `JobExecution`s just to sit idle.

### 5.3. Worker / Executor

Bounds chunk/partition worker threads, internal queues, and active requests. If an executor rejects a task belonging to an **already-accepted job**, route the failure/requeue cleanly back through the durable request lifecycle; **never treat it like an initial client rejection and abandon the partition**.

### 5.4. Broker / Poller

Bounds consumer concurrency, prefetch/in-flight deliveries, and dispatch/ack rates. Pausing consumers or lowering prefetch keeps load inside the durable queue rather than flooding memory/DB. However, `pause`/`nack`/`requeue` semantics vary across RabbitMQ, Kafka, and JMS; check your actual version and adapter.

### 5.5. Database / Business Resources

Measure active connections, Hikari pending, JDBC acquire latency, DB CPU/IO/WAL, lock waits, transaction duration, and retries/rollbacks. **Never use `CPU < 50%` as proof you can admit more jobs**: the bottleneck may be WAL/fsync, disk, hot rows, downstream API quotas, or the broker.

## 6. Admission Budgets: Four Distinct Ceilings

A system must distinguish:

- **Active execution budget:** concurrent running jobs/partitions/chunks.
- **In-flight message budget:** requests sent over transport awaiting results/ACKs per contract.
- **Pending queue budget:** durably accepted requests waiting to run.
- **Resource budget:** DB connections, CPU, heap, network, disk/WAL, downstream QPS.

Setting `maxActive=8` does not force `maxQueue=8`; you might run 8 jobs and queue 100 if you have a durable queue and matching deadlines. Yet that **never** justifies keeping 100 active `JobExecution`s blocked indefinitely at workers.

### 6.1. Multi-Pod Budget Example

Suppose 6 worker pods each run up to 4 partition executions with a Hikari business pool max of 10:

\[
E_{\mathrm{max}}\le 6\times4=24
\]

\[
C_{\mathrm{workerPools,max}}\le 6\times10=60
\]

These two ceilings **are not the same**. One execution may hold separate cursor and writer transaction connections; `REQUIRES_NEW` or metadata pools consume extra connections. Account for managers, metadata DBs, API pods, rolling surges, and shared services when budgeting DB connections.

If throughput fails to rise from 12 to 24 executions due to database locks, **lowering the execution budget** can actually raise effective throughput and cut p95 latency. Admission queues must reflect sustainable capacity, never mistaking max thread count for DB capacity.

### 6.2. Rate Limits and Concurrency Limits Do Not Replace Each Other

A token-bucket rate limit protects **new request arrivals per second/minute**. A concurrency limit protects **how many tasks currently occupy resources**. Two jobs admitted in the same second might run for 2 seconds and 2 hours respectively; rate limiting alone cannot keep active jobs bounded.

| Limit Type | Example | What It Protects |
|---|---|---|
| Token bucket | 10 requests/s, burst 20 | Arrival rate and burst intake |
| Semaphore | 4 active jobs per pod | Concurrent long-running work |
| Durable queue capacity | Max 500 accepted `QUEUED` | Storage, queue age, and processing commitments |
| Tenant quota | Tenant A max 3 active, 30 queued | Fairness |
| Deadline/age | Reject job if unfinishable before cutoff | SLO / business value |
| Consumer prefetch | Cap pre-delivered requests per consumer | Prevents concentrating in-flight in one process |

Across multiple pods, **a Java Semaphore per pod is not a global limiter**; to enforce cluster-wide caps, use a shared coordinator, atomic DB claims, distributed rate limiters, or an ownership-aware broker/worker scheduler.

## 7. Immediate Rejection with a Bounded Executor: Java Example

For work **not requiring durable acceptance**, bound in-process tasks with `ThreadPoolTaskExecutor`:

~~~java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BoundedExecutorConfiguration {

    @Bean("batchWorkExecutor")
    public ThreadPoolTaskExecutor batchWorkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-work-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        return executor;
    }
}
~~~

This executor runs at most **4 tasks** with **8 tasks waiting in an in-memory queue** at any typical moment. Once saturated, `execute` may throw Spring's `TaskRejectedException` or `RejectedExecutionException` depending on the calling layer. Pool sizes, queue capacity, and shutdown settings are **experimental** values, not universal production defaults.

Wrapping admission so tasks enter only when a slot is free:

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import org.springframework.core.task.TaskExecutor;

public final class LocalTaskAdmission {
    private final TaskExecutor executor;
    private final Semaphore inFlightSlots;

    public LocalTaskAdmission(TaskExecutor executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.executor = executor;
        this.inFlightSlots = new Semaphore(maxInFlight);
    }

    public boolean trySubmit(Runnable task) {
        if (!inFlightSlots.tryAcquire()) {
            return false; // Do not block the request thread.
        }
        try {
            executor.execute(() -> {
                try {
                    task.run();
                } finally {
                    inFlightSlots.release();
                }
            });
            return true;
        } catch (RejectedExecutionException ex) {
            // Executor rejected the task; return the slot.
            inFlightSlots.release();
            return false;
        }
    }
}
~~~

`maxInFlight` must align with running + queued executor tasks; never create a 1,000-slot semaphore in front of an 8-slot executor queue thinking 1,000 tasks can be admitted. With the executor above, `maxInFlight=12` works when tasks are **strictly process-local** and losing queued memory tasks is acceptable.

**Crucial correctness points:**

1. `trySubmit` returning `true` only means the current process's executor **accepted the task**, **not** that a business job was durably recorded or completed.
2. `finally` releases the slot if the task throws; the application must still monitor worker errors rather than equating `trySubmit` success with job success.
3. If the executor/worker process crashes after acceptance, in-memory tasks are lost.
4. If used to invoke an **asynchronous** `JobLauncher`, the slot releases as soon as the launcher returns while the job is still running; hold permits until **actual lifecycle completion**, not dispatch completion.
5. `AbortPolicy` surfaces errors clearly; **`CallerRunsPolicy`** can accidentally execute jobs on the HTTP request thread or manager dispatcher, breaking latency and transaction assumptions. Use `CallerRuns` only when costs are explicitly accepted and tested.

Therefore, **never** use this pattern behind a `202 Accepted` API for critical batches. For work that must survive server restarts, persist receipts/requests before handing off to an executor.

## 8. Safe Accept-and-Delay: Durable Request Ledger

A straightforward, testable approach when API and workers share PostgreSQL is persisting a **request receipt** in a stateful table with an idempotency key. Dispatchers read accepted work when capacity opens—no need to block thousands of threads.

### 8.1. Illustrative Schema

~~~sql
CREATE TABLE batch_requests (
    request_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    payload_sha256    TEXT NOT NULL,
    job_name          TEXT NOT NULL,
    input_snapshot    TEXT NOT NULL,
    state             TEXT NOT NULL
        CHECK (state IN
            ('QUEUED', 'CLAIMED', 'RUNNING',
             'COMPLETED', 'FAILED', 'EXPIRED', 'CANCELLED')),
    priority          SMALLINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    available_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    deadline_at       TIMESTAMPTZ,
    owner_id          TEXT,
    claim_token       UUID,
    lease_until       TIMESTAMPTZ,
    attempts          INTEGER NOT NULL DEFAULT 0,
    job_execution_id  BIGINT,
    last_error_code   TEXT,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX idx_batch_requests_queue
    ON batch_requests (priority DESC, available_at, created_at, request_id)
    WHERE state = 'QUEUED';

CREATE INDEX idx_batch_requests_lease
    ON batch_requests (lease_until)
    WHERE state = 'CLAIMED';
~~~

This example uses PostgreSQL with `gen_random_uuid()` (older versions may need the corresponding extension/config). State names represent an **illustrative application contract**, not Spring Batch's `BatchStatus`. `request_id` identifies the **accepted command**, whereas `job_execution_id` is metadata for a job run; never conflate the two.

**Key constraints:**

- `tenant_id + idempotency_key` is unique per client/tenant.
- `payload_sha256` fingerprints the **canonicalized request** under a stable convention; never substitute hashing for validation.
- `input_snapshot` must point to immutable data or an official cutoff/version.
- `deadline_at` avoids accepting work that has already lost business value.
- `owner_id` and `claim_token` support ownership/fencing; merely storing a token without checking it at write time **is not fencing**.
- `attempts` counts claim/dispatch tries per contract—**do not** equate it with `JobExecution` count or chunk retries.

### 8.2. Admission Transaction and Idempotency

A new admission flow:

~~~mermaid
flowchart TD
    A[HTTP POST + Idempotency-Key] --> B{Request key exists?}
    B -->|Yes| C{Same payload hash?}
    C -->|Yes| D[Return existing receipt/status]
    C -->|No| E[409 Conflict: key reused with different payload]
    B -->|No| F{Quota/queue capacity left?}
    F -->|No| G[429 or 503, persist no new obligation]
    F -->|Yes| H[Atomic capacity reservation + INSERT ledger]
    H -->|COMMIT succeeds| I[202 Accepted + requestId]
    H -->|Fail/rollback| J[Do not confirm 202; caller retries same key]
~~~

**`SELECT count(*)` followed by `INSERT` is not a strict quota** across concurrent API pods: all pods can see the count below limit and admit past capacity together. When a hard cap is required, use an **atomic check-and-reserve step** (row lock/counter transaction, DB queue admission reservation, or a distributed limiter with recovery).

Example of **atomic quota reservation** using a pre-seeded counter row:

~~~sql
CREATE TABLE batch_admission_capacity (
    queue_name       TEXT PRIMARY KEY,
    max_queued       INTEGER NOT NULL CHECK (max_queued > 0),
    queued_count     INTEGER NOT NULL DEFAULT 0
        CHECK (queued_count >= 0)
);

INSERT INTO batch_admission_capacity(queue_name, max_queued)
VALUES ('payments', 500);

-- Called only inside the new-request admission transaction.
UPDATE batch_admission_capacity
SET queued_count = queued_count + 1
WHERE queue_name = 'payments'
  AND queued_count < max_queued
RETURNING queued_count, max_queued;
~~~

If zero rows return, the queue is full or the quota name is invalid. After reserving successfully, insert into `batch_requests` within **the same transaction** using the unique idempotency key; if the insert does not create a new row (race/duplicate), **roll back the reservation or release the slot inside the transaction** before returning the existing receipt. When the dispatcher moves a request out of `QUEUED` into active execution, decrement `queued_count` inside **the same state-transition transaction**, keeping invariants intact by design.

**A single counter row can become a hot row** at very high throughput. Production alternatives include sharded quota buckets, dedicated broker limiters, or estimated queue depths with headroom; clearly document which bounds are **strict** vs. **best effort**. Never drop in a quota table and assume all concurrency issues are solved.

### 8.3. Handling API Commit Followed by Lost 202 Response

~~~text
Client POST /batch-requests key=K
API inserts request K, COMMIT succeeds
Network drops before HTTP response reaches client
Client doesn't know whether request was accepted
Client POSTs again with same K/payload
API finds receipt K and returns current status
~~~

Never generate a new `run.id` or random `JobParameters` when the same request is re-sent; doing so turns an HTTP retry into **a new batch job**, risking duplicates. If the same key arrives with a different payload, return a business conflict error per contract and trigger investigation.

### 8.4. Broker Publishing Has Failure Windows Too

If an API commits `batch_requests` and immediately publishes a message, the process can crash **between DB commit and publish**:

~~~text
BEGIN
  INSERT batch_requests
COMMIT
  <<crash>>
broker.publish() never happened
~~~

To avoid stranding requests, use a **recoverable** pattern:

1. **Dispatcher polls DB** for `QUEUED` requests, removing any dependency on immediate publish at the API edge.
2. **Transactional outbox** writes both the request and an outbox event in one DB transaction, while a relay publishes to the broker with retries and deduplication.
3. Proven transactional/integrated transport, still verifying crashes, ACKs, and end-to-end idempotency.

Never call `broker.publish()` after `COMMIT` and claim the two actions are atomic simply because they sit next to each other in a Java method.

## 9. Dispatcher Claims Requests Without Holding DB Transactions During Job Runs

Dispatchers can claim a small batch of `QUEUED` requests using PostgreSQL `FOR UPDATE SKIP LOCKED`. Use a **short transaction** to claim; never hold `SELECT FOR UPDATE` open across the minutes or hours a batch job runs.

### 9.1. Claiming a Small Batch with a Lease

~~~sql
WITH picked AS (
    SELECT request_id
    FROM batch_requests
    WHERE state = 'QUEUED'
      AND available_at <= now()
      AND (deadline_at IS NULL OR deadline_at > now())
    ORDER BY priority DESC, available_at, created_at, request_id
    LIMIT :claimLimit
    FOR UPDATE SKIP LOCKED
)
UPDATE batch_requests AS r
SET state = 'CLAIMED',
    owner_id = :dispatcherId,
    claim_token = gen_random_uuid(),
    lease_until = now() + INTERVAL '5 minutes',
    attempts = r.attempts + 1,
    updated_at = now()
FROM picked AS p
WHERE r.request_id = p.request_id
RETURNING
    r.request_id, r.input_snapshot,
    r.job_name, r.claim_token, r.attempts;
~~~

**This SQL is only a claim transaction**, not the entire workflow. `:claimLimit` must match active capacity—never grab 1,000 requests just because 1,000 rows exist when only four worker slots are free. A `CLAIMED` row is not `RUNNING` until launch/ownership is recorded.

`SKIP LOCKED` works well for **work queues** because dispatchers skip rows currently locked by another transaction; it is **unsuitable** for scanning full business inputs where locked rows would be silently skipped. Queue states/leases must be reconciled after crashes so `CLAIMED` rows are never stranded.

### 9.2. Transitioning State and Guarding Claim Tokens

An update allowing only the current owner to advance state:

~~~sql
UPDATE batch_requests
SET state = 'RUNNING',
    job_execution_id = :jobExecutionId,
    lease_until = :nextLeaseUntil,
    updated_at = now()
WHERE request_id = :requestId
  AND state = 'CLAIMED'
  AND claim_token = :claimToken
  AND owner_id = :dispatcherId;
~~~

If `update count = 0`, the dispatcher lost ownership or the request changed state; **do not proceed to launch** as if the claim were still valid. Still, between checking the claim and creating `JobExecution`, a process can crash. Design idempotent launching/reconciliation keyed by `JobInstance`, or coordination strong enough that two launchers cannot execute the same work unit against contract.

**Never assume a claim token in the request table stops a stale worker from writing to the business DB.** True fencing must be enforced at **the resource performing side effects** or paired with business idempotency/unique keys; otherwise a stale worker can still commit after losing its lease.

### 9.3. Lease Expiry Must Not Trigger Blind Duplicate Launches

Suppose a batch job runs for 40 minutes while its claim lease is only 5 minutes. Without heartbeats/renewals, another dispatcher assumes the request was lost and launches it again. When designing:

- Keep claim leases short for **dispatch**, then transition to `RUNNING` and track `JobRepository`/heartbeats appropriately.
- Never reclaim a `RUNNING` request just because an HTTP pod restarted; check actual `JobExecution` state and worker liveness.
- For multi-hour jobs, use fenced heartbeat/lease renewals or an execution-aware coordinator.
- Lease expiry is only a **signal to reconcile**, not proof that business transactions rolled back.
- An old worker/manager can resume after a network partition; protect against duplicate side effects.

### 9.4. Completion and Quota Release Require Invariants

When a request finishes or fails permanently, update state and capacity accounting **exactly once** via conditional state transitions (e.g., `RUNNING → COMPLETED`). Never run `finally { queuedCount-- }` inside a process if ownership could have moved elsewhere.

If using separate `queued_count` and `running_count` counters, define explicitly which transitions increment/decrement each counter and update them atomically; maintain a **ledger-to-quota reconciliation procedure** after crashes or bugs. Counter drift causes APIs to reject endlessly on an empty queue or admit overload on a full one.

## 10. Spring Batch JobInstance: Avoiding Duplicate Launches on Re-Delivery

An accepted request **does not mean** a `JobExecution` already exists. The dispatcher creates/runs the execution only when capacity permits. Hierarchy:

~~~text
HTTP requestId + tenant + idempotencyKey
            |
            v
Durable batch_requests row (QUEUED)
            |
        dispatcher claim
            v
Spring Batch JobInstance
    jobName + identifying JobParameters
            |
            v
JobExecution (one attempt)
            |
            v
StepExecutions / partitions / chunks
~~~

### 10.1. Identifying Parameters Must Stay Stable

Spring Batch 5.2.x example:

~~~java
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

// Method in a mapper class converting request -> JobParameters.
public JobParameters toJobParameters(
        String snapshotKey, String requestId) {
    return new JobParametersBuilder()
            .addString("snapshotKey", snapshotKey, true)
            .addString("batchRequestId", requestId, true)
            .toJobParameters();
}
~~~

This is an **illustrative method** and does not launch a job itself. `batchRequestId` ensures retries by the dispatcher map back to identical identifying parameters. Depending on domain rules, you may use `snapshotKey` or a business run key as identity, with an explicit policy when **the same snapshot is requested multiple times**. Never blindly add timestamps or changing `run.id` values on retries, as that spawns distinct `JobInstance`s.

### 10.2. JobLauncher Exceptions Are Not Always "Capacity Rejections"

`JobExecutionAlreadyRunningException`, `JobInstanceAlreadyCompleteException`, `JobRestartException`, or `JobParametersInvalidException` reflect **job lifecycle state**, not exhausted capacity. When a dispatcher retries after a connection loss:

1. Look up the accepted ledger row by idempotency key.
2. Query `JobRepository` for the exact job name and identifying parameters.
3. If the job is already `COMPLETED`, reconcile business output and update the receipt; never launch another instance.
4. If already running, track execution and ownership; never duplicate it.
5. If `FAILED`/`STOPPED`, use proper restart mechanics with immutable input snapshots and partition plans.
6. If no execution exists yet, perform a concurrency-bounded launch with crash-window recovery.

**Never manually edit `BATCH_JOB_EXECUTION.STATUS` or `BATCH_STEP_EXECUTION.STATUS` to "free a slot" or force completion.** Metadata carries versions, contexts, and transaction semantics, and an old worker may still be running.

### 10.3. Accepted Receipts and StepExecution Track Different Progress

A dashboard may correlate:

| Request Ledger | Spring Batch Metadata | What to Display |
|---|---|---|
| `QUEUED` | No `JobExecution` yet | Accepted for deferred processing |
| `CLAIMED` | Not launched or launch outcome unclear | Dispatcher holds claim; may need reconciliation |
| `RUNNING` | `JobExecution` running | Processing; show progress from `StepExecution` |
| `RUNNING` | `JobExecution` `FAILED` | Ledger needs reconciliation/retry or `FAILED` |
| `COMPLETED` | `JobExecution` `COMPLETED` | Workflow complete; reconcile business output if required |
| `FAILED` | `JobExecution` failed / non-restartable | Needs operator/client action per policy |
| `EXPIRED` | Never launched | Deadline missed; never delete without notification |

Never treat ledger `status=RUNNING` as sole truth if `JobRepository` shows the execution ended, and never treat a broker ACK as business completion.

## 11. Throttling/Rejecting in Remote Partitioning

A manager partition step can create many worker `StepExecution`s and dispatch them via a broker/`PartitionHandler`. If the manager sends 10,000 requests while only 20 worker slots exist, **the broker holds 9,980 messages** or adapters buffer them. That can work when queues are durable, provided you monitor queue age, TTLs, and recovery; never confuse `gridSize` or dispatched message count with actually running workers.

~~~mermaid
flowchart TB
    M[Manager JobExecution] --> P[Partitioner: plan/metadata]
    P --> H["PartitionHandler: bounded dispatch"]
    H --> Q[(Durable broker queue)]
    Q --> C["Consumers: limited concurrency/prefetch"]
    C --> W["Worker StepExecutions"]
    W --> B[(Business DB)]
    W --> J[(Shared JobRepository)]
    B -.-> L["DB pressure signals"]
    J -.-> L
    L -.-> H
~~~

### 11.1. At the Manager: Bound **In-Flight Work**

A `TaskExecutorPartitionHandler` using a thread pool needs bounded threads and queue capacity. For a **remote** `MessageChannelPartitionHandler` or Spring Integration wiring, bound manager dispatch rates, pollers, outbound channels, and unacknowledged requests according to **your actual transport's capabilities**. Never transplant an older version/framework `setThrottleLimit(...)` setting onto an arbitrary topology without verifying it.

If the handler throws `TaskRejectedException` while dispatching an already-created partition:

- That is a **recoverable internal failure**, not an unaccepted new client request.
- Never abandon the `StepExecution` or mark it `COMPLETED`.
- The manager must stop/re-dispatch per policy, preserving correlation for **that exact partition execution** without duplicating business rows.
- If long delays are needed, persist requests in the broker/ledger with clear retry/lease rules.

### 11.2. At Workers: Throttle Intake Before Running Out of Capacity

For messaging consumers, effective controls include:

- Lowering concurrent consumers per pod.
- Lowering prefetch / `max.poll.records` or broker-appropriate in-flight delivery caps.
- Pausing pollers/listeners when dependencies saturate (where framework/broker supports it and recovery is designed).
- Using bounded internal executors rather than dispatching thousands of async tasks after ACKing messages.
- ACKing per contract **only after protected steps succeed**; never ACK first and lose work if an executor rejects.

**Never call `Thread.sleep(10_000)` inside a broker listener holding a DB transaction** to "delay requests": it ties up threads/connections, risks consumer-group timeouts, prolongs locks, and provides no real backpressure. To delay, use broker retry/delay topics or update `available_at` in a durable queue and **yield control**.

### 11.3. Remote Chunking Differs from Remote Partitioning

In **remote chunking**, the manager reads items and ships chunks to workers. If workers fall behind, the manager can read/send too fast and bloat memory/broker payloads. Bound **in-flight chunks**, queue depth, and manager reader pace; every chunk needs correlation, idempotency, and proper checkpoint/reply handling.

In **remote partitioning**, workers read independently from `ExecutionContext`; the manager should never conflate a partition request with a chunk. Each `StepExecution` owns its own checkpoint/restart state, and admission usually gates active partitions/jobs.

### 11.4. Parallel Steps and Multi-Threaded Steps

For a multi-threaded chunk step inside **one `StepExecution`**, cap chunk threads via a bounded `TaskExecutor` and verify reader/writer thread safety. `@StepScope` creates instances per **`StepExecution`**, not per chunk thread. For parallel flows, separate steps can compete for the same DB pool and update the same tables; budget **combined concurrency** rather than each step in isolation.

## 12. Rejecting/Deferring on Downstream Failure: Avoiding Retry Storms

If a service drops from 40 requests/s to 5 requests/s due to database locks, multiple clients/workers hit timeouts simultaneously. If every caller retries immediately, **post-retry** arrival rates can multiply far above original traffic.

~~~mermaid
flowchart TD
    A[DB slow / lock wait / outage] --> B[Worker timeout]
    B --> C[Immediate unbounded retries]
    C --> D[Queues/threads/connections surge]
    D --> E[DB struggles harder to recover]
    E --> B
~~~

### 12.1. Exponential Backoff + Jitter

Sample policy:

\[
d_n = \min(d_{\max},d_0\,2^n)
\]

where `n` is retry attempt count after failure; add random jitter so clients do not retry in lockstep. Enforce **max attempts**, **max elapsed time**, and **deadlines**; once budget expires, transition to `FAILED`/DLQ observably.

Illustrative **retry schedule** (not universal defaults):

| Retry | Base Delay | Jitter | Decision |
|---|---:|---|---|
| Attempt 1 | 1 s | Yes | If transient error and before deadline |
| Attempt 2 | 2 s | Yes | Retry idempotent work |
| Attempt 3 | 4 s | Yes | Consider lowering concurrency/downstream load |
| Attempt 4 | 8 s | Yes | Must not exceed max elapsed/attempts |
| Budget spent | Stop auto-retry | — | `FAILED`/DLQ, alert, investigate |

**Never retry an aborted PostgreSQL transaction** after a deadlock/statement error by re-issuing the statement inside the same transaction. Roll back first, then retry an appropriate transaction unit with an idempotent writer.

### 12.2. Which Errors Should Be Retried?

| Signal | Retryable? | What to Check |
|---|---|---|
| HTTP `429` from upstream | Bounded, honoring `Retry-After` | API idempotency and deadline |
| HTTP `503` from overload | Bounded/backoff; consider cutting concurrency | Recovering vs. prolonged outage |
| Hikari acquisition timeout | Never retry endlessly | Pending pool, long transactions, DB locks |
| PostgreSQL `40P01` deadlock | Usually yes, after rollback | Lock ordering, hot rows, bounded retries |
| PostgreSQL `40001` serialization failure | Usually yes, whole transaction | Isolation semantics |
| PostgreSQL `23505` unique violation | Depends on contract; never retry blindly | Valid duplicate vs. payload conflict |
| Invalid input data | No | Validate, quarantine/fail |
| Connection lost on `COMMIT` | Outcome may be unknown | Look up business key/reconcile before replaying |

### 12.3. Circuit Breakers and Admission

A circuit breaker can stop **opening new tasks** when downstream fails, giving it room to recover instead of piling on load. However:

- It does not replace a durable request ledger: breaker-rejected work must be retried by clients or persisted.
- An open breaker must never discard active `StepExecution`s.
- Half-open probes must be bounded—never let 100 workers probe at once.
- Close breakers on reliable signals to avoid flapping.

## 13. Deadlines, TTLs, and Queue SLOs: Delays Cannot Be Infinite

When an API returns `202`, a request might wait 2 seconds, 2 minutes, or 2 hours. Define clear **queue SLOs** and deadlines:

- **Queue wait p95/p99:** latency from accepted → execution started.
- **Age of oldest queued item:** oldest unclaimed request.
- **Time-to-completion:** client accepted → business outcome.
- **Deadline miss rate:** jobs no longer finishable before cutoff.
- **Expired count:** requests expiring while still `QUEUED`.

### 13.1. Broker TTLs Do Not Update Business Status Automatically

Message TTL expiration may drop/DLQ messages inside the broker, **without** updating `batch_requests.state` or `JobRepository`. Returning `202` and silently losing a message to TTL **breaks processing obligations** unless expiry is part of the API contract with explicit notifications.

In a durable DB queue, a sweeper can mark expired requests **only if not yet started**:

~~~sql
UPDATE batch_requests
SET state = 'EXPIRED',
    updated_at = now(),
    last_error_code = 'START_DEADLINE_EXCEEDED'
WHERE state = 'QUEUED'
  AND deadline_at IS NOT NULL
  AND deadline_at <= now()
RETURNING request_id;
~~~

If using a quota counter, `QUEUED → EXPIRED` transitions must release the queued slot **in the same transaction**. Notify callers/monitoring; never delete rows immediately such that client retries lose their receipts. A **start deadline** differs from a **completion deadline**, and overrunning `RUNNING` jobs needs its own policy.

### 13.2. Queueing Delay Cannot Be Reliably Estimated From Length Alone

Suppose 500 jobs are waiting and the system averages 50 jobs/minute. `500/50 = 10` minutes is only a **rough estimate when job sizes are uniform, capacity is constant, and priorities don't shift**. If one job runs 30 seconds and another runs 5 hours, pending count alone poorly represents backlog.

In production, track **estimated work units**, input bytes/rows, job types, tenant/priority, and historical service-time distributions. When deadlines cannot be guaranteed, return **no firm ETA** rather than promising "finishes in 10 minutes."

## 14. Fairness: Protecting Critical Tenants and Requests

A single cluster-wide FIFO queue can be monopolized by one tenant submitting massive jobs. A strict highest-priority-first queue can **starve** lower priorities indefinitely.

### Policies You Can Combine

- **Per-tenant active quota:** cap concurrent running jobs per tenant.
- **Per-tenant queued quota:** cap how much backlog one tenant may occupy.
- **Weighted fair scheduling:** allocate turns by tenant/class weights.
- **Aging:** boost long-waiting requests over time so they eventually run.
- **Reserved slots:** reserve capacity for critical operational/recovery jobs.
- **Deadline-aware selection:** prioritize jobs that can still finish, not solely by timestamp.

### Danger of Naive Priority Queues

~~~sql
ORDER BY priority DESC, available_at, created_at
~~~

An `ORDER BY` like this (used in section 9's claim query) can **starve low-priority requests** when high-priority work arrives continuously. Load-test across multiple tenants and priorities to decide whether aging or weighted fair queues are needed. Never crank up every request's `priority` expecting fairness to emerge automatically.

### Do Not Mix Business Urgency with Retry Attempts

A request retried five times is not automatically more urgent than a fresh request under business SLAs. If retries always jump to highest priority, a batch of poison jobs can consume all worker capacity. Enforce **retry budgets/poison handling** and separate retry queues where needed.

## 15. Overload Signals and Oscillation-Free Capacity Control

Never open/close admission based on a single metric. Read the **end-to-end flow from intake to output**:

| Signal | Likely Indicates | Misinterpretation Warning |
|---|---|---|
| `accepted_rate`, `rejected_rate` | Intake pressure, quotas | High `rejected_rate` during load tests is healthy if policy works |
| `queue_depth`, `oldest_queue_age` | Backlog buildup | Low depth with huge jobs can still be congested |
| `active_jobs`, `active_partitions` | Concurrent workload | High active count doesn't automatically mean DB saturation |
| `completed_unique_business_rate` | Useful throughput | `writeCount` may include duplicates/rollbacks |
| Hikari active/idle/pending, acquire p95 | Pool waits / connection holds | `active = max` with `pending = 0` can still be healthy |
| PostgreSQL `Lock`/`IO`/WAL waits | DB bottlenecks | Don't blame every slowdown on too few connections |
| Broker redelivery/queue age/DLQ | Backlog/retries/failures | ACK does not prove business commit |
| CPU/GC/memory, thread queues | Worker JVM pressure | Low CPU while threads wait on DB is still overload |
| p95/p99 job wall-time | Real SLA performance | Job sizes/tenant mix may have shifted |

### 15.1. Hysteresis and Cooldown

Suppose admission closes when Hikari pending ≥ 10 and reopens when pending ≤ 9. Oscillating between 9 and 10 causes **flapping**, triggering repeated client retry bursts. Instead:

~~~text
NORMAL
  if pending high + DB latency poor across several windows
  -> DEGRADED: lower active budget and tighten admission

DEGRADED
  if safely below threshold across multiple windows
  -> RAMP_UP: reopen gradually

RAMP_UP
  if throughput/latency stay stable
  -> NORMAL
  if pressure climbs
  -> DEGRADED
~~~

Use **separate entry and exit thresholds**, observation windows, and gradual ramp-ups. This is an **application policy**, not a built-in Spring Batch state machine. If multiple API pods decide independently, they can all reopen together and cause a burst; coordinate global admission budgets/feedback cleanly.

### 15.2. Adaptive Concurrency Does Not Suit Every Job Equally

Concurrency can adapt using p95 latency, pending waits, DB locks, and completed throughput. However, Spring Batch jobs vary widely in **duration**, so overly reactive controllers can abort/requeue jobs and add overhead. Prefer adjusting **new job admissions/launches** or upcoming partition dispatches rather than killing chunks mid-commit.

The goal is **protecting downstream and keeping queue wait predictable**, not maximizing active thread counts.

## 16. From Admission Decision to HTTP Response: Spring Boot Example

An API should decouple **admission policy** from the HTTP controller so rejection, acceptance, and idempotency can be tested without launching real batch jobs on the HTTP thread.

### 16.1. Explicitly Named Outcomes

~~~java
import java.util.UUID;

public record SubmitBatchRequest(
        String jobName, String snapshotKey) {}

public sealed interface AdmissionResult
        permits Accepted, Rejected, KeyConflict {}

public record Accepted(UUID requestId, String state)
        implements AdmissionResult {}

public record Rejected(
        int httpStatus, long retryAfterSeconds, String reason)
        implements AdmissionResult {}

public record KeyConflict(String reason)
        implements AdmissionResult {}

public interface DurableAdmissionService {
    AdmissionResult submit(
            String tenantId, String idempotencyKey,
            SubmitBatchRequest request);
}
~~~

Each public Java type above should live in **its own matching file**; they are grouped here for quick contract inspection. `DurableAdmissionService` is an interface with **no implementation yet**: production implementations must apply the transaction/ledger/atomic capacity reservation from section 8, handling duplicate fingerprints, expiry, and race conditions.

### 16.2. Controller Mapping Rejections and Accepted Receipts

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/batch-requests")
public class BatchRequestController {
    private final DurableAdmissionService admission;

    public BatchRequestController(DurableAdmissionService admission) {
        this.admission = admission;
    }

    @PostMapping
    public ResponseEntity<?> submit(
            @RequestHeader("X-Tenant-Id") String tenantId,
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody SubmitBatchRequest body) {

        AdmissionResult result = admission.submit(tenantId, key, body);
        if (result instanceof Accepted accepted) {
            URI statusLocation = URI.create(
                    "/batch-requests/" + accepted.requestId());
            Map<String, String> receipt = Map.of(
                    "requestId", accepted.requestId().toString(),
                    "state", accepted.state());
            if ("COMPLETED".equals(accepted.state())) {
                // Replay of an already-completed request: return current status.
                return ResponseEntity.ok()
                        .location(statusLocation)
                        .body(receipt);
            }
            return ResponseEntity.accepted()
                    .location(statusLocation)
                    .body(receipt);
        }
        if (result instanceof KeyConflict conflict) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(Map.of("code", "IDEMPOTENCY_KEY_CONFLICT",
                                 "message", conflict.reason()));
        }
        if (result instanceof Rejected rejected) {
            return ResponseEntity.status(rejected.httpStatus())
                    .header(HttpHeaders.RETRY_AFTER,
                            Long.toString(rejected.retryAfterSeconds()))
                    .body(Map.of("code", "CAPACITY_LIMIT",
                                 "message", rejected.reason()));
        }
        throw new IllegalStateException("Unsupported admission result");
    }
}
~~~

This is an **HTTP controller skeleton**, not a complete service: derive tenant identity from a **trusted security context** instead of blindly trusting a client-supplied `X-Tenant-Id` header, and validate `jobName`/`snapshotKey`, body size, request signatures, and quota configs. Restrict `Rejected.httpStatus` to valid HTTP codes (`429`/`503` per policy), and compute/validate non-negative `retryAfterSeconds` from policy. Never return `202` before the ledger transaction commits.

In this example, an already `COMPLETED` request returns `200 OK` with its existing receipt instead of pretending it is still queued; `QUEUED`/`RUNNING` states can still return `202` per contract. Depending on your API, a replayed `FAILED`/`EXPIRED` receipt might return `200` with status and error details rather than launching a fresh job on HTTP retry. Test every mapping against your idempotency policy.

### 16.3. Testable Without Launching Real Jobs

With the service decoupled, unit/controller tests can mock `DurableAdmissionService` to verify:

- `Accepted` returns `202`, `Location`, request ID/state.
- `Rejected(429, 30, ...)` returns `429` and `Retry-After: 30`.
- `Rejected(503, 10, ...)` returns `503` without creating a fake receipt.
- `KeyConflict` returns `409` without retrying like a capacity error.
- Requests missing an idempotency key fail validation.

Mock tests **do not** prove the server persisted to a durable queue or enforced strict quotas; run integration tests against PostgreSQL and multiple API instances later.

## 17. Unit Test Bounded Executor: Actually Reject When Full

Never rely on `Thread.sleep(100)` hoping the queue stays full: CI speed varies and causes flaky tests. Use latches to hold one task running, enqueue a second task, and verify the third submission is rejected.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class LocalTaskAdmissionTest {

    @Test
    void rejectsThirdTaskWhenOneRunsAndOneIsQueued()
            throws Exception {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.initialize();

        LocalTaskAdmission gate = new LocalTaskAdmission(executor, 2);
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            assertThat(gate.trySubmit(() -> {
                entered.countDown();
                try {
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test barrier timeout");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            })).isTrue();

            assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
            assertThat(gate.trySubmit(() -> {})).isTrue();
            assertThat(gate.trySubmit(() -> {})).isFalse();
        } finally {
            release.countDown();
            executor.shutdown();
        }
    }
}
~~~

This test assumes `LocalTaskAdmission` from section 7 is in scope. It tests **one JVM, one bounded executor**, not distributed admission. Add another test verifying permits release when a task throws, and another verifying that executor queue-full rejections even when the semaphore still has permits (mismatched config) cause **zero permit leaks**.

### 17.1. Why Overload Tests Must Verify Data Too

If a producer calls the API 1,000 times receiving 500 `202`s and 500 `429`s, tests must verify:

1. Exactly **500 receipts** committed to the ledger (under initial quota/capacity assumptions).
2. Zero receipts exist for `429`-rejected requests unless an earlier identical idempotency key existed.
3. Once dispatchers run, each receipt reaches exactly one **logical business outcome** or an explicit failed/expired state.
4. Zero orphaned `JobExecution`s exist unlinked from receipts.
5. After crash/restart, all 500 accepted requests remain discoverable and recoverable.

**Do not assert HTTP status alone:** a bug can return `202` before persisting, or return `429` after persisting and cause client retries to double-submit.

## 18. Testing Distributed Admission and Durable Delay

Use PostgreSQL Testcontainers or an equivalent staging DB with **real isolation levels and unique constraints**. For broker integrations, use your real transport or matching Testcontainers. In-memory tests miss races between two API pods.

### 18.1. Atomic Quota Race

Assume an empty queue with `max_queued=10`. Fire 50 concurrent API calls with **50 distinct idempotency keys** for the same tenant synchronized behind a barrier:

~~~text
Test input: 50 parallel requests
Capacity: 10 queued slots
Expected:
  10 new ACCEPTED receipts (if no consumer is claiming concurrently)
  40 capacity REJECTED responses
  queued_count = COUNT(batch_requests WHERE state='QUEUED') = 10
  0 accepted requests missing a ledger row
~~~

If dispatchers run concurrently, queue slots may free mid-test; in that case **do not hardcode expected accepted=10**. To test strict atomic admission, **pause dispatchers** so queue/DB state stays fixed. Separately test concurrent dispatcher claims alongside admissions to verify counter invariants.

### 18.2. Idempotency Race

Send 20 concurrent requests with **the same tenant, same idempotency key, and same payload**. Expected:

- **One** request ledger row exists.
- The same `requestId` returns to retries once accepted (even if an initial connection dropped and later lookups retrieve it).
- `queued_count` increments **at most once** per logical request.
- Zero duplicate `JobInstance`s are created from one HTTP idempotency key.

Repeat with the same key and a different payload: the outcome must be a **business conflict**, never a `202` for arbitrary work. Concurrent insert conflicts must be tested against a **real** unique constraint.

### 18.3. API Crashes at Each Boundary

| Fault Injection Point | Expectation |
|---|---|
| Before quota reservation | No new request accepted |
| After reservation, before INSERT/COMMIT | Both quota and request roll back; zero leaked slots |
| After INSERT, before COMMIT | Rollback; never confirm `202` |
| After COMMIT, before HTTP response | Caller retries same key and retrieves existing receipt |
| After COMMIT, before broker publish | Poller/outbox recovers and dispatches |
| After claim, before launch | Lease expiry/reconcile recovers without losing the request |
| Launch succeeds before saving `job_execution_id` | Finds existing `JobInstance` by identifying parameters; no duplicate launch |
| Worker commits business DB before metadata/ACK arrives | Writer is idempotent; replay is safe |
| Old owner continues after reclaim | Fencing/idempotency blocks double side effects |

**Explicitly verify whether faults fire before or after real COMMIT.** A crash during JDBC `executeBatch` differs from a crash after the DB confirmed `COMMIT`. Connection drops right at `COMMIT` can leave an **unknown outcome**; reconcile business keys rather than guessing from exceptions.

### 18.4. Queue Expiry and Retry Policy

Test that:

- `QUEUED` requests past `deadline_at` transition to `EXPIRED` and release quota once.
- `RUNNING` requests past deadline are not blindly auto-deleted from metadata.
- Poison requests do not retry endlessly; they reach `FAILED`/DLQ with clear alerts.
- Client retries after `429` with the same key do not create duplicates when an earlier attempt actually succeeded before losing its response.
- Worker crashes/reconnects never strand `CLAIMED` requests permanently.
- Continuous high-priority traffic never starves low-priority requests if fairness is required.

### 18.5. Race Between Two Dispatchers

Run two dispatchers concurrently claiming from a 100-request queue:

- Each claim token belongs to at most one valid owner at claim time.
- One request is never launched by two dispatchers as two logical jobs.
- `FOR UPDATE SKIP LOCKED` prevents duplicate claims within the transaction, yet **lease expiry or crashes between claim and launch still require recovery/fencing**.
- Correlate using `request_id`/`JobInstance`; broker message IDs are not business idempotency keys.
- Total accepted receipts vs. completed/failed/expired/cancelled ledger rows always satisfy verifiable invariants.

Never count only "100 messages sent"; reconcile **100 unique request IDs**, active `JobExecution`s, and business outputs, including after restarts.

## 19. Observability: Measuring Admission From Source to Outcome

A service can show a high `accepted_rate` while business throughput is zero because every request sits `QUEUED`. Therefore monitor **intake, queues, active runs, downstream health, and completions** on one timeline.

### 19.1. Minimum Metric Set

| Metric | Unit | Question Answered |
|---|---|---|
| `admission.requests.accepted` | requests/s | Is the API admitting new processing obligations? |
| `admission.requests.rejected` with `reason` | requests/s | Rejected for tenant quota, global overload, or deadline? |
| `admission.duplicate_replayed` | requests/s | How often do clients retry the same idempotency key? |
| `batch.queue.depth` | requests | How much accepted work is still waiting? |
| `batch.queue.oldest_age` | seconds | How long has the oldest queued request waited? |
| `batch.queue.wait` p50/p95/p99 | seconds | How long from accepted → execution started? |
| `batch.active.jobs/partitions` | count | How many executions are consuming resources? |
| `batch.completed.business_keys` | unique keys/s | How many valid business results committed? |
| `batch.retry.rate` / `dead_letter.count` | attempts, messages | Are failures amplifying load? |
| `batch.deadline_miss` | requests/s or ratio | How many requests expired before running? |
| Hikari `active/idle/pending/acquire_p95` | connections, ms | Is the DB pool congested or healthy? |
| Broker `redelivery/queue_age/consumer_count` | messages, seconds | Are consumers lagging on messages? |
| DB lock/WAL/IO/CPU | DB metrics | Which resource is the bottleneck? |

### 19.2. Read-Only Ledger Query

~~~sql
WITH counts AS (
    SELECT
        count(*) FILTER (WHERE state = 'QUEUED') AS queued,
        count(*) FILTER (WHERE state = 'CLAIMED') AS claimed,
        count(*) FILTER (WHERE state = 'RUNNING') AS running,
        count(*) FILTER (WHERE state = 'FAILED') AS failed,
        count(*) FILTER (WHERE state = 'EXPIRED') AS expired,
        min(created_at) FILTER (WHERE state = 'QUEUED')
            AS oldest_queued_created_at
    FROM batch_requests
)
SELECT queued, claimed, running, failed, expired,
       EXTRACT(EPOCH FROM (now() - oldest_queued_created_at))
           AS oldest_queued_age_seconds
FROM counts;
~~~

When zero requests are `QUEUED`, `oldest_queued_age_seconds` is `NULL`; dashboards should render "no queued items" instead of converting it to a misleading negative or zero latency. This query illustrates a **full-table scan**; at scale, use dedicated metrics, counters, indexes, and reconciliation instead of scanning a million-row ledger every second.

### 19.3. Inspecting Metadata and Business Outcomes

When a ledger row stays `RUNNING` too long, inspect which `JobExecution` `job_execution_id` points to and whether its `StepExecution`/partitions are still active or failed. Compare that against the business DB output.

**Never use `writeCount` to claim that many new rows committed** if the writer runs `ON CONFLICT DO NOTHING` or chunks retried. For jobs requiring strict correctness, reconcile unique business keys and checksums/aggregates against an immutable snapshot.

### 19.4. Controlled-Cardinality Tags

Tag time-series metrics with `jobName`, `workerRole`, `tenantTier` (if bounded), `errorCategory`, and `poolName`. Granular IDs like `requestId`, `jobExecutionId`, and `partitionName` belong in structured logs/traces; never let every request create a new time-series label retained for months.

**Distinguish queue age from execution latency:** queues can grow even when each job runs quickly if slots are scarce; or queues may sit nearly empty while a single job drags on forever. Alert on both separately.

## 20. Capacity Planning: Sizing Admitted Work From SLOs

Suppose a fairly uniform job type completes **6 jobs/minute** at safe concurrency, and new jobs have a 15-minute start deadline. With 120 jobs already waiting, a rough FIFO estimate is:

\[
W_{\mathrm{queue}}\approx\frac{120}{6}=20\ \mathrm{minutes}
\]

Without adding sustainable capacity, **continuing to accept into a 15-minute-SLO queue is dishonest**. You can reject, prioritize, shift workloads to another window, or inform callers the deadline cannot be met.

### 20.1. Why Not Hardcode a Permanent "maxQueue=1,000"?

Effective queue capacity also depends on:

- Whether each request takes 1 second or 1 hour.
- Input bytes/records/partition skew and SQL complexity.
- Ready worker/pod counts, DB capacity, and resource budgets.
- Error/retry/poison-job rates.
- Deadlines and per-tenant fairness.
- Queue/storage cost and receipt retention periods.

A practical policy may bound **both request count and estimated work units**. When estimates are uncertain, err on the side of caution and monitor drift between estimated and actual service times.

### 20.2. Separate Three Shedding States

| Policy | Meaning | Effect |
|---|---|---|
| **Stop admission** | Refuse new requests | Clients receive `429`/`503`; already-accepted requests remain |
| **Pause dispatch** | Stop launching new jobs from queue | Queue stays/grows; active jobs keep running |
| **Gracefully drain** | No new intake/dispatch; let active jobs/chunks finish | Supports deploys/shutdowns, requiring timeouts and checkpoints |

During a PostgreSQL outage, you may need to pause dispatch first to stop generating errors; if the durable request ledger itself lives in that same PostgreSQL and cannot be written, the API **cannot durably accept** and must reject/`503`. Never return `202` promising "we'll save it later" when durable persistence itself is down.

### 20.3. What Information Do API Clients and Operators Need?

A status endpoint/response should expose:

~~~text
requestId: logical request ID
state: QUEUED / RUNNING / COMPLETED / FAILED / EXPIRED
acceptedAt: when server durably accepted it
startedAt: when the job actually started (if applicable)
completedAt: when final outcome occurred (if applicable)
retryable: whether to re-submit, and with which key
errorCategory: failure category without leaking secrets
jobExecutionId: debugging reference if authorized
~~~

**Never publish a confident ETA derived from queue position alone** without a reliable service-time model. For sensitive workloads, restrict status endpoints so callers view only receipts belonging to their authorized tenant/identity.

## 21. Production Runbook When Rejections or Delays Spike

### Step 1 — Locate the Overload

Inspect `accepted_rate`, `rejected_rate` by reason, queue depth/oldest age, active jobs/partitions, DB pools, broker age, business completion rate, and job wall-clock time. Confirm whether it is a **load spike**, **DB slowdown**, **worker shortage**, **broker outage**, **metadata issue**, or **poison retries**.

### Step 2 — Audit Accepted Obligations

Query durable ledger rows in `QUEUED`/`CLAIMED`/`RUNNING`; cross-check broker messages and `JobRepository`. Never wipe queues or flip `status=COMPLETED` by hand. Separate:

- Requests **not accepted** (`429`/`503`, no receipt).
- Requests **accepted but not launched** (`QUEUED`).
- Requests **claimed with unclear launch status** (`CLAIMED`).
- Requests **running or finished** per `JobRepository` (`RUNNING`/completed/failed).

### Step 3 — Check Quota Coordination

If the queue is empty yet the API still rejects, check whether quota counters drifted from the ledger. If the queue exceeded its cap, check whether atomic reservation was bypassed or a transaction released slots wrongly. Counter bugs require **controlled reconciliation** against DB state, never running `UPDATE queued_count=0` while pending requests still exist.

### Step 4 — Shed Load Safely

Lower active concurrency/consumer prefetch or pause new dispatch per policy; let committing jobs finish or roll back. If clients keep retrying `429`/`503`, return backoff/`Retry-After` guidance to avoid retry storms. Never blindly enlarge Hikari pools while DB locks/WAL are saturated.

### Step 5 — Find the Downstream Bottleneck

- High `Hikari pending`: check connection hold times, long transactions, cursors, `REQUIRES_NEW`.
- PostgreSQL `Lock` waits: identify hot rows and blocking transactions; shorten transactions or partition write ownership.
- High WAL/IO/CPU: optimize writer SQL, chunk sizes, indexes, pool/concurrency.
- Broker queue age rising while DB is idle: check consumer registrations, routing, auth, and worker startup.
- High worker CPU/GC: optimize processors, reduce parallelism, or scale resources per benchmarks.
- Slow `JobRepository` metadata: measure DB connections/locking and partition update frequency; never drop metadata just for speed.

### Step 6 — Stop Retry Storms and Poison Queues

Enforce max attempts, backoff/jitter, DLQ/`FAILED` states, and alerts for permanent errors. Data validation errors must never retry endlessly; deadlocks and transient retries require rollbacks and idempotency. Keep continuously failing requests from monopolizing the worker pool.

### Step 7 — Reconcile Crashes/Leases and Restart the Right Job

For expired `CLAIMED` leases, verify whether the prior dispatcher already launched a `JobExecution` before reclaiming. For `RUNNING` jobs whose worker died, inspect `StepExecution`/`JobInstance` and stale worker ownership; use Spring Batch restart keeping identifying parameters and input snapshots intact. Never relaunch as a brand-new job with a random `run.id`.

### Step 8 — Reopen Admission Gradually

After downstream recovers, drain the queue with budgeted workers; step admission back up while monitoring DB locks/WAL/pools, oldest queue age, and completion rates. Use hysteresis/cooldowns so clients and workers do not surge together.

### Step 9 — Reconcile and Report to Callers

Verify **unique business keys, checksums/business totals, and ledger state** for every accepted request. For expired/rejected/failed requests, return clear statuses and notifications to operators/clients. Never report `202` counts or broker ACKs as job completion rates.

### Step 10 — Add Regression Tests and Update Capacity Plans

Record root cause, request rates, service capacity, p95 queue wait, retry counts, counter drift, and DB/broker bottlenecks; add tests reproducing the incident. Update tenant/global limits and scaling rules (including rolling surges) rather than raising timeouts to hide symptoms.

## 22. Reject/Delay Test Matrix Before Production

| Scenario | Setup | Pass Criteria |
|---|---|---|
| Bounded local executor | 1 running, 1 queued, 3rd request | Rejects immediately; zero permit leaks |
| Strict quota | 50 concurrent API calls, queue max 10, dispatcher paused | At most 10 newly accepted receipts |
| Duplicate same key/payload | 20 racing calls | One ledger row and one quota reservation |
| Duplicate same key, different payload | Reused key | `409`/business conflict; no hidden data corruption |
| Queue full | Verified at cap | `429`/`503` per policy; no new obligation persisted |
| API crash before COMMIT | Kill staging process | Request and reservation roll back together |
| API crash after COMMIT | Drop HTTP response | Client retries same key and gets existing receipt |
| DB commit then lost broker publish | Sever relay | Poller/outbox recovers without dropping request |
| Two dispatchers claiming together | 100 queued rows | Zero duplicate claims at transaction boundary |
| Lease expires while manager lives | Artificial delay past lease | Zero duplicate launches violating contract |
| Stale worker after reclaim | Old worker returns | Side effects are idempotent/fenced |
| Broker redelivery | Kill consumer before ACK | Same logical work; zero duplicate outputs |
| Poison job | Permanently failing payload | Bounded attempts, `FAILED`/DLQ, and alerts |
| Pre-start deadline missed | Request waits past cutoff | `EXPIRED` with notification and quota released |
| Deadline missed while `RUNNING` | Long-running job | Follows explicit policy; never deletes metadata recklessly |
| Hikari pool exhausted | High worker concurrency | Backpressure kicks in; retry storm contained |
| DB row-lock contention | Multiple writers hit hot key | Throttles root cause; outputs remain valid |
| Tenant fairness | Tenant A bursts while B has few jobs | B is not starved if fairness contract requires |
| Rolling deploy | Old and new pods coexist | DB connection/active budgets stay unbroken |
| Worker restart | Job commits before ACK then crashes | Replays cleanly from checkpoint; business idempotent |
| Long soak | Arrival > service rate for minutes | Queue budgets/deadlines hold; zero OOM |
| Recovery ramp | Overload → stable | No flapping or thundering herd |

### Particularly Dangerous Anti-Patterns

- Returning `202` when requests sit only in a `ConcurrentLinkedQueue` or in-memory executor.
- Returning `429` **after already persisting** a request without returning its receipt on client retry.
- Using `SELECT count(*)` + `INSERT` across multiple API pods to claim a strict global queue cap.
- Using `CallerRunsPolicy` on HTTP/manager threads without understanding transaction/latency effects.
- Sleeping inside a transaction or broker listener to "shed load."
- ACKing a broker before durable handoff when the executor can still reject the task.
- Tying quota permits to **dispatch time** when jobs run asynchronously for hours.
- Generating a fresh `run.id` on every HTTP retry, splitting one logical request into multiple `JobInstance`s.
- Treating message TTL/DLQ as automatic business completion/expiration.
- Failing to clean up `CLAIMED` rows after crashes or auto-reclaiming `RUNNING` without checking old workers.
- Opening/closing admission every second on a single metric lacking hysteresis.
- Dropping business unique keys or lowering durability to boost throughput during incidents.

## 23. Design and Operations Checklist

- [ ] Distinguished **unaccepted rejection** from **durably accepted delay**.
- [ ] `202 Accepted` returns only after request/receipt commits or durable handoff succeeds per contract.
- [ ] Clients supply stable idempotency keys; same key with different payload is detected.
- [ ] API emits proper `429`/`503`/`Retry-After` with retry budgets and jitter.
- [ ] HTTP retries never spawn new `JobInstance`s via timestamps or random `run.id`s.
- [ ] Separated rate limits, active execution budgets, in-flight messages, and durable queue capacities.
- [ ] Across multi-pod deployments, strict capacities/quotas update **atomically on a shared coordinator**.
- [ ] Queues enforce max size/work units, age SLOs, deadlines, expiry policies, and failure visibility.
- [ ] Tenant/priority fairness exists when diverse workloads share worker pools.
- [ ] Dispatchers claim in short transactions; never hold DB locks while batch jobs run.
- [ ] `SKIP LOCKED` is used only for recoverable queues/claims, never silently skipping business inputs needing reconciliation.
- [ ] Claim/lease/reclaim handles stale owners; fencing is checked where side effects occur if needed.
- [ ] Quota counters release exactly once with a reconciliation procedure.
- [ ] Broker durability, persistence, ACKs, retries, DLQs, and TTL contracts are tested.
- [ ] Worker executors/queues are bounded; never sleep inside DB transactions to delay work.
- [ ] Remote partitioning preserves shared `JobRepository`, partition names, and `StepExecution` correlation under overload.
- [ ] Remote chunking bounds in-flight chunks; manager readers do not bloat buffers unboundedly.
- [ ] Multi-threaded steps verify reader/writer thread safety; `@StepScope` is not mistaken for per-thread.
- [ ] Business writers are idempotent; duplicate requests/ACKs produce no unauthorized side effects.
- [ ] Retries have backoff, jitter, max attempts, and transient vs. permanent error classification.
- [ ] Hikari business/metadata pools, PostgreSQL locks/WAL/IO, and broker queue age are measured.
- [ ] Worker CPU is never the sole metric driving scaling or admission decisions.
- [ ] Controller/readiness/status endpoints never leak secrets or cross-tenant data.
- [ ] Metrics track accepted/rejected, queued/claimed/running, oldest age, and completed unique business rates.
- [ ] Admission controller enforces hysteresis/cooldowns and controlled recovery ramps.
- [ ] Tested crashes right before/after DB commits, publishes, and HTTP responses.
- [ ] Tested concurrent duplicate idempotency keys and strict capacity races against a real DB.
- [ ] Ran long soak tests with arrival > capacity confirming zero OOM or lost requests.
- [ ] Runbooks cover counter drift, orphaned leases, stale workers, and unknown commit outcomes.
- [ ] Post-restart reconciliation validates business outputs via unique keys/checksums, not `writeCount` alone.

## 24. Hands-On Exercises

### Exercise 1 — Choosing Between Reject and Delay

A system sustains 30 batch requests/minute steadily. A tenant sends 600 requests over two minutes, each needing to start within 10 minutes of acceptance. Do the following:

1. Estimate the backlog if all 600 requests are accepted.
2. Propose an immediate-reject vs. durable-delay policy with max queue and deadlines.
3. Specify HTTP statuses/`Retry-After` and required receipt fields.
4. Explain why raising queue capacity alone does not increase service capacity.

**Hint:** Distinguish **start deadline** from **completion deadline**; a batch request may run for many minutes after starting before finishing.

### Exercise 2 — Bounded Executor and Race Test

Use `LocalTaskAdmission` from section 7 with an executor of 2 running threads, queue of 3 tasks, and a max-in-flight semaphore of 5. Hold two tasks running with `CountDownLatch`, enqueue three more, and assert the sixth task is rejected **immediately** without blocking. Make one task throw an exception and verify its permit is released.

### Exercise 3 — HTTP 202 After Durable Commit

Implement `DurableAdmissionService` on PostgreSQL. On receiving a new request:

- Validate tenant/idempotency key and canonical payload.
- Check duplicate keys: identical payload returns the existing receipt; different payload returns a conflict.
- Reserve a strict queue slot and insert into `batch_requests` **in the same transaction**.
- Return `202` only after `COMMIT`.
- When quota is full, return `429`/`503` without creating an accepted receipt.

Inject crashes after `INSERT` before `COMMIT`, and after `COMMIT` before HTTP response. For both, prove client retries with the same key neither lose nor duplicate the logical request.

### Exercise 4 — Atomic Queue Capacity Across Multiple API Pods

On staging PostgreSQL, set max capacity to 10 and pause all dispatchers. Fire 50 concurrent HTTP requests with unique keys and assert **at most 10 accepted** with quota count matching `QUEUED` rows. Then start two dispatchers claiming concurrently alongside 50 more submissions; verify invariants hold even while queued slots are freed.

### Exercise 5 — Claims, Leases, and Stale Owners

Use section 9's `FOR UPDATE SKIP LOCKED` query with two dispatchers. Have dispatcher A claim a row and crash before launch; verify lease expiry/reconcilers recover the work. Next, simulate dispatcher A **losing network connectivity without dying** while B reclaims and launches; add `claim_token`/`JobInstance` checks and business idempotency so two conflicting side effects never occur.

### Exercise 6 — Retry-After and Jitter

A client receives `429 Retry-After: 30` when submitting a request with idempotency key K. Write a retry policy with max attempts, max elapsed time, and jitter without minting a new K each attempt. When the API returns `503` during a PostgreSQL outage, retry boundedly; when it returns `409` because K was reused for a different payload, **never retry** as an overload error.

### Exercise 7 — Congested Remote Partitioning

A manager creates 32 partitions, the broker holds 32 messages, the worker pool allows only 4 concurrent partitions, and PostgreSQL Hikari business pool max is 8/pod. Design in-flight/prefetch bounds and compute the DB budget when scaling from 4 → 12 pods. Contrast with letting the manager dispatch everything while workers ACK before executing.

**Requirement:** Never abandon a `StepExecution` if a worker executor rejects a task; recover cleanly from broker/ledger/metadata.

### Exercise 8 — Long Waits and Deadlines

A queue holds 300 accepted requests; several have passed `deadline_at` while still `QUEUED`. Write a sweeper transitioning only eligible requests to `EXPIRED`, releasing quota exactly once, and keeping receipts queryable. Explain why the same SQL must never automatically delete `RUNNING` jobs.

### Exercise 9 — Priority Starvation

Have tenant A continuously send priority-10 requests while tenant B has 100 priority-1 requests. Use `ORDER BY priority DESC` in the claim query to reproduce indefinite starvation of B under sufficient load. Design weighted fair scheduling or aging and verify queue-age SLOs for both tenants.

### Exercise 10 — Adaptive Backpressure

On staging, instrument Hikari pending, DB transaction p95, and completed business rate. Ramp load across 1 → 4 → 8 → 16 workers; identify where throughput stops rising while pending/locks climb. Design a `NORMAL → DEGRADED → RAMP_UP` state machine with distinct entry/exit thresholds and cooldowns. Verify zero flapping when metrics hover near thresholds.

### Exercise 11 — Broker Outage After Acceptance

The API saves a request and returns `202`, yet the broker is down for 10 minutes. Compare **API publishing directly after COMMIT** against a **transactional outbox / DB dispatcher**. Kill the API process before publish and prove the chosen approach recovers without dropping accepted requests.

### Exercise 12 — Real Incident Runbook

After autoscaling from 6 → 18 worker pods, a system logs:

~~~text
HikariPool - Connection is not available, request timed out
Broker oldest_queue_age = 27m
PostgreSQL wait_event_type = Lock
Retry requests/s rising rapidly
HTTP 202 still returned for every request
~~~

Write a runbook identifying **accepted obligations**, blockers/connection budgets, stop-admission/pause-dispatch policies, concurrency reduction, and retry storms. After recovery, restart the same `JobInstance` and reconcile **business key sets**. Explain why raising `maximumPoolSize` or returning `202` to everything is not a general fix.

### Self-Check

- How do rejecting a request and delaying a request differ in obligations?
- When is HTTP `429` more appropriate than `503`?
- Why does `202 Accepted` not prove `JobExecution.COMPLETED`?
- Why doesn't `SELECT count(*)` followed by `INSERT` enforce a strict quota across multiple pods?
- Why doesn't one semaphore per JVM create a cluster-wide limit?
- Why doesn't a broker ACK prove a business commit?
- Should `FOR UPDATE SKIP LOCKED` be used to skip records in a full reconciliation job?
- Why doesn't lease expiry prove an old worker died?
- When can `CallerRunsPolicy` push overload back onto HTTP/manager threads?
- Why do retries after a connection drop on `COMMIT` require idempotency/reconciliation?
- How do you measure queue SLOs when both tiny and huge jobs coexist?
- How do you distinguish ledger `QUEUED`/`RUNNING` states from Spring Batch `BatchStatus`?

## 25. Summary

**Rejecting or delaying new requests** is a decision **about processing obligations and resource budgets**, not merely picking a queue or bumping thread counts.

- **Reject:** when the system cannot take on work, return clear status (`429`/`503` with retry guidance); never create fake accepted obligations.
- **Durable delay:** once promised, persist receipts/queues durably, keep them queryable, and enforce idempotency, deadlines, dispatcher recovery, leases/fencing, and monitoring.
- **Multi-layer backpressure:** throttle API/schedulers, manager job/partition dispatches, broker in-flight counts, worker executors, and databases based on **real capacity**, not a single CPU metric or `gridSize`.
- **Recovery:** the same logical request must resolve to the same `JobInstance`/business effect; crashes before/after commit, lost ACKs, and stale workers must never lose or duplicate data.
- **Verification:** measure accepted/rejected rates, queue age, completed unique business rates, and Hikari/DB pressure; test strict quota races, sustained overload, retry storms, broker outages, and restarts.

Once resources saturate, **explicitly rejecting or deferring work in a controlled, recoverable way** lets the system complete more *correct* work than accepting infinitely and leaving every worker waiting and retrying. The ultimate goal is **sustained throughput, SLO-bounded latency, and accurate data across every rerun**.
