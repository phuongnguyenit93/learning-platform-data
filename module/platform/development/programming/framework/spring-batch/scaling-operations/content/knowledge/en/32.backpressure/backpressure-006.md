# Pausing When Downstream Is Overloaded in Spring Batch

A Spring Batch job processes 8 million records within a 2-hour window. The manager splits data into 40 partitions, with 12 workers running concurrently and each worker calling a scoring service before writing results. When the downstream service's latency jumps from 100 ms to 5 seconds and returns HTTP 429, the 12 workers keep reading items, holding transactions and JDBC connections while waiting; retries climb, the pool runs out of connections, and the entire job ends **FAILED**. Operations clicks "Pause", yet the implementation merely calls `Thread.sleep(30000)` inside `ItemProcessor`. Throughput drops to near zero while database locks and worker threads remain held.

The problem is not just *when* to pause: **a pause must sit at the right boundary, have observable state, and provide a safe resume path**. In Spring Batch, `JobOperator.stop(...)` exists to **request a controlled stop of a `JobExecution`**; it is not an invisible throttle button inside a chunk transaction. For Kafka/Rabbit listeners or outbox dispatchers, "pause" carries yet another meaning. Mixing these meanings easily drops work, replays messages, or breaks checkpoints.

The lesson **"Pausing When Downstream Is Overloaded"** belongs to the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, aimed at scaling Spring Batch for large datasets via multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, preserving retry/restart semantics, and operating within real resource constraints.

Examples use Spring Batch **5.2.x**, Spring Framework **6.x**, Java **17+**, and, in messaging sections, corresponding Spring Kafka/Spring AMQP APIs. Illustrative code shows only the essential components; infrastructure beans, schemas, and operator security must be added for production systems. **No single API guarantees an "instant pause" or "exactly-once."**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **backpressure, throttling, pause, drain, graceful stop, retry, restart**, and **circuit breakers**.
2. Identify downstream overload using metrics: 429/503s, timeouts, p95/p99, pending/active permits, connection pools, queue lag, and committed throughput.
3. Choose where to **stop admitting new work** instead of sleeping inside `ItemReader`/`ItemProcessor`/`ItemWriter` while holding transactions.
4. Explain `JobOperator.stop(executionId)`, `STOPPING`/`STOPPED` states, and `restart(executionId)` in Spring Batch 5.2.
5. Design pause/resume with **hysteresis, cooldown, minimum dwell time**, and an owner-tracked admission controller.
6. Separate limits for **concurrency**, **requests/s**, **retry budgets**, and **backlog/queue capacity**.
7. Configure Kafka listener pause/resume while keeping polling/heartbeats alive; understand Rabbit listener stop/start and unacked messages.
8. Keep work durable when stopping remote chunking/partitioning, handling lost ACKs/replies and stale workers.
9. Run HTTP calls outside JDBC transactions when needed, with deadlines, idempotency keys, and outbox/inbox patterns.
10. Measure recovery and run crash tests to prove a pause neither duplicates nor misses business effects.
11. Build an operational runbook to pause, drain, and resume verifiably instead of restarting the whole job blindly.
12. Evaluate SLAs based on **pause time + drain + backlog catch-up + reconciliation**.

## 2. Pause Is Not a Single Mechanism

| Mechanism | Meaning | In-Flight Work | When to Use |
| --- | --- | --- | --- |
| **Throttle / rate limit** | Reduces intake or requests/s | Usually allowed to complete | Downstream is slow but still has capacity |
| **Pause admission** | Stops admitting **new work** | Lets in-flight work drain or finish within bounds | Backlog/429s climb; need to stop adding load |
| **Pause consumer** | Listener stops receiving records from broker | Depends on container, ack/offset/prefetch | Kafka/Rabbit-driven ingestion |
| **Drain** | Waits for accepted work to finish or hit timeout | Still processes existing work | Before stop/redeploy/ownership handoff |
| **Graceful stop Job** | Asks Spring Batch to stop at a safe boundary | Does not arbitrarily abort active user code | Finite batch jobs needing checkpoint restart |
| **Circuit breaker OPEN** | Blocks new calls to a failing dependency | In-flight calls follow policy | Shed load when failure rate crosses threshold |
| **Retry with backoff** | Retries a failed operation | May hold a worker slot | Transient errors with a bounded budget |
| **Hard kill JVM/pod** | Forcibly terminates the process | Unfinished work is cut off | Last resort only; requires recovery |

**Pause** in this lesson is a **coordination state**, not `Thread.sleep()`. Depending on the architecture, a pause command does one of two things: **stop emitting/accepting additional work**, or **request a controlled Step stop followed by a later restart**.

### 2.1. Three Control Planes That Must Stay Separate

- **Job-level:** stop a finite `JobExecution` via `JobOperator`, wait for `STOPPED`, then restart **the same `JobInstance`**.
- **Queue/listener-level:** pause consumers or lower prefetch/concurrency so the broker holds backlog safely without losing offsets/ACKs.
- **Service/HTTP-level:** admission gates, rate limiters, circuit breakers, and retry budgets so requests are not sent when a dependency lacks capacity.

An organization may use all three planes. However, **pausing a Kafka listener does not automatically pause an already-running Spring Batch job**; likewise, `JobOperator.stop` does not automatically suspend an independent Spring Kafka consumer.

### 2.2. Coordination Diagram

~~~mermaid
flowchart TD
    S["Scheduler / Operator"] --> PA["Pause Policy Controller"]
    PA --> A["Admission Gate"]
    PA --> J["Spring Batch JobOperator"]
    PA --> K["Kafka / Rabbit Listener Control"]
    A --> Q["Durable Backlog / Snapshot Manifest"]
    Q --> W["Worker / Partition / Chunk"]
    W --> D["Downstream HTTP / DB / Broker"]
    D --> M["Error rate + p99 + queue/pool metrics"]
    M --> PA
    J --> R[("JobRepository")]
    K --> Q
    R --> W
    PA --> O["Audit reason + epoch + TTL + resume owner"]
~~~

Key point: **one controller must have clear boundaries of responsibility**, without silently interfering in every Step. Job-level and middleware-level actions must be coordinated according to each technology's semantics.

## 3. Why Stop Upstream Before Downstream Collapses?

Suppose a manager intakes 400 items/s while downstream can steadily commit only 100 items/s. After 15 minutes:

\[
\Delta Q \approx (400-100)\times 900 = 270{,}000\ \text{items}.
\]

This is a simplified backlog model assuming durable work storage and steady rates. If those 270,000 items sit only in an in-memory executor queue, a crash can lose task references; if they sit in a broker, manifest, or DB work table, recovery is possible per protocol.

When downstream slows down and upstream keeps admitting work:

1. In-flight work and queue age rise.
2. Workers hold more JDBC connections, HTTP sockets, and memory.
3. Timeouts, 429s, and 503s emerge.
4. Retries amplify real load (retry amplification), slowing downstream recovery even more.
5. Some workers roll back; `JobRepository` metadata and broker ACKs/replies suffer added contention.
6. SLA deadlines are missed without recovery headroom.

**Backpressure is a feedback loop that gives downstream room to recover.** Optimizing for "maximum items read" while "items committed" does not grow only keeps the system busier.

### 3.1. Which Signals Belong in the Decision?

| Signal | Likely Meaning | Insufficient to Conclude |
| --- | --- | --- |
| HTTP `429` + `Retry-After` | Quota/rate exceeded or throttled | Downstream is completely broken |
| HTTP `503` | Service temporarily unavailable/overloaded | Every request is safe to retry |
| p99 jumps from 100 ms to 5 s | Sharp spike in tail latency | Cause is definitely network |
| Request timeouts climb | Slow/unreachable dependency | Request definitely never ran at target |
| Hikari `pending` rises | Workers waiting for JDBC connections | Just enlarging the pool fixes it |
| Broker `unacked` rises | Messages held by consumers | Business writes have committed |
| Queue age climbs | Backlog is not draining fast enough | Only adding pods will help |
| Job `rollbackCount` rises | Frequent chunk transaction rollbacks | All rollbacks come from the same downstream |
| Committed items/s drops | Useful throughput falls | CPU is the bottleneck |

Combine signals from **downstream + producer + business success rate**; a single metric can trigger false positives and unnecessary pauses.

## 4. Where Should the Pause Gate Sit?

**Rule:** pause at **the admission boundary before expensive resources are acquired**, never inside an unbounded wait loop within a chunk transaction.

| Pause Point | Pros | Risks |
| --- | --- | --- |
| **Before scheduler/`JobLauncher`** | Never starts new Jobs; simple to enforce | Does not affect an already-running Job |
| **Before partition dispatch** | Stops emitting additional partition work | Hard to "pull back" tasks already submitted locally by manager |
| **Before broker consume/poll** | Backlog stays in broker rather than heap | Must maintain heartbeats/ACKs/liveness |
| **Before HTTP phase outside DB TX** | Does not hold JDBC connections while waiting | Requires durable state between DB and network |
| **Between finite batch executions** | Restarts cleanly from `JobRepository` checkpoint | Not an instant mid-chunk pause |
| **Inside chunk `ItemProcessor`** | Easy to write | Can hold DB transactions/connections/locks while waiting |
| **After DB write, before checkpoint** | Almost zero benefit | Widens crash window and lock hold times; avoid |

### 4.1. Anti-Pattern: Sleeping Inside a Chunk Transaction

~~~java
// ANTI-PATTERN: ItemProcessor runs inside a chunk transaction
public ScoredRow process(SourceRow item) throws Exception {
    while (downstreamIsOverloaded()) {
        Thread.sleep(5_000);
    }
    return scoreClient.score(item);
}
~~~

This is **not** a safe pause: the chunk transaction may be open, pooled resources are checked out, and the worker thread is blocked. If all 40 workers sleep, they can exhaust the pool or fail to respond promptly to stop signals.

### 4.2. Pattern: Pausing an Out-of-Transaction Phase

~~~text
Short TX #1:
  claim workId + generation token (if needed)
  COMMIT

NO JDBC TX:
  check gate/permit before HTTP request
  if PAUSED: leave work in durable PENDING/DEFERRED state
  else: call downstream with timeout + stable idempotency key

Short TX #2:
  persist response (validate generation token)
  COMMIT

Batch:
  read immutable READY snapshot, chunk write DB, checkpoint
~~~

This is **workflow/eventual consistency**, not a single monolithic transaction. It needs TTLs, lease renewal/fencing, and reconciliation if a process dies between claim and persist. The vital gain is that while waiting for permits, **no JDBC transaction is held**.

## 5. Choosing a Mechanism by Spring Batch Architecture

| Architecture | Usable Pause Approach | Special Care Needed |
| --- | --- | --- |
| Finite single-threaded chunk step | Request `JobOperator.stop`, wait for `STOPPED`, restart | Does not interrupt user code instantly; checkpoints/readers |
| Multi-threaded step | Graceful stop + bounded executor/admission | Multiple chunks in-flight; reader/writer thread-safety |
| Parallel steps | Coordinate JobExecution-wide stop; per-flow admission if custom-built | Each Step has its own state; drain duration |
| Local partitioning | Stop manager/job; preserve partition plan/`ExecutionContext` | `TaskExecutor` may already have queued many worker tasks |
| Remote partitioning | Stop/throttle dispatch at handler/controller; worker liveness | Stopping manager does not guarantee all remote workers stopped |
| Remote chunking | Stop emitting chunk requests; align broker backlog/ACKs | Manager reader checkpoint differs from worker business commits |
| Kafka-driven ingestion | Listener container `pause()/resume()` | Poll/heartbeat/offset/consumer groups |
| RabbitMQ-driven ingestion | Stop/start listener container or shrink consumer concurrency | Prefetched/unacked messages and requeue policy |
| Durable outbox dispatcher | Stop claiming/publishing new work; keep pending rows | Never touch already-committed business transactions |

A Step setup may **technically support stop/restart** without having an instant pause button. Never display `PAUSED` for a `JobExecution` the moment `stop` is requested; label it **pause requested / stopping** until `JobRepository` confirms the qualifying status.

## 6. JobOperator.stop Is Not an In-Memory Pause/Resume

In Spring Batch 5.2, `JobOperator.stop(long executionId)` **sends a stop signal** to a running `JobExecution`. It is a cooperative request, not an immediate thread-kill command.

Operational example:

~~~java
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.stereotype.Service;

@Service
public class BatchStopService {

    private final JobOperator jobOperator;

    public BatchStopService(JobOperator jobOperator) {
        this.jobOperator = jobOperator;
    }

    public boolean requestStop(long executionId) throws Exception {
        // Only reports that the stop request was accepted.
        // Do NOT claim JobExecution is STOPPED here.
        return jobOperator.stop(executionId);
    }

    public long restartStoppedOrFailed(long executionId)
            throws Exception {
        // Call only after verifying status and recovery policy.
        // Restarts the existing JobInstance without a new identifying run.id.
        return jobOperator.restart(executionId);
    }
}
~~~

`JobOperator` can throw specific exceptions when an execution does not exist, is not running, or is not restartable. This example uses `throws Exception` for brevity; production code must handle specific cases, emit audit logs, and protect endpoints from unauthorized access.

### 6.1. Realistic State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING: JobExecution STARTED
    RUNNING --> STOP_REQUESTED: Operator requests stop
    STOP_REQUESTED --> DRAINING: Framework checks cooperative stop
    DRAINING --> STOPPED: Checkpoint + lifecycle updates succeed
    STOP_REQUESTED --> RUNNING: Not yet observed / request failure
    STOPPED --> RESTARTING: Operator verifies and restarts
    RESTARTING --> RUNNING: New JobExecution, same JobInstance
    RUNNING --> FAILED: Non-retryable failure
    FAILED --> RESTARTING: After recovery checks
~~~

`STOP_REQUESTED`, `DRAINING`, and `RESTARTING` in this diagram are **application-defined orchestration/observability states**, not Spring Batch `BatchStatus` enum values. Notable framework statuses include `STARTING`, `STARTED`, `STOPPING`, `STOPPED`, `FAILED`, `COMPLETED`, and `UNKNOWN`.

Never attempt to flip a `COMPLETED` `JobExecution` to "stopped" in order to re-run it; restarting a completed job is intentionally disallowed by default.

### 6.2. Why Might Stopping Not Be Instant?

- A worker is inside business code that has not returned control to the framework.
- A SQL query or HTTP request is blocking without a sensible timeout.
- Chunk size is overly large, lengthening transaction completion.
- `TaskExecutor` has many queued tasks yet to drain.
- A remote worker lost connectivity while still executing; the manager lacks outcome visibility.
- The metadata repository is unavailable to update status.
- Reader/`ItemStream` fails during checkpoint/restart.

Spring Batch documentation explicitly notes that graceful stop **cannot safely force-interrupt** arbitrary user code. Enforce network deadlines, bounded chunk durations, and worker liveness before relying on stop as an SLA safeguard.

### 6.3. When Should You Restart?

Before calling `jobOperator.restart(executionId)`:

1. Confirm `JobExecution` is genuinely `STOPPED` or `FAILED` and meets the restart contract.
2. Confirm no lingering old worker is still committing business effects, especially in remote partitioning.
3. Ensure identifying `JobParameters`, input snapshot, and partition names are unchanged.
4. Check `ExecutionContext`/checkpoints and metadata DB remain consistent.
5. If business DB and `JobRepository` use separate local transactions, reconcile committed items that lacked checkpoints.
6. Confirm downstream has headroom and the admission gate is no longer `PAUSED`.
7. Keep idempotency keys intact for external APIs/brokers.
8. Record who/what condition authorized the resume.

**Never change `run.id`** for a "quick restart," as that creates a **new `JobInstance`** and can reprocess all work.

## 7. Pause Does Not Promise Stopping at an Exact Single Item

A Spring Batch chunk step has a commit interval, e.g., `chunk(200)`. If an operator requests stop while chunk #41 is executing, the framework may let that chunk finish and update status before stopping. Blocking user code slows stopping. In multi-threaded steps, multiple chunks may be in-flight concurrently.

### 7.1. Safe Boundaries to Reach

- No extra work admitted past the bound / no new transactions started under the chosen strategy.
- Running work committed or rolled back per real transaction semantics.
- `StepExecution` and `ExecutionContext` persisted sufficiently for restart.
- No external requests left in an **unknown outcome** state without reconciliation.
- If a worker was killed, `JobRepository` may still show `STARTED`; investigate liveness rather than blindly editing metadata.

### 7.2. Step Chunk and Transaction Timeout Configuration

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.interceptor.DefaultTransactionAttribute;

@Bean
public Step scoredWorkerStep(
        JobRepository repository,
        PlatformTransactionManager businessTx,
        ItemReader<ScoredRow> reader,
        ItemWriter<ScoredRow> writer) {

    DefaultTransactionAttribute attrs =
            new DefaultTransactionAttribute();
    attrs.setTimeout(30);

    return new StepBuilder("scoredWorker", repository)
            .<ScoredRow, ScoredRow>chunk(200, businessTx)
            .reader(reader)
            .writer(writer)
            .transactionAttribute(attrs)
            .build();
}
~~~

`ScoredRow`, reader/writer beans, and the `@Bean` import are defined by the application. The 30-second timeout is illustrative; it **does not automatically abort an HTTP socket** if user code is blocking. If items call HTTP, decouple calls from the transaction or enforce short client deadlines paired with idempotency protection.

## 8. HTTP 429/503: Quota-Driven Pause and Conditional Recovery

HTTP downstreams typically signal overload via:

- `429 Too Many Requests`: quota/rate limit hit; may include `Retry-After`.
- `503 Service Unavailable`: service temporarily unavailable/overloaded; may include `Retry-After`.
- Network timeout/connection refused: remote effect is indeterminate if the request was already sent.
- Continuously climbing p99 latency before error rates spike.
- Error budget draining or concurrency permits exhausted.

Do not assume every `5xx` should be retried endlessly. A charge-creating `POST` may have succeeded on the server even though the client timed out; **retries require stable idempotency keys** or status lookups before re-sending.

### 8.1. Threshold Policy and Anti-Flapping

A reference policy (**hypothetical** thresholds—calibrate to your SLOs):

- **HEALTHY:** downstream 429s < 0.5%, p95 < 250 ms, queue age stable.
- **DEGRADED:** 429s > 2% for 3 consecutive windows **or** p95 > 1 second; cut admission to 50%.
- **PAUSED:** 429s > 10% / 503s > 5% for 2 consecutive windows **or** circuit breaker OPEN; halt new work intake.
- **PROBING:** after a minimum 30-second cooldown, allow only a bounded probe budget.
- **RECOVERING:** after 3 healthy windows, ramp capacity 10% → 25% → 50% → 100%.
- **MANUAL HOLD:** operator forced a pause for maintenance/incidents; never auto-resume even if metrics improve.

These thresholds only illustrate how to build **hysteresis**. Never resume an entire cluster on a single successful request, never flip between pause and resume every second, and never exceed partner-granted quotas.

~~~mermaid
stateDiagram-v2
    [*] --> HEALTHY
    HEALTHY --> DEGRADED: overload warning sustained
    DEGRADED --> PAUSED: high error or breaker OPEN
    PAUSED --> PROBING: cooldown expires
    PROBING --> RECOVERING: bounded probes succeed
    PROBING --> PAUSED: failures recur
    RECOVERING --> HEALTHY: stable windows + headroom
    RECOVERING --> PAUSED: overload returns
    HEALTHY --> MANUAL_HOLD: operator pause
    DEGRADED --> MANUAL_HOLD: operator pause
    PAUSED --> MANUAL_HOLD: operator pause
    MANUAL_HOLD --> PROBING: explicit operator release
~~~

This is the **admission controller's state machine**, not `BatchStatus`. Recovery must tie into durably queued business work so zero work is lost across state transitions.

### 8.2. Retry-After Does Not Mean "Sleep Inside the Transaction"

`Retry-After` can be seconds or an HTTP date. Clients must parse it safely, cap cooldowns, account for clock skew, and apply it **outside transactions**. If the server asks to wait 120 seconds while the Job only has 30 seconds of SLA left, the right call may be **stopping** with clear operational status rather than holding workers indefinitely.

## 9. Budgeting: When Does Pausing Help the System Recover?

Suppose 24 worker threads run against a downstream allowing only 8 concurrent HTTP calls with 0.4 s average latency:

\[
R_{\mathrm{HTTP,\ ideal}}\approx\frac{8}{0.4}=20\ \mathrm{requests/s}.
\]

If each item requires one call and upstream emits 150 items/s, backlog grows by roughly:

\[
(150-20)\times60 = 7{,}800\ \mathrm{items/min}.
\]

Pausing upstream admission **stops backlog from growing**, though it does not erase existing backlog. Draining 78,000 remaining items at an ideal 20 items/s takes:

\[
T_{\mathrm{drain}}\approx\frac{78{,}000}{20}
=3{,}900\ \mathrm{s}\approx65\ \mathrm{minutes}.
\]

This estimate assumes one request/item, zero retries, and no shared API quota contention. With high p99 latency, worker crashes, validation/publishing, and quota contention, real drain time will be longer.

### 9.1. Pause and Rate Limits Complement Each Other

A **concurrency limiter** caps in-flight at 8, yet does not cap requests/s if latency drops. A **rate limiter** at 20 requests/s can still build excessive in-flight calls if latency spikes. If downstream enforces both quotas, you need **both mechanisms**, budgeted across max pods/rolling updates.

Example: 4 pods × local `Semaphore(2)` = 8 in-flight in steady state. During a rolling update with 2 extra pods, 6 × 2 = 12, breaching the budget. Size static per-pod budgets for max concurrent replicas or use a distributed quota controller.

### 9.2. Questions Before Pausing

- Is downstream genuinely overloaded, or are writers waiting on Hikari pools/DB locks?
- Are errors transient or data validation failures?
- Is backlog stored durably?
- Does stopping a finite job meet the SLA better than throttling concurrency?
- Are workers holding resources too long while waiting?
- Are circuit breakers/retries amplifying load?
- Does work have idempotency/reconciliation if replayed?
- On resume, **who** authorizes it and what is the initial ramp-up cap?

## 10. Durable Admission Policy with Owner and Epoch

Across multiple pods, a `volatile boolean paused` flag inside each JVM is insufficient:

- Different pods may observe inconsistent states.
- During a rolling deployment, new pods may default to `RUNNING` even while the cluster is on hold.
- When an operator clears pause, an unhealthy pod may hold a stale cache too long.
- After a crash, manual hold state can be lost.
- There is no audit trail of who paused, why, how long, or what unlocks resume.
- Retries of the same command can toggle state back and forth if not idempotent.

### 10.1. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE downstream_admission_policy (
    policy_name VARCHAR(100) PRIMARY KEY,
    mode VARCHAR(20) NOT NULL
        CHECK (mode IN (
            'RUNNING', 'DEGRADED', 'PAUSED', 'MANUAL_HOLD')),
    max_inflight INTEGER NOT NULL CHECK (max_inflight >= 0),
    max_rate_per_second INTEGER NOT NULL
        CHECK (max_rate_per_second >= 0),
    generation BIGINT NOT NULL DEFAULT 0,
    reason VARCHAR(400) NOT NULL,
    changed_by VARCHAR(120) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    cooldown_until TIMESTAMPTZ,
    CHECK (
        mode <> 'PAUSED'
        OR max_inflight = 0
    )
);
~~~

This is **a coordination data model**, not an official Spring Batch schema. `generation` is a monotonically increasing version for detecting stale policies/cached state; it **does not automatically act as a fencing token** for business writers unless the writer validates generation inside its own transaction.

If your job talks to multiple downstreams (HTTP scoring, payments, analytics DB), maintain **per-dependency and per-workload policies**; do not halt every job just because one secondary API is slow.

### 10.2. Updating Pause via Optimistic Concurrency

~~~sql
UPDATE downstream_admission_policy
SET mode = 'PAUSED',
    max_inflight = 0,
    generation = generation + 1,
    reason = :reason,
    changed_by = :operator,
    changed_at = NOW(),
    cooldown_until = :cooldownUntil
WHERE policy_name = :policyName
  AND generation = :expectedGeneration
  AND mode <> 'MANUAL_HOLD';
~~~

If the update count is 0, the operator must re-read the policy; someone else may have modified it or a manual hold is active. Never overwrite unconditionally.

**Production needs:**

1. Authentication/authorization on pause/resume endpoints.
2. A separate **append-only** audit history if compliance requires it (one live row only holds the latest state).
3. An idempotency key per command if received over a broker/API.
4. TTL/expiry for **overload signals** if policy allows, whereas **manual holds must never auto-expire**.
5. Real distributed rate/in-flight limiters; a policy table row **does not enforce** a cluster-wide limiter by itself.
6. Short-TTL policy reads with explicit fail-safe behavior when the policy DB is unavailable.

### 10.3. Reading the Gate Before a Durable Claim

~~~java
public record AdmissionView(
        String mode,
        long generation,
        int maxInflight,
        int maxRatePerSecond) {

    public boolean mayAdmit() {
        return ("RUNNING".equals(mode)
                || "DEGRADED".equals(mode))
                && maxInflight > 0
                && maxRatePerSecond > 0;
    }
}
~~~

This is an application DTO. `mayAdmit()` only checks **whether the policy permits admitting new work**; it does not grant a token or enforce concurrency/rate quotas. To enforce quotas, add semaphores, token buckets, or atomic distributed admission at the downstream boundary.

### 10.4. When Does a Pause State Take Effect?

If a dispatcher reads `RUNNING` and an operator switches to `PAUSED` moments later, the dispatcher may still claim one more item. That is a normal **in-flight race** under a cooperative pause contract.

If business rules forbid **claiming any item after pause commits**, use a stricter protocol, such as:

- Serializing admissions and policy transitions on an atomic coordinator.
- Attaching `generation` to claims; claim transactions verify matching generation and mode under an explicit lock/version.
- Fencing so work from an older generation cannot execute after an epoch switch when required.
- Tracking "pause requested → last work admitted" latency as its own SLO.

Never claim "instant cluster-wide pause" merely because every pod polls a flag once per second.

## 11. Java: Pausing a Dispatcher Without Holding a JDBC Transaction

A sound pattern for an **outbox/durable work dispatcher** is finite-interval polling: check policy, claim one work item in a short transaction, publish/call the network **outside any transaction**, then persist the result in another short transaction.

~~~java
import java.util.Optional;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class OutboxDispatchLoop {

    private final AdmissionPolicyReader admission;
    private final WorkLeaseService leases;
    private final ExternalPublisher publisher;

    public OutboxDispatchLoop(
            AdmissionPolicyReader admission,
            WorkLeaseService leases,
            ExternalPublisher publisher) {
        this.admission = admission;
        this.leases = leases;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 1_000)
    public void dispatchOnce() {
        AdmissionView policy = admission.current();
        if (!policy.mayAdmit()) {
            // Do not claim more work; never open a transaction and sleep.
            return;
        }

        Optional<WorkClaim> candidate = leases.claimNext();
        if (candidate.isEmpty()) {
            return;
        }

        WorkClaim claim = candidate.get();

        try {
            // Uses request deadline, stable idempotency key,
            // and separate shared rate/concurrency limiter.
            publisher.publish(
                    claim.payload(),
                    claim.idempotencyKey());

            leases.markSent(claim.workId(), claim.leaseToken());
        } catch (TransientDownstreamException ex) {
            leases.deferWithBackoff(
                    claim.workId(), claim.leaseToken(), ex);
        }
    }
}
~~~

`AdmissionPolicyReader`, `WorkClaim`, `WorkLeaseService`, `ExternalPublisher`, and `TransientDownstreamException` are **application contracts to implement**, not Spring Batch built-ins. Scheduling must be enabled with Spring-managed beans and an appropriate executor/scheduler. A scheduled poller does not replace a finite batch step's `ItemReader`/`JobRepository`; it is a **dispatching phase outside chunks**.

### 11.1. Transaction Boundaries in WorkLeaseService

~~~java
@Service
public class WorkLeaseService {

    private final WorkClaimDao dao;

    public WorkLeaseService(WorkClaimDao dao) {
        this.dao = dao;
    }

    @Transactional("businessTxManager")
    public Optional<WorkClaim> claimNext() {
        // SELECT ... FOR UPDATE SKIP LOCKED
        // check unexpired claims, increment generation/lease token,
        // persist CLAIMED and lease expiry, then COMMIT.
        return dao.claimNextWithLease();
    }

    @Transactional("businessTxManager")
    public void markSent(long id, long expectedLeaseToken) {
        // UPDATE ... WHERE id=:id AND lease_token=:token
        // updateCount must equal 1, otherwise -> stale publisher.
        dao.markSentIfOwner(id, expectedLeaseToken);
    }

    @Transactional("businessTxManager")
    public void deferWithBackoff(
            long id, long expectedLeaseToken,
            TransientDownstreamException ex) {
        // Release/extend retry_after with bounded attempts;
        // do not mark permanent FAILED status solely due to HTTP 429.
        dao.deferIfOwner(id, expectedLeaseToken, ex);
    }
}
~~~

**Transactions actually end after each service method** when invoked via a Spring proxy without an outer transaction. `publisher.publish()` runs **between** the two transactions without holding a JDBC connection while waiting on HTTP/broker I/O. `@Transactional("businessTxManager")` must reference the manager for the DAO's datasource.

If invoked from inside an outer `@Transactional` chunk, this pattern **no longer keeps network I/O outside the transaction**. Place the dispatcher in a post-commit bean/process/phase rather than calling it from an active chunk transaction.

### 11.2. Why Both Lease Tokens and Idempotency Keys Are Needed

The two concepts solve two different problems:

- **Lease/fencing token:** stops an old worker from writing `SENT` or results after losing ownership of the work item.
- **Idempotency key:** stops an external system from applying a business effect twice when a request succeeded but the response was lost.

An expired lease cannot "recall" an HTTP request already running on a remote server. Therefore, you need **both local DB fencing and downstream idempotency/reconciliation**.

### 11.3. Pausing Without Holding DB Connections

~~~mermaid
sequenceDiagram
    participant C as Admission Controller
    participant P as Dispatcher
    participant DB as Business DB
    participant API as Downstream
    C->>P: PAUSED / generation=8
    P->>C: Read policy
    P-->>P: Return without claim
    Note over P,DB: No JDBC transaction opened while awaiting permit
    C->>P: RECOVERING / generation=9
    P->>C: Read policy + acquire quota
    P->>DB: TX: claim one work item, COMMIT
    P->>API: Request outside DB TX
    API-->>P: Response
    P->>DB: TX: persist state, COMMIT
~~~

While paused, **unclaimed** work items remain safely in the outbox/durable queue. Already-claimed items must drain or be handled cleanly via lease expiry and retries.

## 12. Kafka: Pausing Listener Containers While Maintaining Polling

In Spring Kafka, listener containers provide `pause()` and `resume()`. Per official documentation:

- `pause()` asks consumers to stop receiving records at poll/container boundaries—**not necessarily instantaneously**.
- The container **continues calling `poll()`** while paused to keep consumer-group liveness alive and avoid rebalances solely from pausing record delivery, as supported by the container.
- `isPauseRequested()` indicates a pause was requested.
- `isContainerPaused()` (Spring Kafka 3.x) indicates consumer instances inside the container have actually paused. Some older docs refer to `isConsumerPaused()`; check the exact API for your deployed version when writing code.
- `pauseImmediate` (when configured) can pause after the current record instead of after the entire batch from the previous poll; remaining records may stay in memory depending on container/version.
- On resume, record intake resumes; verify offsets/ACKs, rebalances, transactions, and consumer liveness.

### 12.1. Controlling via KafkaListenerEndpointRegistry

~~~java
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.stereotype.Service;

@Service
public class KafkaInputPauseService {

    private final KafkaListenerEndpointRegistry registry;

    public KafkaInputPauseService(
            KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void requestPause(String listenerId) {
        MessageListenerContainer container =
                requireContainer(listenerId);
        container.pause();
    }

    public void requestResume(String listenerId) {
        MessageListenerContainer container =
                requireContainer(listenerId);
        container.resume();
    }

    public boolean fullyPaused(String listenerId) {
        return requireContainer(listenerId).isContainerPaused();
    }

    private MessageListenerContainer requireContainer(String id) {
        MessageListenerContainer c =
                registry.getListenerContainer(id);
        if (c == null) {
            throw new IllegalArgumentException(
                    "Unknown Kafka listener ID: " + id);
        }
        return c;
    }
}
~~~

The target listener must declare an `id`, such as `@KafkaListener(id = "source-ingest", topics = "source-events")`, and the registry must contain that container. These calls affect **containers inside the current JVM**; in multi-pod deployments, propagate the policy/controller to each instance or use Kafka-specific coordination—never assume one call pauses the entire cluster.

### 12.2. Pausing Records Differs from Stopping the Consumer Process

A crude trick is calling `Thread.sleep()` directly inside a Kafka listener callback. If the callback blocks longer than `max.poll.interval.ms` and the container cannot poll in time, the consumer may be evicted as stalled, triggering rebalances and duplicate redeliveries. Use container-level pause so polling continues per contract.

Some Spring Kafka variants offer `pauseImmediate`; test **when pause takes effect** with your actual record/batch listener, batch size, and acknowledgment mode. Never ACK/commit offsets for unpersisted items just to make queue lag look low.

### 12.3. Example Kafka Resume Criteria

One strategy:

1. Downstream stays healthy for at least N windows.
2. Reserve HTTP quota for other services first.
3. Re-enable 10% consumer capacity and watch 429s/p99.
4. If healthy, step up concurrency/consumer capacity based on measurements.
5. Verify consumer lag is actually shrinking, not just poll counts rising.
6. Keep writers idempotent for broker redeliveries/consumer rebalances.

Never resume all consumers at once after a 10-minute outage if downstream lacks headroom for backlog catch-up.

## 13. RabbitMQ: Pausing Ingestion via Listener Lifecycle

In Spring AMQP, you can look up a container by `id` via `RabbitListenerEndpointRegistry` and call `stop()` / `start()`:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Service;

@Service
public class RabbitInputPauseService {

    private final RabbitListenerEndpointRegistry registry;

    public RabbitInputPauseService(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void requestStopConsuming(String listenerId) {
        MessageListenerContainer c = requireContainer(listenerId);
        c.stop();
    }

    public void requestStartConsuming(String listenerId) {
        MessageListenerContainer c = requireContainer(listenerId);
        c.start();
    }

    private MessageListenerContainer requireContainer(String id) {
        MessageListenerContainer c =
                registry.getListenerContainer(id);
        if (c == null) {
            throw new IllegalArgumentException(
                    "Unknown Rabbit listener ID: " + id);
        }
        return c;
    }
}
~~~

This is **stopping/starting a listener container**, not a Kafka-identical pause feature. Per Spring AMQP docs, by default when stopping, the container may finish processing remaining **prefetched messages** before shutting down. Some versions/containers offer `forceStop` to stop after the current message and **requeue** prefetched messages; verify exact behavior for your version and container implementation.

### 13.1. Prefetch and Unacked Are Part of the Pause Budget

With 8 consumers and `prefetch=20`, up to roughly 160 deliveries can sit unACKed under simple per-consumer prefetch semantics. When downstream slows, stopping new intake **does not make those 160 in-flight items disappear**.

Ensure you choose:

- ACKing after business effects are durably persisted per protocol.
- `prefetch` low enough to bound memory and drain times.
- Downstream quotas sized by actual requests, not just consumer counts.
- DLQs/backoff for poison messages.
- Idempotent consumers since messages can be redelivered if a worker crashes.
- Confirming actual container `isRunning()`/consumer counts, not merely "stop request sent."

### 13.2. Do Not Confuse Rabbit Stop with Spring Batch Stop

If a Rabbit listener launches `JobInstance`s, stopping the listener only prevents **launching additional jobs** from new messages; it does not stop already-running `JobExecution`s. If a listener receives remote-chunking requests, stopping too early while the manager still awaits replies can stall or fail the job; coordinate **ingress pause, drain, and stop** on both sides.

## 14. Remote Chunking and Remote Partitioning When Pausing

### 14.1. Remote Chunking

In remote chunking, the manager reads items, creates `ChunkRequest`s, and sends them over middleware to workers to process/write; workers send `ChunkResponse`/replies. A middleware pause must account for both **manager reader/checkpoint** and **worker transactions/replies**:

~~~mermaid
sequenceDiagram
    participant M as Manager Chunk Step
    participant Q as Request Broker
    participant W as Remote Worker
    participant D as Business DB
    participant R as JobRepository
    M->>Q: Publish ChunkRequest #92
    Q->>W: Deliver #92
    W->>D: Write + COMMIT
    W-->>Q: Response / ACK
    Q-->>M: Reply #92
    M->>R: Update manager checkpoint
    Note over M,W: Pause only stops new requests
    Note over M,Q: #92 still needs ack/correlation or recovery
~~~

If you pause worker listeners before stopping manager publishes, the request queue grows. If the manager awaits sync replies during a worker outage, the step can time out/fail. If a reply is lost after DB commit, the chunk may be re-sent. **Never treat an empty queue or advanced checkpoint alone as proof of exactly-once.**

Reference coordination order:

1. Stop **admitting new chunk requests** via the proper manager mechanism without hacking Step internals.
2. Let already-sent chunks complete or time out explicitly.
3. Receive and correlate replies, updating metadata per contract.
4. Drain unacked/unreplied/leased work; monitor timeouts and errors.
5. Only then stop workers/consumer containers if transitioning to stopped state.
6. On resume, reconcile business effects and replay safely under the existing `JobInstance`.

### 14.2. Remote Partitioning

In remote partitioning, **each worker reads its own partition input** and owns its own `StepExecution`. The manager sends `StepExecutionRequest`s, and workers pull contexts and write data.

Pausing worker dispatch or new requests **does not roll back chunks already committed by a partition**. If the manager loses connectivity, workers may still be running. Before re-issuing a request for the same partition after a pause, verify:

- `JobRepository` for the same `StepExecutionId` and partition key.
- Worker liveness/lease generation.
- Input snapshot and immutable partition manifest.
- Already-committed output rows and writer idempotency.
- Reply/ACK redelivery and fencing if two worker generations could coexist.

### 14.3. Pausing Does Not Make a Mid-Run Partition "Sleep Safely"

A worker inside a chunk cannot automatically release resources just because the manager wrote a `PAUSED` flag. If it calls an API inside the chunk with a 2-minute HTTP timeout, it can hold JDBC resources until the request finishes. Write code with **bounded operations + cooperative stop checkpoints**, never mistaking pause for thread suspension.

### 14.4. Separate Execution Capacity from Partition Plans

You can lower executor concurrency from 12 to 4 between `JobExecution`s per operational policy, yet **never repartition keys/`ExecutionContext`s** of the same `JobInstance` just to match a new worker count. `gridSize` is a hint, not "running item count" or a distributed pause switch. Keep ranges/manifests fixed so restarts never miss or duplicate work.

## 15. Backpressure Must Never Break Transaction Consistency

An item read but not yet committed must never be marked "processed" simply because downstream is `PAUSED`. Boundaries to verify:

| Resource | When Pausing | When Resuming |
| --- | --- | --- |
| JDBC chunk transaction | Let it commit/roll back per policy; never sleep indefinitely | Open fresh transactions if work remains |
| `JobRepository` checkpoint | Persist per lifecycle; never manually edit status | Restart same `JobInstance` and context |
| External HTTP POST | May have succeeded before timeout | Reuse same idempotency key / query status |
| Kafka consumer offset | Never commit offset for an unprocessed record | Reprocess/dedupe by offset + business key |
| Rabbit ACK | ACK once work is durable per protocol | Requeue/redelivery may occur |
| Outbox row | Keep `NEW`/`RETRY_WAIT` durably | Reclaim once lease/`nextAttempt` qualifies |
| Remote `StepExecution` | In-flight worker may still be writing | Check liveness/fencing before re-dispatch |
| File/object output | Does not auto-roll back with JDBC | Temp versions/commit markers and reconciliation |

### 15.1. Transaction Manager and JobRepository Can Differ

If the chunk business writer uses datasource A while `JobRepository` stores checkpoints in datasource B, **the two local transactions are not automatically atomic**. A crash during pause/stop near commit can leave:

- Business committed with old checkpoint ⇒ replay/duplicate risk.
- Checkpoint advanced without business commit ⇒ missing output risk.

An idempotent writer protects against replay, yet **cannot fix skipped items caused by an over-advanced checkpoint**. Reconciliation must catch both duplicates and missing records. Never move `JobRepository` to another database just to "free connection pool slots" while ignoring the recovery contract.

### 15.2. Dangerous Scenario: Pausing While Holding a Transaction

~~~text
BEGIN chunk transaction
  UPDATE some_rows
  downstream overloaded
  wait until RUNNING (30 minutes)
  UPDATE more_rows
COMMIT
~~~

Across 30 minutes of waiting, JDBC connections, row locks, timeout budgets, and worker threads may stay tied up. If the database aborts due to timeout, code may retry immediately and wait again—**triggering a retry storm**.

Split the design instead:

~~~text
Short DB transaction: persist durable request/outbox
COMMIT

No DB transaction: pause admission / wait / retry downstream
No DB transaction: HTTP call + deadline + idempotency

Short DB transaction: persist downstream result/ACK state
COMMIT

Batch chunk reads READY snapshot and commits output
~~~

After a crash at any step, durable state exists for replay/reconciliation. This is an eventual-consistency protocol, not global atomicity; it requires versioned work IDs and explicit state transitions.

## 16. Gradual Ramp-Up on Resume, Never Bulk-Drain Backlog

After a 20-minute downstream outage, the broker/outbox may hold hundreds of thousands of pending items. Resuming all consumers/pods at once can slam the system straight from `PAUSED` into a second overload.

A **feedback-driven ramp-up** is much safer:

| Phase | Reference Capacity | Condition to Advance |
| --- | ---: | --- |
| `MANUAL_HOLD`/`PAUSED` | 0 new work | Root cause identified, cooldown elapsed |
| `PROBING` | 1–2 in-flight requests | Bounded probe deadlines, within quota |
| `RECOVERING 1` | 10% batch budget | p95, 429s, timeouts, and backlog drain healthy |
| `RECOVERING 2` | 25% | 2–3 consecutive healthy metric windows |
| `RECOVERING 3` | 50% | Pool/CPU/locks and downstream SLOs healthy |
| `RECOVERING 4` | 75% | Headroom preserved for online/other jobs |
| `RUNNING` | 100% **allocated budget** | Error budget intact, no rising retry storm |

These levels are **hypothetical illustrations**. 100% means 100% of the capacity allocated to batch **after subtracting online traffic/reserves**, not 100% of total system connections or requests/s.

### 16.1. Hysteresis and Minimum Dwell Time

A controller can enforce:

- Pause only after thresholds fail for N consecutive windows.
- After pausing, wait at least M seconds for downstream to stabilize.
- After resuming, hold each capacity step for at least K seconds to measure.
- Step up only if **committed throughput rises without errors/latency breaching limits**.
- If 429s return, cut capacity or revert to `PAUSED` promptly per policy.
- While manual hold is active, **never auto-resume**.

Do not judge health solely by "HTTP 200 count rose" while probing at a tiny rate; compare **error ratios, p95/p99, actual rates, queue lag, and consumer/business success** over statistically meaningful windows.

### 16.2. Should You Add Pods on Resume?

Adding pods can help when downstream already has headroom and the bottleneck is worker CPU/throughput. Yet if the cluster-wide downstream API quota stays fixed, adding pods only forces fewer permits per pod or requires a global limiter.

For example, the batch API budget is 18 in-flight. With 6 pods, 3 permits per pod fits cleanly. During a rollout with 9 concurrent pods still holding 3 permits each, the ceiling hits 27. Even with spare CPU, quota is breached. **Ramping must control max concurrent pods/consumers**, not just tasks inside one JVM.

### 16.3. Post-Pause SLA Math

Suppose 480,000 items remain and downstream sustains 200 committed items/s after recovery:

\[
T_{\mathrm{catchup}}\ge\frac{480{,}000}{200}
=2{,}400\ \mathrm{s}=40\ \mathrm{minutes}.
\]

If only 35 minutes remain in the SLA, the job **cannot** finish at measured throughput even when healthy. The right decision is adjusting the SLA/window, securing approved quota increases, shedding eligible work, or executing a controlled degraded runbook—**not cranking up infinite retries**.

Actual completion time must add **drain/restart overhead, p99 variance, retries, validation, publishing, and reconciliation**.

## 17. Circuit Breakers, Rate Limiters, and Bulkheads Have Distinct Roles

| Mechanism | What It Controls | Example |
| --- | --- | --- |
| Circuit breaker | Should a **call be attempted** when a dependency fails frequently? | OPEN when 503s/timeouts exceed threshold |
| Rate limiter | Requests allowed over a time interval | 80 req/s batch budget |
| Semaphore/bulkhead | Concurrent in-flight requests | 18 concurrent calls |
| Retry + backoff | When to retry a failed call? | Max 3 attempts, exponential + jitter |
| Timeout/deadline | How long may a call wait? | Connect 1 s, overall 4 s |
| Pause policy | Whether to admit **new work**? | `PAUSED` under sustained overload |
| `JobOperator.stop` | Whether to request **stopping a `JobExecution`**? | Stop finite job and restart after recovery |
| Durable queue | Where does unprocessed work reside? | Kafka topic, Rabbit queue, DB outbox |

An OPEN circuit breaker **does not automatically stop items already being read into chunks**. If the breaker throws and Spring Batch retries immediately across many workers, a hot loop can form. Coordinate breakers with admission pauses, retry classification, and Step failure/stop policies.

### 17.1. Retry Amplification

Suppose an HTTP client retries 3 times, the worker chunk retries the item 3 times, and the broker redelivers the chunk 2 times. In bad conditions, one logical operation can trigger far more calls than expected. Do not multiply those three numbers and claim exact behavior across every path, yet treat it as a warning of unclear **nested retry ownership**.

Document in your contract:

- Which errors trigger HTTP retries and how many attempts?
- Which item/transaction errors trigger Spring Batch retries?
- Which transport failures trigger broker redeliveries?
- Does the circuit breaker block retry storms?
- Do all attempts of one operation share the **same idempotency key**?
- Does the global cap/quota count **actual attempts** or only unique items?

### 17.2. HTTP Retry-After and Data Correctness

If a `POST` times out, you cannot assume the remote side effect did not happen. Even retrying after `Retry-After` can create duplicates without idempotency. Rate limits solve **load**, not **correctness**.

An API lacking idempotency requires an intermediate `UNKNOWN` state and reconciliation (querying transaction status, ledger reconciliation, manual review) before re-sending the request.

## 18. Monitoring: How Do You Know Pause Actually Worked?

"Pause accepted" is only an intent. You need metrics confirming system behavior afterward.

| Group | Metric / Observation Point | What to Confirm |
| --- | --- | --- |
| Controller | `admission_mode`, generation, reason, changed_at, owner | Policy committed cleanly without races |
| Operator | stop request ID, `JobExecutionId`, status, `STOPPING` elapsed | Has the Job actually reached `STOPPED`? |
| Dispatcher | new claims/s, active leases, failed claims, stale tokens | Did pause block new claims? |
| Kafka | pause requested, consumer paused, poll frequency, lag | Container paused yet still polling heartbeats |
| Rabbit | listener running/consumer count, ready/unacked | Did consumers stop after draining? |
| Remote Batch | `StepExecution` per partition, active worker generations, reply lag | Are old workers still running? |
| JDBC | Hikari active/idle/pending, connection hold p99 | Were DB connections released during pause? |
| HTTP | requests/s, in-flight, 429/503, p95/p99, timeouts | Did downstream load drop? |
| Retry | retry attempts, backoff time, breaker OPEN | Did retry load actually drop? |
| Backlog | age p95/p99, size, drain ETA | Risk of exceeding retention/disk? |
| Correctness | unique business keys, duplicates, missing, outbox pending | Did pause/replay corrupt data? |
| SLA | remaining time, expected catch-up, recovery buffer | Can resume still meet the batch window? |

Metric names are **suggestions**, not all built-in defaults in Micrometer/Spring Batch. Instrument for your actual components and versions. Never use business keys or `JobExecutionId` as high-cardinality metric labels if they explode time series; put IDs in logs/traces with proper retention.

### 18.1. Distinguishing Pause Requested from Effective Pause

A useful dashboard includes at least:

~~~text
Policy mode:              PAUSED
Pause request age:        8s
New admissions/s:         0
Active leases:            5 -> 3 -> 1 -> 0
Kafka isPauseRequested:   true
Kafka isContainerPaused:  true
Rabbit active consumers:  0
Batch JobExecution:       STOPPING -> STOPPED
Hikari pending:           0
Downstream in-flight:     2 -> 0
Broker ready backlog:     still growing from other producers
~~~

Hypothetical example; **one deployment does not necessarily use both Kafka and Rabbit**. Separating these signals lets you distinguish "command sent" from "work drained."

### 18.2. Alerting on Overly Long Pauses

If a dependency stays `PAUSED` for 30 minutes without alerts, backlog can breach retention or SLAs. Alert on:

- `pause_duration` exceeding operational thresholds.
- `active_inflight` failing to drop long after pause was requested.
- `queue_oldest_age` approaching TTL/retention.
- `job_STOPPING_duration` running too long.
- `retry_attempts/s` climbing even while admission policy is paused.
- `outbox_pending_age` breaching event delivery SLOs.
- `latency_p99` degrading again during `RECOVERING`.
- `resume_ramp_step` resetting repeatedly (flapping).
- Missing operator owner or manual hold reason.

## 19. Read-Only JobRepository Queries Before Restarting

Default Spring Batch JDBC metadata schema example:

~~~sql
SELECT
    je.JOB_INSTANCE_ID,
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME,
    se.LAST_UPDATED
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY se.STEP_NAME, se.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
~~~

Use this query to see which worker partitions are `COMPLETED`, `FAILED`, `STOPPED`, or still `STARTED`. Never sum `READ_COUNT` across multiple `JobExecution`s and call it unique business items: retries/restarts can re-read the same items.

### 19.1. JobExecution Status and Run Identity

~~~sql
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    STATUS,
    EXIT_CODE,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_INSTANCE_ID = :jobInstanceId
ORDER BY JOB_EXECUTION_ID;
~~~

When an operator calls `JobOperator.restart(failedOrStoppedExecutionId)` properly, the new run belongs to the same `JobInstance`. Changing identifying `run.id` or `snapshotId` can create a different `JobInstance` and reprocess the entire input under a new history.

### 19.2. Never Edit BATCH_* Tables as a Pause Button

~~~sql
-- ANTI-PATTERN: Do NOT use this to "pause"
UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'STOPPED'
WHERE STEP_EXECUTION_ID = :stepExecutionId;
~~~

Editing status does not stop running workers, flush reader state, roll back DB chunks, or ACK/requeue messages. It can even break optimistic locking/version consistency. For stale `STARTED` records after a hard kill, verify liveness, transactions, and a recovery plan; Spring Batch docs note manual correction may be an option in certain crash scenarios, yet **only through an approved, evidence-backed procedure**, never blindly.

## 20. Fault Injection: Proving Pause/Resume Loses No Work

| Scenario | Simulation | Acceptance Criteria |
| --- | --- | --- |
| Sustained downstream 429s | Fake service returning `429 + Retry-After` | Admission throttles then pauses; requests/s stays within quota |
| HTTP p99 spike | 5–30 s delay | No DB transactions held waiting long; stops respect deadlines |
| Circuit breaker OPEN | 100% timeouts in window | Zero retry storm; pauses new work |
| Flaky downstream recovery | Alternating 200/503 | Hysteresis stops flapping; stepped ramp-up |
| Manual hold when metrics healthy | Operator enables hold | Never auto-resumes until explicit release |
| Policy DB unavailable | Block policy reads | Fails safe per contract, audited; never silently fails open |
| Concurrent pause/resume commands | Two operators on same generation | Optimistic update detects conflict |
| Rolling update surge | Start old + new pods | Global permits/rate stay within quota |
| `JobOperator.stop` mid-chunk | Stop requested at chunk #20 | Chunk commits/rolls back; final status and checkpoint valid |
| Long blocking HTTP in processor | Inject timeout | Deadlines fire and long `STOPPING` alerts trigger |
| Kill worker after DB commit | Crash before repository update/reply | Writer is idempotent and reconciles |
| Duplicate remote request | Redeliver same `StepExecutionRequest` | Worker ownership/fencing prevents double effects |
| Kafka pause mid-poll | Pause while records process | Heartbeat polling, offsets/ACKs intact, resume loses nothing |
| Rabbit stop with prefetch > 1 | Stop with unacked messages | Drains or requeues per contract |
| Dispatcher crash after publish | Kill before marking `SENT` | Outbox retry + consumer dedup |
| Queue retention exhaustion | Lower retention in test | Alerts/escalates; zero silent loss of required work |
| 100% simultaneous resume | Burst canary | Test catches overload; switches to ramp-up |
| Stop manager while workers still run | Stop remote manager | Never assumes all workers stopped; liveness check |
| Executor rejects pending task | Full queue | Work remains in durable plan and restarts cleanly |
| SLA nearly exhausted | Pause exceeds recovery buffer | Controller reports missed ETA; never claims completed |

### 20.1. Integration Test for a Finite Batch Job

~~~text
Given:
  source snapshot v42 has 10,000 items, immutable partition plan;
  chunk size 100; idempotent writer;
  JobRepository and business datasource clearly defined.

When:
  run 2 partitions;
  downstream starts returning 429;
  operator requests JobOperator.stop(executionId);
  wait for actual stopped state within a sensible timeout;
  downstream recovers, then restart same JobInstance.

Then:
  zero new work beyond the drain contract after pause request;
  StepExecution/ExecutionContext show valid checkpoints;
  items committed before stop are not deleted;
  remaining items process after restart;
  final output == clean run on the same snapshot;
  zero duplicate external business effects.
~~~

If `JobRepository` and the business DB use separate managers, add fault injection for **business commit before checkpoint** and **checkpoint ahead of business commit**. An idempotent writer only solves replays; reconciliation is needed to catch missing outputs when a checkpoint advances prematurely.

### 20.2. Testing Kafka Listener Pause/Resume

~~~text
1. Publish N messages with unique business keys to a test topic.
2. Let listener process and commit a subset per ACK/transaction policy.
3. Call listener container.pause().
4. Wait for real isContainerPaused(), not just isPauseRequested().
5. Verify container still polls per contract and stops invoking listener for new records.
6. Resume; verify all N business effects appear.
7. Trigger rebalance/worker crash to test redelivery.
8. Reconcile unique keys/versions, not just offset counts.
~~~

### 20.3. Testing Rabbit Stop/Start

~~~text
1. Publish N messages to a durable queue.
2. Set prefetch > 1; keep several messages unacked.
3. Stop container and observe consumer cancellation/drain/requeue.
4. Restart container once downstream is healthy.
5. Verify N unique business effects and zero lost messages.
6. Test forceStop behavior if deployment uses that option.
~~~

Verify semantics on your **actual Spring AMQP and broker versions**. Never project Kafka `pause()` assumptions onto Rabbit `stop()` as if they behaved identically.

## 21. Production Runbook: Pause, Drain, Resume

### 21.1. Phase A — Detection and Decision

1. Record incident ID, timestamp, downstream dependency, `JobInstance`/`JobExecution`, and snapshot.
2. Confirm real overload via 429/503s, p95/p99, in-flight, DB pool, and committed throughput.
3. Check online traffic, co-resident jobs, and current batch quota.
4. Classify as `DEGRADED` or `PAUSED`, setting thresholds and cooldown.
5. If manual hold, record operator/owner, reason, expiry policy, and explicit release criteria.
6. Identify **where to block new work**: scheduler, dispatcher, broker listener, or `JobExecution` stop request.
7. Never issue a blind "stop all" if a remote manager is still awaiting replies.

### 21.2. Phase B — Execute Pause/Drain

8. Commit `PAUSED` policy with generation/audit.
9. Halt admission/producers or pause listeners per transport semantics.
10. If a finite batch must stop, call `JobOperator.stop(executionId)` and record request state.
11. Monitor in-flight tasks, leases, HTTP requests, unacked messages, and `STOPPING` duration.
12. Wait for running chunks to commit/roll back or handle timeouts per recovery protocol.
13. Verify `StepExecution`/`ExecutionContext` persisted without manually editing status.
14. Confirm durable backlog remains in broker/DB/snapshot rather than vanishing in an in-memory executor queue.
15. Confirm Hikari pending counts and downstream request rates actually drop.
16. For lingering workers, verify owner/generation/fencing before launching replacements.

### 21.3. Phase C — Safe Resume

17. Confirm downstream has headroom and cooldown/hysteresis criteria are met.
18. Confirm no manual hold remains, or it was explicitly released by its owner.
19. Reconcile work already committed without checkpoint/ACK; preserve stable idempotency keys.
20. Choose resume mechanism: listener resume, gradual dispatcher gate opening, or restarting the finite `JobInstance`.
21. With `JobOperator`, restart the right execution when status permits; never add an identifying `run.id`.
22. Step up capacity 10%, 25%, 50%, 75%, 100% **driven by metrics**, not a blind timer.
23. Monitor 429/503s, p95/p99, Hikari, broker lag, retry amplification, and backlog ETA.
24. If downstream degrades again, close admission early and keep work durable.
25. After completion, reconcile business keys/versions/totals against a clean snapshot and external side effects.
26. Close the incident and tune alert/retry/concurrency budgets from postmortem findings.

### 21.4. If Overload Does Not Recover Before SLA

Never leave a `JobExecution` stuck in `STOPPING` indefinitely just to avoid reporting a delay. Escalate per runbook: forecast ETA using real commit rate, hold unpublished outputs, request approved quota increases, shift the SLA window, or execute controlled recovery. A **safely restartable `FAILED`/`STOPPED` `JobExecution`** beats a dashboard showing "processing" while zero useful work happens.

## 22. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "Pausing is just `Thread.sleep` inside `ItemProcessor`." | Sleeping in a chunk can hold JDBC TXs/locks and block stopping. |
| "`JobOperator.stop` kills the job instantly." | It is a cooperative request; it stops only when framework regains control. |
| "Pausing Kafka stops all polling." | Spring Kafka containers keep polling to maintain group membership per contract. |
| "`isPauseRequested()` means fully paused." | Check `isContainerPaused()` in Spring Kafka 3.x. |
| "Rabbit listener stop equals Kafka pause." | Rabbit stop/start has different prefetched drain/requeue semantics. |
| "Pausing a listener stops an already-running `JobExecution`." | Listeners and `JobOperator` are separate control planes. |
| "Stopping dispatch means zero workers are still running." | In-flight work still needs drain/lease/reply reconciliation. |
| "While `PAUSED`, durable inputs aren't needed." | Durable backlog/snapshots are the prerequisite for resuming. |
| "On HTTP 429, retry right away." | Honor quotas/`Retry-After`, bounded budgets, and idempotency. |
| "Circuit breaker OPEN auto-pauses `JobRepository`." | Breakers block calls; they do not manage `JobExecution` lifecycle. |
| "Semaphore 5 means 5 in-flight cluster-wide." | Each JVM gets 5; account for max replicas and rolling surges. |
| "Rate limit 20/s equals 20 in-flight." | Those two bounds have different units. |
| "After stopping, you can create a new `run.id` to continue." | Changing identifying params can create a new `JobInstance`. |
| "Batch `STOPPED` means all remote workers are dead." | Stale workers may still exist; check liveness/ownership. |
| "Publisher confirm proves consumer exactly-once." | ACK/publish differs from business idempotency. |
| "Checkpoints alone prevent duplicates." | Business DB and metadata can commit independently. |
| "Outbox guarantees messages are never re-sent." | Crashing after publish before marking `SENT` causes redelivery. |
| "Resuming at 100% clears backlog fastest." | The burst can trigger a second overload. |
| "Downstream p99 dropped once, so auto-resume." | Enforce hysteresis, cooldown, and manual hold rules. |
| "Being `PAUSED` for 20 minutes needs no alert." | Risks backlog retention expiry and SLA breaches. |

## 23. Pre-Production Checklist

- [ ] Clearly defined pauses at scheduler, Batch job, consumer, or HTTP phase levels.
- [ ] Admission point sits **outside DB transactions/locks** on long wait paths.
- [ ] Zero `Thread.sleep` or unbounded waits inside `ItemProcessor`/`ItemWriter`.
- [ ] `JobOperator.stop` is treated as cooperative, with `STOPPING` timeouts/monitoring.
- [ ] Restarts use the same `JobInstance`/identifying `JobParameters` and immutable snapshot.
- [ ] Partition names, worker step names, and `ExecutionContext` do not drift.
- [ ] Admission state tracks owner, reason, generation/audit, and manual hold rules.
- [ ] Policy/controller enforces hysteresis, cooldown, and minimum dwell time.
- [ ] Pause requested, effective pause, and drain-complete are **distinct** observable states.
- [ ] API limiters account for requests/s, in-flight, and rolling deployment surges.
- [ ] HTTP timeouts/`Retry-After`/overall deadlines and stable idempotency keys are configured.
- [ ] Retry layers share one budget/owner to avoid amplification.
- [ ] Kafka pause/resume checks `isContainerPaused` (Spring Kafka 3.x), poll/rebalance/offset semantics.
- [ ] Rabbit stop/start tested for prefetched/unacked/requeue behavior.
- [ ] Remote chunking manager/worker requests/replies have correlation and duplicate handling.
- [ ] Remote partitioning workers enforce liveness/fencing before re-dispatching the same partition.
- [ ] Durable backlog/manifest/outbox survives worker/manager crashes.
- [ ] Worker claim/lease expiry and generation conflicts are handled.
- [ ] Business writers are idempotent by business key/version.
- [ ] If repository and writer use separate datasources, reconciliation catches both duplicates and missing rows.
- [ ] Committed throughput, p99, queue age, 429/503s, Hikari pending, and `STOPPING` duration are monitored.
- [ ] Phased recovery ramp-up can fall back to `PAUSED` when metrics degrade.
- [ ] SLAs include pause duration, catch-up, validation, and publishing.
- [ ] Failure drills cover pre/post-DB commit, lost ACKs/replies, crashes, and rolling updates.
- [ ] `BATCH_*` statuses are never modified directly to fake a pause.
- [ ] Manual holds never auto-resume without explicit operator release.
- [ ] Downstream outputs are published only after policy-compliant reconciliation.

## 24. Self-Check Questions

1. Why can `Thread.sleep` inside a chunk processor exhaust the Hikari connection pool?
2. How do admission pause, graceful `JobExecution` stop, and Kafka listener pause differ?
3. When `JobOperator.stop(executionId)` returns, is the `JobExecution` already `STOPPED`?
4. When should you use `JobOperator.restart(executionId)` instead of generating a new `run.id`?
5. Why might a remote worker remain `STARTED` after the manager loses connectivity?
6. Which three signals help confirm a pause is genuinely in effect?
7. What does a Spring Kafka container do with `poll()` while paused?
8. How does `isPauseRequested()` differ from `isContainerPaused()` in Spring Kafka 3.x?
9. Can a stopped Rabbit listener still finish processing prefetched messages?
10. Why are broker ACK and business DB commit not automatically atomic?
11. What is needed so work claimed before a dispatcher crashes is not lost?
12. How does a lease/fencing token differ from an idempotency key?
13. Why shouldn't a manual hold automatically expire when p95 drops?
14. What phenomenon does hysteresis prevent?
15. How can you prevent a rolling update from breaching global API quotas?
16. With 8 in-flight API calls and 0.4 s average latency, roughly what is the max ideal requests/s?
17. If upstream emits 150 items/s while downstream handles only 20 items/s, how much does backlog grow in one minute?
18. Why can adding worker threads when HTTP `429`s spike make things worse?
19. If `JobRepository` and the business DB commit independently, what risks arise on a crash during pause?
20. Why can't an idempotent writer fix missing rows when a checkpoint advances prematurely?
21. Why can an outbox dispatcher that marks `SENT` after publishing still send duplicates?
22. What goes wrong when a controller only stores a boolean `paused` inside each pod?
23. During ramp-up, should capacity step up by a timer or by committed throughput and error budget?
24. If 480,000 items remain at 200 items/s real throughput, what is the minimum catch-up time?
25. When should a `JobExecution` explicitly fail/stop rather than waiting on downstream forever?

**Hints:** (1) Waiting inside transactions/workers holds resources. (2) Three control planes: admission, Batch lifecycle, broker consumption. (3) No, it only submits a stop request. (4) After verifying `STOPPED`/`FAILED` status, snapshot/context, and liveness. (5) Old worker may still be running or unable to write status. (6) Admission rate at 0, in-flight draining, actual status/container state. (7) Continues polling per contract to keep group membership. (8) Requested vs. actual. (9) Yes, depending on `forceStop`/prefetch/container. (10) Two separate resource transaction domains. (11) Durable lease TTL/retry state. (12) Local ownership vs. preventing duplicate effects at destination. (13) Operator ownership and ongoing maintenance. (14) Prevents flapping. (15) Shared limiter or per-pod budget sized for max simultaneous pods. (16) `8/0.4=20/s`. (17) `(150-20)×60=7,800`. (18) Retry amplification / quota saturation. (19) Business committed with stale checkpoint, or checkpoint advanced ahead of business commit. (20) Skipped items are never replayed. (21) Crash after publish before marking `SENT`. (22) Inconsistent across pods, loses audit/state on restart. (23) Metrics and hysteresis. (24) `480,000/200=2,400s=40 minutes` before overhead. (25) When recovery budget/SLA is exhausted or work lacks a bounded deadline.

## References

- [Spring Batch 5.2 — Advanced Metadata Usage: Stopping a Job](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): cooperative `JobOperator.stop`, statuses/restarts, and crash handling.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, checkpoints.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and `throttleLimit` deprecated since 5.0.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): metadata transactions and isolation.
- [Spring Batch 5.2 — JobOperator API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `stop`/`restart`.
- [Spring Kafka — Pausing and Resuming Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/pause-resume.html): `pause()`/`resume()`, polling while paused, and `pauseImmediate`; check `isContainerPaused()` per Spring Kafka 3.x API.
- [Spring Kafka 3.3 — MessageListenerContainer API](https://docs.spring.io/spring-kafka/docs/3.3.10/api/org/springframework/kafka/listener/MessageListenerContainer.html): `isPauseRequested()` and `isContainerPaused()`.
- [Spring Kafka — Listener Container Properties](https://docs.spring.io/spring-kafka/reference/kafka/container-props.html): `pauseImmediate`, `pollTimeoutWhilePaused`, and consumer container behavior.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): listener registry, `start`/`stop`, and `forceStop`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, shutdown/`forceStop` behavior.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries and `@Transactional`.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): bounded executors and shutdown behavior.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): in-flight/unacked deliveries in RabbitMQ.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory pressure and worker crash conditions.

**Core takeaway:** **Pausing on downstream overload must stop admitting new work at a safe boundary, never hold threads/JDBC transactions to sleep.** For finite Spring Batch jobs, use **cooperative stop → verify `STOPPED` and checkpoints → restart the same `JobInstance`** when ready. For message-driven workers, use **Kafka listener pause/resume or Rabbit listener lifecycles** matching their semantics, while still handling in-flight work, ACKs/replies, redeliveries, and remote worker ownership. Only a durable admission policy with hysteresis, cluster-wide quotas, retry budgets, outbox/idempotency, and metric-driven ramp-up lets a job recover without data loss or repeated overload.
