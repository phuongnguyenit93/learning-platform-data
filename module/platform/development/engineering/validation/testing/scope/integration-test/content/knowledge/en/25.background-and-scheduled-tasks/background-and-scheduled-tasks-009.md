# Cleaning Up Executors, Schedulers, and Job State After Tests

## Learning Objectives

An integration test creates a report export job, verifies the API returns `202 Accepted`, and exits. Seconds later, an `@Scheduled`-triggered worker keeps running, picks up deleted fixtures, writes rows back into PostgreSQL, or sends events to a shared broker. A second test passes alone yet fails randomly in the full suite. Elsewhere, a test calls `executor.shutdown()` in `@AfterEach` to "clean up", causing `RejectedExecutionException` in later tests sharing the Spring `ApplicationContext`. All of these are **integration-test resource lifecycle bugs**, not necessarily bugs in job-processing algorithms.

This lesson belongs to the **Background and Scheduled Tasks** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module scope is designing integration tests verifying real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites. This lesson focuses on **completing, stopping, cancelling schedules, reclaiming threads, and cleaning up state after each test**.

After this lesson, you will be able to:

- Distinguish the lifecycles of **test methods**, **Spring `ApplicationContext`**, **executors**, **schedulers**, **database jobs**, and **out-of-process consumers/workers**.
- Identify which resources can be cleaned in `@AfterEach`, which must live until context shutdown, and when a dedicated context is needed.
- Use `Future`/`ScheduledFuture`, interruption, `shutdown`, `shutdownNow`, and bounded `awaitTermination` without introducing races or masking errors.
- Design a job processor with durable state, leases, retries, cancellation, and idempotency so recovery works after tests/crashes.
- Use Spring `@Scheduled`, `@Async`, `ThreadPoolTaskExecutor`, `ThreadPoolTaskScheduler`, and `@PreDestroy` within proper ownership.
- Write integration tests with **JUnit 5, Spring TestContext, PostgreSQL Testcontainers, Awaitility**, controllable clocks, and fault gates to verify work has settled cleanly.
- Catch thread leaks, pending scheduled tasks, stuck `RUNNING` jobs, duplicate side effects, late writes, and flaky teardown in CI.
- Avoid confusing `@DirtiesContext`, test transaction rollbacks, or DB cleanup with cancelling already-running tasks.

## 1. One Test Has Multiple Overlapping Lifecycles

In background workflows, lifecycles do not align:

| Resource | Owner | Can Outlive Test Method? | What to Verify |
| --- | --- | --- | --- |
| JUnit test method and fixtures | JUnit/test | Should not, unless controlled shared fixture | `@AfterEach`, IDs, and cleanup |
| Spring `ApplicationContext` | Spring TestContext cache | **Yes**, reused across classes | Do not shut down shared beans per test |
| `ThreadPoolTaskExecutor` bean | Spring context | **Yes**, until context shutdown | Queues, tasks, lifecycle |
| `ThreadPoolTaskScheduler` bean | Spring context | **Yes**, and keeps ticking | Scheduled futures, pause/cancel |
| Running `@Async` task | Executor/worker thread | **Yes**, if test doesn't wait | Future/terminal state, cooperative cancel |
| `@Scheduled` invocation | Scheduler thread | **Yes**, even after last assertion | Disable/manual trigger or quiesce |
| PostgreSQL `background_jobs` row | Database | **Yes**, after request commits | Per-test rows, statuses, leases, cleanup |
| Kafka record/consumer | Broker and group | **Yes**, per retention/offsets | Event ID/group isolation, bounded drain |
| Remote HTTP operation/file | External dependency | **Yes**, even if DB rolls back | Reconcile/clean up by operation ID |
| Container/client JVM threads | Library/runtime | Yes, managed by driver/client | Close by exact owner, avoid global cleanup |

**Key takeaway:** "The test finished" does not mean "every async task finished". Teardown must not merely delete a database row without knowing which workers still hold references to it.

### Early Warning Signs of Insufficient Cleanup

- Passes solo; fails only when running the full module.
- Logs keep printing cleaned-up fixture `jobId`s after the test ends.
- Jobs from an earlier test get picked up by the scheduler during the next test.
- Threads named `job-worker-...` remain alive after context close.
- Queues grow across tests until test 30 slows down or exhausts resources.
- `RejectedExecutionException` appears after an earlier test called `shutdown()`.
- PostgreSQL test fixture rolled back, yet another worker thread still committed.
- Kafka consumers receive late messages and recreate cleaned-up state.

## 2. Running Example: Report Export Job API

This lesson uses a **Report Export Service**:

1. Client calls `POST /api/report-exports`.
2. Service creates a `background_jobs` row with status `READY` in PostgreSQL and returns `202 Accepted` with `jobId`.
3. A scheduled dispatcher runs `runDueOnce()`, conditionally claims jobs, and submits them to an executor.
4. Worker creates a report file or writes `job_outputs`, then marks `SUCCEEDED`.
5. If external dependencies fail transiently, worker marks `RETRY` with `next_run_at`.
6. Clients can `GET /api/report-exports/{jobId}` to inspect state.
7. Tests must ensure fixture jobs reach quiescence before cleanup.

~~~mermaid
flowchart LR
    U["Client"] --> A["POST /api/report-exports"]
    A --> D["PostgreSQL background_jobs: READY"]
    S["Scheduled dispatcher"] --> C["Claim READY/RETRY in tx"]
    D --> C
    C --> Q["Bounded ThreadPoolTaskExecutor"]
    Q --> W["ReportJobWorker"]
    W --> O["File/HTTP/Kafka side effect"]
    W --> F["DB: SUCCEEDED / RETRY / FAILED"]
    T["JUnit test"] --> S
    T --> X["Await terminal + drain + cleanup"]
    F --> X
~~~

**Critical boundaries in the diagram:** API requests and scheduled workers typically run on separate threads/transactions. The `READY` row must **commit before the dispatcher reads it**. An `@Transactional` test method wrapping a MockMvc request can leave rows invisible to the worker inside an uncommitted transaction.

## 3. Three Types of Cleanup to Keep Separate

### 3.1. Cleaning Fixture Data

Delete `background_jobs`, `job_outputs`, audit/outbox rows, temp files, and message namespaces **owned exclusively by the current test**. Do this only once no task remains that could recreate the data.

### 3.2. Cleaning In-Flight Work

Wait for test-initiated tasks to finish, or request cancel/stop per **explicit policy**, then confirm tasks genuinely stopped. Never conclude a task stopped solely because `Future.cancel(true)` returned `true`.

### 3.3. Cleaning Infrastructure/Lifecycle

Spring-managed executors/schedulers, HTTP clients, Kafka consumers, and Testcontainers are closed by their **owners** at context/class/suite level. Never shut down a shared bean in `@AfterEach` if other tests reuse the same context.

~~~mermaid
flowchart TD
    A["Test assertions complete"] --> B["Block creating new work for fixture"]
    B --> C["Await or cancel in-flight tasks"]
    C --> D{"Quiescent?"}
    D -->|No, deadline expired| E["Fail test + capture diagnostics"]
    D -->|Yes| F["Delete fixture DB rows / files / messages"]
    F --> G["Reset test gates + clock + stubs"]
    G --> H["Keep context/containers alive per owner lifecycle"]
~~~

**Quiescence** is the state where no fixture work is running, queued, or scheduled to refire and mutate fixture data. A row showing `SUCCEEDED` is important business evidence yet **insufficient** if the task still runs post-status off-DB side effects.

## 4. Distinguishing Executor, Scheduler, and Job State

| Component | Responsibility | Not Responsible For |
| --- | --- | --- |
| `Executor`/`TaskExecutor` | Runs work on worker threads | Persisting results durably or deciding job retries |
| `TaskScheduler` | Decides when to start/tick | Guaranteeing single-execution business transactions |
| `Future` | Observes/cancels one submission | Ensuring remote side effects did not happen |
| `ScheduledFuture` | Handle to cancel a cancellable schedule | Deleting DB job state |
| `background_jobs` row | Source of truth for durable workflow | Stopping a running Java thread by itself |
| `lease_owner`/`lease_until` | Coordinates workers against double-claims | Blocking stale workers from external effects without idempotency |
| `@DirtiesContext` | Tells Spring TestContext to drop cached context | Cancelling external records/operations |
| `@Transactional` test | Rolls back JDBC on test thread | Rolling back worker, HTTP server, or object-store threads |
| `Testcontainers` | Provides isolated DB/broker/runtimes | Replacing cleanup logic when context/tests share containers |

**A job marked `FAILED` in the database does not mean its worker thread terminated** if code updated status before finishing cleanup work. Conversely, a finished task can leave a row `RUNNING` if the process crashed before updating status.

## 5. State Machine of a Background Job

Example states:

- `READY`: awaiting claim, `next_run_at` reached.
- `RUNNING`: has worker owner/token, lease unexpired.
- `RETRY`: retryable attempt failed; awaiting next run time.
- `SUCCEEDED`: business effect completed and committed.
- `FAILED`: attempts exhausted or permanent failure, with error code/audit.
- `CANCEL_REQUESTED`: stop requested if workflow supports safe cancellation.
- `CANCELLED`: confirmed no remaining work per policy.

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: claim
    RUNNING --> SUCCEEDED: effect + state commit
    RUNNING --> RETRY: retryable failure
    RUNNING --> FAILED: permanent / budget exhausted
    RUNNING --> CANCEL_REQUESTED: cancel requested
    CANCEL_REQUESTED --> CANCELLED: worker confirms stop
    CANCEL_REQUESTED --> SUCCEEDED: already committed before cancel
    RETRY --> RUNNING: next_run_at reached
    RUNNING --> RUNNING: lease recovery / new owner
    READY --> CANCELLED: cancel before execution
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

### Invariants to Check

1. No two active workers execute non-idempotent effects concurrently for one job.
2. Only the worker holding a **valid lease token** may mark completion; stale workers never overwrite state.
3. `SUCCEEDED` is recorded **after** required business effects commit or providers confirm per contract.
4. Retries with the same `jobId`/`operationId` create no duplicate effects.
5. `RUNNING` jobs with expired leases have a recovery path; never stuck permanently.
6. `CANCELLED` is never written merely from `cancel(true)` while side effects may still be happening.
7. Fixture cleanup never deletes a job that can still re-run.
8. Terminal states never revert to `READY` on duplicate ticks/events.
9. Tenant A's jobs cannot be read/cancelled by tenant B.
10. After a test ends, no task/queued retry/tick can touch that test's `jobId`.

## 6. PostgreSQL Schema for Leased Job State

Illustrative PostgreSQL migration:

~~~sql
CREATE TABLE background_jobs (
    job_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    owner_sub VARCHAR(120) NOT NULL,
    job_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'READY','RUNNING','RETRY',
            'SUCCEEDED','FAILED',
            'CANCEL_REQUESTED','CANCELLED')),
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (attempt_count >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 3
        CHECK (max_attempts > 0),
    next_run_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(100),
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

CREATE INDEX idx_background_jobs_due
    ON background_jobs(next_run_at, job_id)
    WHERE status IN ('READY','RETRY');

CREATE INDEX idx_background_jobs_expired_lease
    ON background_jobs(lease_until)
    WHERE status = 'RUNNING';

CREATE TABLE job_outputs (
    job_id UUID PRIMARY KEY
        REFERENCES background_jobs(job_id),
    content_hash CHAR(64) NOT NULL,
    storage_key VARCHAR(160),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

`job_outputs.job_id` UNIQUE/PK acts as a **database idempotency layer**: if two attempts write the same logical output, only one output row exists. For external HTTP/files/object storage, dedicated idempotency keys or cleanup/reconciliation are needed; SQL uniqueness does not roll back or dedupe already-executed external side effects.

### Test Cleanup State to Track

Keep a dedicated `Set<UUID> createdJobIds` per test to identify rows to clean up. Do not rely on table-wide `DELETE FROM background_jobs`. If `job_attempts`, outbox, audits, retry messages, or object keys exist, cleanup must follow FK/ownership order.

## 7. Claiming Jobs in Short Transactions Without Holding Locks During Long Work

Pick one due job using PostgreSQL row locking/`SKIP LOCKED` and transition to `RUNNING` **in the same transaction**:

~~~sql
WITH picked AS (
    SELECT job_id
    FROM background_jobs
    WHERE (
        status IN ('READY', 'RETRY')
        AND next_run_at <= :now
    )
    OR (
        status = 'RUNNING'
        AND lease_until < :now
    )
    ORDER BY next_run_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE background_jobs AS j
SET status = 'RUNNING',
    attempt_count = j.attempt_count + 1,
    lease_owner = :workerId,
    lease_token = :newToken,
    lease_until = :leaseUntil,
    updated_at = :now
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.lease_token, j.attempt_count;
~~~

This illustrative PostgreSQL SQL runs via Spring JDBC with named parameters or positional placeholders. `SKIP LOCKED` lets multiple dispatchers claim distinct rows without waiting on each other's locks. **Never** hold this transaction open while generating reports, uploading files, or calling HTTP.

### Enforcing Attempt Budgets on Expired Leases

The query needs logic checking `attempt_count < max_attempts` or a branch marking exhausted jobs `FAILED` **before claiming**. Otherwise, an expired `RUNNING` job would be reclaimed infinitely. Treat this as a mandatory implementation requirement and write a test.

A crashed worker can leave a job `RUNNING` until lease expiry. Another worker reclaims with a **new token**. The old token must be forbidden from marking `SUCCEEDED` or `FAILED` after replacement.

### Consistent Clock Source

Here `next_run_at` and `lease_until` compare against `:now` supplied by an application `Clock`. You may alternatively choose database `CURRENT_TIMESTAMP`. **Never mix** a fake Java `Clock` with DB `NOW()` expecting test clock advances to expire leases properly. Pick one time source by design and test consistently.

## 8. Workers Finalize State Using Lease Tokens

After executing business effects, the worker updates state conditionally:

~~~sql
UPDATE background_jobs
SET status = 'SUCCEEDED',
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    finished_at = :now,
    updated_at = :now
WHERE job_id = :jobId
  AND status = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_token = :leaseToken;
~~~

Assert `updatedRows == 1` to confirm the attempt still holds the lease. If 0 rows update, another owner reclaimed due to expiry or cancellation; the stale worker **must not** overwrite the new state.

### Two Pitfalls to Avoid

- **Stale workers still causing side effects:** checking lease tokens at DB update cannot undo emails, uploads, or payments already sent. External effects must be idempotent by `jobId`/`operationId` or fenced/reconciled per provider contract.
- **Splitting business effects and success status across transactions:** within one PostgreSQL DB, commit `job_outputs` and `SUCCEEDED` together with token guards against stale attempts. Across external storage/HTTP, no atomic rollback exists with PostgreSQL; use outbox/idempotency/reconciliation.

### Illustrative Repository Method

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class JobCompletionRepository {
    private final JdbcTemplate jdbc;

    JobCompletionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean markSucceeded(
            UUID jobId, String workerId,
            UUID token, String sha256, Instant now) {

        // Lock and verify token before creating DB effect.
        var current = jdbc.queryForList("""
            SELECT lease_token, status, lease_owner
            FROM background_jobs
            WHERE job_id = ?
            FOR UPDATE
            """, jobId);

        if (current.size() != 1
                || !"RUNNING".equals(current.get(0).get("status"))
                || !workerId.equals(current.get(0).get("lease_owner"))
                || !token.equals(current.get(0).get("lease_token"))) {
            return false;
        }

        jdbc.update("""
            INSERT INTO job_outputs(job_id, content_hash)
            VALUES (?, ?)
            ON CONFLICT (job_id) DO NOTHING
            """, jobId, sha256);

        int updated = jdbc.update("""
            UPDATE background_jobs
            SET status='SUCCEEDED',
                lease_owner=NULL,
                lease_token=NULL,
                lease_until=NULL,
                finished_at=?,
                updated_at=?
            WHERE job_id=?
              AND status='RUNNING'
              AND lease_owner=?
              AND lease_token=?
            """,
            java.sql.Timestamp.from(now),
            java.sql.Timestamp.from(now),
            jobId, workerId, token);

        if (updated != 1) {
            throw new IllegalStateException(
                "Lost lease during completion");
        }
        return true;
    }
}
~~~

With PostgreSQL, `SELECT ... FOR UPDATE` and updates share the transaction; row locks hold until commit while recording output/state. Generating report bytes or calling external services belongs **outside** long DB transactions, passing results/digests into the guarded completion method. If outputs can pre-exist, `ON CONFLICT DO NOTHING` needs content/idempotency verification in case two attempts produced different hashes; never silently accept incompatible outputs.

## 9. Spring Executor: Bounded Queue and Ownership

Configure an executor with explicit name, sizing, and shutdown policy:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class BackgroundExecutorConfiguration {

    @Bean("reportJobExecutor")
    ThreadPoolTaskExecutor reportJobExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("report-job-worker-");

        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);
        executor.initialize();
        return executor;
    }
}
~~~

**Why these settings matter:**

- Bounded `queueCapacity` prevents unbounded backlogs and JVM OOMs.
- `AbortPolicy` makes overload rejections explicit; the app must release leases and retry later. `CallerRunsPolicy` can run tasks directly on dispatcher/request threads, altering semantics and causing blocking.
- `ThreadNamePrefix` helps measure and diagnose module-owned threads instead of a generic JVM pool.
- `setWaitForTasksToCompleteOnShutdown(true)` requests graceful drain on shutdown; `awaitTerminationSeconds` caps the wait. This does not guarantee tasks stop on time if they ignore interruption or block on external I/O.
- The executor is a Spring bean. **Spring manages shutdown when the context closes**; never call `executor.shutdown()` from individual tests when contexts are cached.

### When a Test Needs Its Own Executor

Create an executor scoped strictly to the test with `@AfterEach` shutting it down, **or** use an isolated context with `@DirtiesContext(classMode=AFTER_CLASS)`. Those two options differ: if the executor is injected as a singleton in a shared Spring context, shutting it down in one test breaks subsequent tests. Keep dependency injection ownership and lifecycles explicit.

## 10. `@Async` Does Not Automatically Make Tests Wait

An asynchronous service:

~~~java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ReportJobAsyncWorker {
    private final ReportJobProcessor processor;

    ReportJobAsyncWorker(ReportJobProcessor processor) {
        this.processor = processor;
    }

    @Async("reportJobExecutor")
    public CompletableFuture<Void> run(ClaimedJob claim) {
        processor.process(claim);
        return CompletableFuture.completedFuture(null);
    }
}

record ClaimedJob(
        UUID jobId, UUID leaseToken, String workerId
) {}
~~~

`ReportJobProcessor` is the application service holding output creation, error classification, and state updates; `process` runs on the executor thread when `@Async` executes through the Spring proxy with `@EnableAsync` active. **Self-invocation** (`this.run(...)` inside the same bean) bypasses the proxy and runs synchronously, producing false-green tests.

### What to Know About CompletableFuture

- `@Async` methods returning `CompletableFuture` let callers observe errors via `get`/`whenComplete`.
- `CompletableFuture.cancel(true)` **does not guarantee interrupting the underlying worker** in all implementations; on standard `CompletableFuture`, `mayInterruptIfRunning` does not necessarily interrupt the thread. Never cite it as proof a job stopped.
- Taking a `Future` directly from `ExecutorService.submit(...)` sends an interrupt request on `cancel(true)`, yet code must cooperate with interruption and external resources do not roll back automatically.
- With `@Async void`, exceptions surface only to `AsyncUncaughtExceptionHandler`, which is hard to observe in integration tests. For critical jobs, persist outcomes in the DB and/or return a `Future`.

### Testing a Real `@Async` Method

~~~java
@Test
void asyncWorkerCompletesAndPersistsOutcome()
        throws Exception {
    ClaimedJob claim = seedCommittedReadyThenClaim();

    CompletableFuture<Void> future =
        asyncWorker.run(claim);

    future.get(10, java.util.concurrent.TimeUnit.SECONDS);

    await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(claim.jobId()))
                .isEqualTo("SUCCEEDED"));
}
~~~

`seedCommittedReadyThenClaim`, `asyncWorker`, and `jobStatus` are test fixture helpers/beans. Tests must go through the Spring bean proxy so `@Async` genuinely uses the executor. `future.get` only confirms the async method code returned; to prove business outcomes, **query the committed DB** or external effects.

## 11. Scheduler: Do Not Let Auto-Ticks Corrupt Fixtures

A typical scheduled tick:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.jobs.scheduler.enabled",
    havingValue = "true",
    matchIfMissing = true)
class ReportJobScheduledTrigger {
    private final ReportJobDispatcher dispatcher;

    ReportJobScheduledTrigger(ReportJobDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(
        fixedDelayString =
            "${app.jobs.scheduler.fixed-delay-ms:10000}")
    public void tick() {
        dispatcher.runDueOnce();
    }
}
~~~

Automatic schedulers can fire **before a test attaches fault gates or HTTP stubs**, or fire between two assertions. To test worker logic deterministically, disable auto-ticks and invoke **the same dispatcher code** from tests:

~~~yaml
# application-integration-test.yml
app:
  jobs:
    scheduler:
      enabled: false
      fixed-delay-ms: 10000
~~~

This property must be set before Spring context startup; `@ConditionalOnProperty` skips creating the trigger bean when disabled. Tests still invoke `dispatcher.runDueOnce()` to exercise real claiming + executor + job processor + DB without mocking the dispatcher.

### Never Turn Off Production Scheduling and Claim `@Scheduled` Was Tested

Tests with `enabled=false` prove **manually triggered business paths**, not that `@Scheduled` fires on schedule. Create one or a few dedicated tests with scheduling enabled in an isolated context, short deterministic intervals, and owner-controlled context shutdown afterward. This split keeps most CI fast while maintaining real evidence for scheduler wiring.

## 12. `TaskScheduler` and `ScheduledFuture` Must Be Cancelled by the Right Owner

For dynamically registered schedules, retain handles explicitly:

~~~java
import java.time.Duration;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.stereotype.Component;

import jakarta.annotation.PreDestroy;

@Component
class DynamicReportTicker {
    private final TaskScheduler scheduler;
    private final ReportJobDispatcher dispatcher;
    private final AtomicReference<ScheduledFuture<?>> handle =
        new AtomicReference<>();

    DynamicReportTicker(
            TaskScheduler scheduler,
            ReportJobDispatcher dispatcher) {
        this.scheduler = scheduler;
        this.dispatcher = dispatcher;
    }

    synchronized void start() {
        if (handle.get() != null) return;

        ScheduledFuture<?> scheduled =
            scheduler.scheduleWithFixedDelay(
                dispatcher::runDueOnce,
                Duration.ofSeconds(10));

        handle.set(scheduled);
    }

    synchronized void stop() {
        ScheduledFuture<?> scheduled =
            handle.getAndSet(null);
        if (scheduled != null) {
            scheduled.cancel(false);
        }
    }

    @PreDestroy
    void close() {
        stop();
    }
}
~~~

`ScheduledFuture.cancel(false)` requests no further runs per cancellation contract, yet **does not interrupt an in-flight invocation**. For quiescence, await completion of running invocations using a dedicated barrier/monitor. `cancel(true)` may request interruption, yet does not reverse external HTTP/DB transactions; tasks must cooperate with interrupts and support recovery.

**Race hazard:** right after `stop()`, a tick just submitted by the scheduler may still be running, or the dispatcher may already have submitted work to the executor. Stopping the timer **does not replace** draining the executor and checking in-flight DB jobs.

### Configuring a Dedicated Scheduler Bean If Needed

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class ReportSchedulerConfiguration {
    @Bean("reportTaskScheduler")
    ThreadPoolTaskScheduler reportTaskScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("report-job-clock-");
        scheduler.setRemoveOnCancelPolicy(true);
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(10);
        scheduler.initialize();
        return scheduler;
    }
}
~~~

`setRemoveOnCancelPolicy(true)` removes cancelled tasks from the underlying scheduled executor queue instead of holding them until their scheduled deadline. When multiple `TaskScheduler` beans exist, wire `@Scheduled` explicitly (via qualifier/scheduler attribute per Spring version); never assume it selects the right bean automatically.

## 13. Shutdown, shutdownNow, awaitTermination, and Interrupts

For an `ExecutorService` **created and owned by the test itself**:

~~~java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void closeOwnedExecutor(
        ExecutorService pool, Duration deadline) {

    pool.shutdown(); // Reject new tasks; let existing tasks finish.
    boolean terminated = false;
    try {
        terminated = pool.awaitTermination(
            deadline.toMillis(), TimeUnit.MILLISECONDS);
        if (!terminated) {
            pool.shutdownNow(); // Request interrupts, return pending tasks.
            terminated = pool.awaitTermination(
                1, TimeUnit.SECONDS);
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw new AssertionError(
            "Interrupted while draining test executor",
            interrupted);
    }

    if (!terminated) {
        throw new AssertionError(
            "Test executor did not terminate within deadline");
    }
}
~~~

**Never call this helper on a Spring-managed shared `ThreadPoolTaskExecutor` in every test.** It applies to executors instantiated in test scope, such as test-owned `Executors.newFixedThreadPool(...)`. When the Spring context closes, the framework shuts down Spring-managed executors; test leaks/termination at that lifecycle boundary.

### Distinguishing Three Commands

| Command | Meaning | Does Not Guarantee |
| --- | --- | --- |
| `shutdown()` | Stops accepting new submissions; lets existing tasks finish per policy | Instant termination of all tasks |
| `shutdownNow()` | Attempts to interrupt running tasks, returns unstarted queue | Running tasks actually stop or roll back side effects |
| `awaitTermination(timeout)` | Waits up to deadline for executor termination | Business jobs hold valid terminal states if tasks swallowed errors |
| `Future.cancel(true)` | Requests cancel/interrupt depending on `Future` type | Unexecuted external operations |
| `Thread.interrupt()` | Sets interrupt flag / wakes certain blocking calls | Immediate halt of arbitrary APIs/I/O |

### Cooperative Interruption

~~~java
void generateReport() throws InterruptedException {
    for (int page = 0; page < 1000; page++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Report job cancelled");
        }
        renderPage(page);
    }
}
~~~

When catching `InterruptedException` to halt, preserve semantics:

~~~java
try {
    blockingCallThatMayInterrupt();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Transition to cancellation/retry state per policy;
    // do not continue business effects as if nothing happened.
    throw new JobInterruptedException("Job interrupted", ex);
}
~~~

`JobInterruptedException` is an application exception. Interruption is not proof a "job was cancelled"—a payment/email/upload may already have succeeded remotely. Reconcile by stable `jobId`/`operationId` rather than assuming rollback.

## 14. When the Executor Rejects a Job After Claiming

A subtle race: the dispatcher claims a job from PostgreSQL, sets `RUNNING`, and then `executor.execute(...)` rejects due to a full queue or shutting-down executor. Swallowing that exception leaves the job `RUNNING` with zero active workers until lease expiry.

~~~java
import java.time.Clock;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class ReportJobDispatcher {
    private final JobClaimStore store;
    private final ReportJobProcessor processor;
    private final ThreadPoolTaskExecutor executor;
    private final Clock clock;

    ReportJobDispatcher(
            JobClaimStore store,
            ReportJobProcessor processor,
            @Qualifier("reportJobExecutor")
                ThreadPoolTaskExecutor executor,
            Clock clock) {
        this.store = store;
        this.processor = processor;
        this.executor = executor;
        this.clock = clock;
    }

    public int runDueOnce() {
        int submitted = 0;
        for (int i = 0; i < 5; i++) {
            var claim = store.claimOne(clock.instant());
            if (claim.isEmpty()) break;

            try {
                executor.execute(
                    () -> processor.process(claim.get()));
                submitted++;
            } catch (TaskRejectedException rejected) {
                store.releaseForRetry(
                    claim.get(), clock.instant(),
                    "EXECUTOR_REJECTED");
            }
        }
        return submitted;
    }
}
~~~

`JobClaimStore` must implement short `@Transactional` methods committing claims **before submission** and releasing/retrying under lease-token guards. With raw `ExecutorService` instead of Spring `TaskExecutor`, rejections throw `RejectedExecutionException`; catch the exact type for your interface/runtime.

| Failure Window | Possible DB State | Proper Recovery |
| --- | --- | --- |
| Before claim commit | `READY`/`RETRY` | Claimed later |
| Claim commits then crash before execute | `RUNNING`, lease owner set | Lease expiry/reaper |
| Full queue rejects execute | `RUNNING` without task | Token-guarded release to `RETRY` |
| Worker throws before state update | `RUNNING` | Catch/finally recovery or lease expiry |
| Worker external effect OK, DB update fails | Side effect may exist | Idempotency/reconciliation |
| Test shuts down shared executor mid-suite | Bean terminated, submissions reject | Let Spring manage bean lifecycle |

Never catch every `RuntimeException` and blame a full queue. A `NullPointerException` in the dispatcher is a programming bug and must surface clearly.

## 15. A Terminal Job Does Not Prove the Executor Is Quiescent

At least two forms of evidence are needed together:

1. **DB/business:** job is `SUCCEEDED`, `FAILED`, or `CANCELLED` per contract, and side effects committed or reconciled.
2. **Execution lifecycle:** every accepted submission for the fixture finished; no workers remain running, queued, or scheduled to re-trigger that job.

~~~mermaid
flowchart TD
    A["Job state terminal"] --> B{"Accepted submissions finished?"}
    B -->|No| W["Not quiescent yet"]
    B -->|Yes| C{"Can scheduler/queue re-run fixture?"}
    C -->|Yes| W
    C -->|No| D{"External side effects settled?"}
    D -->|No| W
    D -->|Yes| E["Safe to clean up fixture"]
~~~

A test-only probe should track **accepted, started, completed, rejected** per job ID. Example:

~~~java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class JobExecutionProbe {
    private final ConcurrentHashMap<UUID, AtomicInteger> accepted =
        new ConcurrentHashMap<>();
    private final ConcurrentHashMap<UUID, AtomicInteger> finished =
        new ConcurrentHashMap<>();

    void accepted(UUID id) {
        accepted.computeIfAbsent(id,
            key -> new AtomicInteger()).incrementAndGet();
    }

    void finished(UUID id) {
        finished.computeIfAbsent(id,
            key -> new AtomicInteger()).incrementAndGet();
    }

    boolean noAcceptedTasksOutstanding(UUID id) {
        int submitted = accepted.getOrDefault(
            id, new AtomicInteger()).get();
        int completed = finished.getOrDefault(
            id, new AtomicInteger()).get();
        return submitted == completed;
    }

    void forget(UUID id) {
        accepted.remove(id);
        finished.remove(id);
    }
}
~~~

**Usage:** increment `accepted` only when the executor actually accepts submission; wrap the `Runnable` in `try/finally` to increment `finished`, even if the processor throws. If incrementing `accepted` before `execute`, compensate on rejection. This simple probe does not see unsubmitted scheduled timers; proving quiescence also requires **disabling ticks or cancelling schedules** for the fixture before teardown.

Asserting `executor.getActiveCount()==0` alone is insufficient because tasks may wait in the queue; check future/accepted completions, queue depth, and zero remaining re-triggers.

## 16. Cancellation Is a Business Workflow, Not Just Interrupts

Three distinct points in time:

- **Not started:** `READY`/`RETRY` transitions to `CANCELLED` via conditional DB update; no worker should start.
- **`RUNNING`, before side effects:** transitions to `CANCEL_REQUESTED`; cooperative workers check state at safe points and mark `CANCELLED`.
- **Side effects already sent:** need actual outcome lookup and possible compensation; interrupting threads does not roll back remote HTTP/files/Kafka.

~~~mermaid
sequenceDiagram
    participant T as Test / Client
    participant D as Job DB
    participant W as Worker
    participant P as External API
    T->>D: CANCEL_REQUESTED
    W->>D: Read cancellation before safe step
    alt No external side effect yet
        W->>D: Mark CANCELLED by lease token
    else Call already sent
        W->>P: Reconcile stable operationId
        P-->>W: Succeeded / Failed / Unknown
        W->>D: Persist actual outcome
    end
~~~

**Never** claim `Future.cancel(true)` completely cancelled a task. It may interrupt a thread, yet code swallowing interrupts continues, and HTTP providers may already have finished the business action. Tests must observe DB state, remote fake state, and attempt termination—not just `future.isCancelled()`.

## 17. Controllable Clocks: Testing Retries/Leases Without Sleeping for Minutes

If business code scatters `Instant.now()`, tests can only `Thread.sleep` waiting for retries/leases. Inject `java.time.Clock` into repositories/processors:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant start) {
        this(new AtomicReference<>(start), ZoneId.of("UTC"));
    }

    private AdjustableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    void set(Instant time) {
        current.set(time);
    }

    void advance(Duration step) {
        current.updateAndGet(time -> time.plus(step));
    }

    @Override public Instant instant() {
        return current.get();
    }

    @Override public ZoneId getZone() {
        return zone;
    }

    @Override public Clock withZone(ZoneId zone) {
        return new AdjustableClock(current, zone);
    }
}
~~~

Testing a due job:

~~~java
@Test
void retryIsClaimedOnlyAfterDueTime() {
    UUID id = seedCommittedRetryJob(
        clock.instant().plus(Duration.ofMinutes(5)));

    assertThat(dispatcher.runDueOnce()).isZero();

    clock.advance(Duration.ofMinutes(5));
    assertThat(dispatcher.runDueOnce()).isEqualTo(1);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED"));
}
~~~

`seedCommittedRetryJob` is a test helper, not a Spring API. **Choose one consistent time source:** if SQL claims use DB `NOW()` instead of the injected `Clock`, advancing the fake clock will not advance due/lease times. Either use the system DB clock in clock integration tests, or pass `Instant` as `:now` in queries and assert against that clock.

Clocks for **business deadlines** are also not the `@Scheduled` internal clock; test real tick timing in a separate scheduler wiring test. When sharing a singleton `Clock` across a Spring context, reset it in `@BeforeEach` so artificial time does not bleed from earlier tests.

## 18. Spring Integration Test with Real PostgreSQL and Manual Scheduler

A JUnit 5 test class:

~~~java
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class ReportJobLifecycleIT {
    static final Instant BASE =
        Instant.parse("2026-01-01T00:00:00Z");

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration
    static class FixedTime {
        @Bean @Primary
        AdjustableClock jobTestClock() {
            return new AdjustableClock(BASE);
        }
    }

    @Autowired AdjustableClock clock;
    @Autowired JdbcTemplate jdbc;
    @Autowired ReportJobDispatcher dispatcher;
    @Autowired JobExecutionProbe probe;
    @Autowired ThreadPoolTaskExecutor reportJobExecutor;

    private final Set<UUID> jobIds = new HashSet<>();

    @BeforeEach
    void resetTestTime() {
        clock.set(BASE);
    }

    // @Test methods in the sections below.
}
~~~

**Conditions:** the project must implement the job dispatcher, processor, test probe bean, PostgreSQL migrations, and fixture helpers. `@ServiceConnection` requires Spring Boot 3.1+ for PostgreSQL containers; use Testcontainers JUnit 5 and Java 17+. Never replace PostgreSQL with H2 when claim logic depends on JSONB/`SKIP LOCKED`/transaction locking.

### Why Disable the Scheduler in Most Tests?

`@Scheduled` can run before tests register stubs or fault gates, causing races. Property `app.jobs.scheduler.enabled=false` must resolve **before context startup**, e.g., when creating Section 11's `@ConditionalOnProperty` component; tests still call `dispatcher.runDueOnce()`, keeping claim/executor/processor/DB real.

This **does not test `@Scheduled` auto-ticking on schedule**. Keep a separate test with the scheduler enabled in an isolated context, observing ticks and closing the context per lifecycle.

Never slap `@Transactional` on the whole test class just to roll back fixtures: workers run on different threads/transactions and external side effects do not roll back. Seed via committed transactions, query committed outcomes, and clean up explicitly by ID.

## 19. Testing the Happy Path and Evidence of Worker Completion

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.time.Duration;

@Test
void completedJobHasPersistedOutputAndNoInflightAttempt() {
    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);

    assertThat(dispatcher.runDueOnce()).isEqualTo(1);

    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED");
            assertThat(jobOutputCount(id)).isEqualTo(1);
            assertThat(probe.noAcceptedTasksOutstanding(id))
                .isTrue();
        });
}
~~~

`seedReadyJobCommitted`, `jobStatus`, and `jobOutputCount` are test-harness helpers, not built into Spring. With `JobExecutionProbe`, ensure it wraps submission and the worker's `finally`. Tests need no sleeps; Awaitility enforces a finite timeout and reports current state on failure.

**Important testing point:** producer/HTTP future success does not prove the worker committed output. `SUCCEEDED` state does not prove no post-update code is still running. Measure both DB output and completion barriers/accepted-vs-finished counts.

## 20. Testing Retries and State Cleanup Across Attempts

Use a fault gate keyed by `jobId`, failing only the first two attempts:

~~~java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class JobFaultGate {
    private final ConcurrentHashMap<UUID, AtomicInteger> remaining =
        new ConcurrentHashMap<>();

    void failNext(UUID id, int attempts) {
        remaining.put(id, new AtomicInteger(attempts));
    }

    void beforeEffect(UUID id) {
        AtomicInteger count = remaining.get(id);
        if (count == null) return;

        int prev = count.getAndUpdate(
            n -> Math.max(0, n - 1));
        if (prev > 0) {
            throw new RetryableReportException(
                "Injected transient failure");
        }
    }

    void clear(UUID id) {
        remaining.remove(id);
    }
}
~~~

`RetryableReportException` is an application exception. The gate must run **before external effects**; if failing after effects, idempotency/reconciliation is required instead of relying on DB rollback.

~~~java
@Test
void retriesAreBoundedAndDoNotDuplicateOutput() {
    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);
    faultGate.failNext(id, 2);

    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("RETRY"));

    clock.advance(Duration.ofMinutes(1));
    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(jobStatus(id)).isEqualTo("RETRY"));

    clock.advance(Duration.ofMinutes(2));
    dispatcher.runDueOnce();
    await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(jobStatus(id)).isEqualTo("SUCCEEDED");
            assertThat(jobAttemptCount(id)).isEqualTo(3);
            assertThat(jobOutputCount(id)).isEqualTo(1);
        });
}
~~~

**Assumption:** backoff after attempt 1 is at most 1 minute, and after attempt 2 at most 2 minutes. For other policies, assert `next_run_at` directly and advance the clock to exact values rather than guessing. Before each tick, await the previous attempt persisting `RETRY` and **exiting the executor**; a `RETRY` row whose worker still occupies memory/HTTP can overlap if the next tick runs too early.

Clear `JobFaultGate` by exact ID in `@AfterEach`. Never reset a global fail flag when other tests may share the context.

## 21. Testing In-Flight Cancellation Needs a Safe Checkpoint

Use a test-only gate instead of sleep to hold the worker before external effects:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class BeforeEffectCheckpoint {
    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    void stopHere() throws InterruptedException {
        entered.countDown();
        if (!release.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Checkpoint timed out");
        }
    }
}
~~~

Test:

~~~java
@Test
void cancelBeforeSideEffectPreventsOutput()
        throws Exception {

    UUID id = seedReadyJobCommitted(
        "tenant-a", clock.instant());
    jobIds.add(id);
    var gate = checkpoints.installFor(id);

    try {
        dispatcher.runDueOnce();
        assertThat(gate.entered.await(5, TimeUnit.SECONDS))
            .isTrue();

        cancellationService.requestCancel(id, "tenant-a");

        gate.release.countDown();

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(jobStatus(id))
                    .isEqualTo("CANCELLED");
                assertThat(jobOutputCount(id)).isZero();
                assertThat(probe.noAcceptedTasksOutstanding(id))
                    .isTrue();
            });
    } finally {
        gate.release.countDown();
        checkpoints.remove(id);
    }
}
~~~

`checkpoints` and `cancellationService` are project test hooks/services. **Always release latches in `finally`**, even when assertions fail; otherwise threads stay blocked across tests. If the worker already sent a remote call before the checkpoint, cancellation must reconcile rather than blindly recording `CANCELLED`.

## 22. Testing Expired Leases and Stale Workers

Test two workers A/B on the same job:

1. A claims, receives `lease_token=A`, and is held by a gate at a safe point.
2. Test advances `Clock` past `lease_until`.
3. B reclaims per lease-expiry rules, receiving `lease_token=B`.
4. B commits `SUCCEEDED` + output.
5. Release A; A attempts to update using its old token; DB must return 0 rows.
6. Test awaits **both A and B exiting**, verifying exactly one output and zero state regressions.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant DB as PostgreSQL
    participant A as Worker A
    participant B as Worker B
    A->>DB: Claim token A
    T->>A: Hold before completion
    T->>T: Advance Clock > leaseUntil
    B->>DB: Reclaim token B
    B->>DB: Commit output + SUCCEEDED
    T->>A: Release
    A->>DB: Complete with stale token A
    DB-->>A: 0 rows, rejected
    T->>DB: Assert one output + final state
~~~

This test does not replace off-DB idempotency: stale workers can still call external APIs unless fencing/operation keys apply. For files/objects, use stable keys/checksums and compensation/cleanup; for payments, provider idempotency/reconciliation is required.

Release A in `finally` and wait for the worker to exit; deleting the job immediately on assertion failure lets A perform late writes or hold connections/row locks.

## 23. Fixture Teardown Order Is Part of the Contract

A proper `@AfterEach` must execute:

1. Prevent **new submissions** for fixture jobs (scheduler disabled or move `READY`/`RETRY` to tombstone/cancel states).
2. Release/cancel test-only latches holding workers.
3. Await completion of all accepted tasks for the fixture with a bounded deadline.
4. Confirm zero `RUNNING`/queued attempts/scheduled retries can still mutate the fixture.
5. Capture diagnostics if any task fails to stop: `jobId`, lease owner/token, queue size, attempt count, status, thread name.
6. Clean up external artifacts by ID (file/object store, HTTP fake state, event namespace) when safe.
7. Delete audit/outbox/output rows and `background_jobs` in a dedicated cleanup transaction respecting FKs.
8. Reset per-ID fault gates/probes and clocks. Never reset context-scoped global resources shared with other tests.
9. **Never shut down Spring executors/schedulers in `@AfterEach`.**

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.UUID;

void cleanupFixtureJobs(Set<UUID> fixtureIds) {
    for (UUID id : fixtureIds) {
        checkpoints.releaseIfPresent(id);
        cancellationService.requestCancelIfActive(id);
    }

    for (UUID id : fixtureIds) {
        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(
                    probe.noAcceptedTasksOutstanding(id))
                    .isTrue();
                assertThat(hasInflightOrQueuedAttempt(id))
                    .isFalse();
            });
    }

    for (UUID id : fixtureIds) {
        externalFixtureStore.cleanupForJob(id);
        fixtureCleanupRepository.deleteExactly(id);
        faultGate.clear(id);
        probe.forget(id);
        checkpoints.remove(id);
    }
}
~~~

**This is test-harness pseudocode:** `hasInflightOrQueuedAttempt` must combine DB state **and** submission tracking, not merely `status != RUNNING`. `requestCancelIfActive` must never flip `SUCCEEDED` to `CANCELLED` or abort unsettled external effects. Fixture cleanup must account for external consumer/HTTP worker threads beyond this executor if the workflow uses them.

### When Teardown Misses Its Deadline

Never delete rows anyway and report pass. Fail the test, capture diagnostics, and release all created latches so the suite does not hang. You may isolate/destroy the class context if a bean genuinely broke; yet `@DirtiesContext` does not erase lingering external objects or broker messages. Failed cleanup is a regression to fix, not noise to suppress.

## 24. JUnit `@AfterEach`: Cleaning in Order Without Hiding Failures

`@AfterEach` always runs after a test method even when assertions fail, yet **nothing guarantees workers have stopped**. Teardown needs time bounds, diagnostics, and must not delete data from still-active tasks.

A fail-safe cleanup skeleton:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;

@AfterEach
void tearDown() {
    Set<UUID> ids = Set.copyOf(jobIds);
    boolean quiescent = false;

    try {
        // 1. Test stops only claims/timers belonging to fixtures.
        fixtureControl.preventNewAttempts(ids);

        // 2. Never leave test hooks holding workers after failed assertions.
        for (UUID id : ids) {
            checkpoints.releaseIfPresent(id);
        }

        // 3. Await accepted outstanding work.
        await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                for (UUID id : ids) {
                    assertThat(
                        probe.noAcceptedTasksOutstanding(id))
                        .isTrue();
                    assertThat(
                        fixtureControl.hasPendingExecution(id))
                        .isFalse();
                }
            });

        quiescent = true;

        // 4. Clean external resources before deleting DB metadata
        //    holding keys/operationIds needed for cleanup.
        for (UUID id : ids) {
            externalFixtureStore.cleanupForJob(id);
        }
        fixtureCleanupRepository.deleteExactly(ids);

    } finally {
        // Do not retain test-only checkpoint/fault map entries forever.
        for (UUID id : ids) {
            checkpoints.releaseIfPresent(id);
            checkpoints.remove(id);
            faultGate.clear(id);
            if (quiescent) {
                probe.forget(id);
            }
        }

        if (!quiescent) {
            diagnostics.capture(
                ids, reportJobExecutor);
            // Do not blindly delete DB rows while tasks may still run;
            // report test failure for investigation.
        }
        jobIds.clear();
    }
}
~~~

**This is illustrative test-harness code** requiring implementations of `fixtureControl`, `externalFixtureStore`, `fixtureCleanupRepository`, and `diagnostics` suited to your use case and test security environment. If external cleanup throws, surface that exception; production-grade harnesses aggregate exceptions to finish cleaning remaining IDs rather than swallowing errors or deleting data in an uncertain state.

### A Crucial Teardown Invariant

> Delete fixtures only after blocking new work paths and observing all accepted attempts for those fixtures complete.

If a test intentionally leaves a job in `RETRY` to assert retry policies, before teardown **disable scheduling** and tombstone/cancel pending retries deterministically. If the real scheduler keeps running and you delete the row directly, a late tick can catch a new/replayed job and fail the next test.

### Cleaning Up in FK Order

For example, if `job_outputs.job_id` references `background_jobs.job_id`:

~~~sql
-- Run only against isolated test databases,
-- strictly for fixture UUIDs verified quiescent.
DELETE FROM job_outputs
WHERE job_id = :jobId;

-- If job_attempts/outbox/audit tables share FKs,
-- clean those child tables first.

DELETE FROM background_jobs
WHERE job_id = :jobId;
~~~

Never run `TRUNCATE ... CASCADE` or unconditional `DELETE FROM background_jobs` on shared databases/suites; they wipe other tests' data. With per-class/per-suite PostgreSQL Testcontainers, resetting the schema can fit container lifecycles, yet never while workers are still running.

## 25. `@DirtiesContext` and Spring TestContext Caching Do Not Replace Quiescence

Spring TestContext **caches `ApplicationContext`s** across test classes sharing configuration keys. As a result:

- `ThreadPoolTaskExecutor` beans can outlive multiple test methods and classes.
- `@Scheduled` triggers in a cached context can keep ticking after a test method finishes.
- `@AfterEach` is not a signal for Spring to cancel scheduled tasks.
- `@MockBean`/`@MockitoBean` or test-specific bean setups affect context caching and lifecycles depending on framework version.

### When to Use `@DirtiesContext`?

~~~java
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "app.jobs.scheduler.enabled=true",
    "app.jobs.scheduler.fixed-delay-ms=200"
})
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class RealSchedulerWiringIT {
    // Verify real @Scheduled fires ticks and processes
    // test-owned jobs, then close class context.
}
~~~

After the test class finishes, Spring TestContext evicts and closes the context per lifecycle; Spring-managed executors/schedulers shut down. However:

1. `@DirtiesContext` does not cancel already-sent external HTTP requests.
2. It does not delete Kafka records, DB rows, file/object stores, or jobs in separate Quartz DBs.
3. Tasks ignoring interrupts or blocking indefinitely may not stop in time.
4. If schedulers/workers are not truly Spring-managed beans or spawn via raw `new Thread(...)`, Spring cannot close them.
5. Applying `@DirtiesContext` after **every test method** slows suites down, increases container/context startups, and masks resource bugs.

**Recommended approach:** keep auto-schedulers off and reuse contexts for most tests; enable real schedules in isolated contexts destroyed after class for a few wiring/lifecycle tests. Still use bounded waits to prove no fixture/job remains active.

### Closing the Context Is Not a Job Result

On context close, in-flight tasks may be interrupted or drained per policy. DB jobs may stay `RUNNING` until lease expiry. On service restart, job recovery must operate independently of tests. Therefore, dedicated "shutdown mid-job" tests must verify **lease recovery and idempotency**, not just Spring bean destruction.

## 26. Dedicated Scheduler Wiring Tests and Differences Among `@Scheduled`, Quartz, and Spring Batch

### Spring `@Scheduled` Smoke Test

Wiring goal: with the scheduler enabled, a `READY` job gets processed without calling `dispatcher.runDueOnce()` directly.

Steps:

1. Dedicated test context with `app.jobs.scheduler.enabled=true` and a reasonably short delay.
2. Seed a job with a dedicated ID in a committed transaction.
3. Use Awaitility to await `SUCCEEDED` and output.
4. Verify the scheduler genuinely ticked via counters/metrics or audits (not direct handler calls).
5. Await attempt completion; ensure no fixture can be re-claimed by the scheduler.
6. Close context after class; verify Spring-managed resources handle shutdown per policy.
7. If startup ticks fire before fixtures exist, ensure they cannot touch other tests' data; use isolated DBs/schemas.

Never write smoke tests calling `Thread.sleep(200)` and asserting exact tick counts. `@Scheduled` timing shifts with thread scheduling, startup latency, and GC; check **eventual outcomes + bounded timeouts**. For cron time zones/DST, use cron-expression unit tests and targeted instant integration tests rather than waiting for midnight in real time.

### Quartz JobStore

If production uses Quartz persistent scheduling, deleting the app's `background_jobs` is **not enough**. Quartz tracks jobs, triggers, fire instances, locks, and misfire policies in its own store.

- Assign dedicated test `JobKey`/`TriggerKey`s.
- Consider `scheduler.standby()` or pausing test scopes when owning the scheduler; never pause a shared scheduler during parallel tests.
- Unschedule/delete exact test-created keys and wait for executing jobs to become quiescent.
- Prevent misfires from firing late into later tests; test `JDBCJobStore` when production uses PostgreSQL.
- Never `TRUNCATE` `QRTZ_*` tables beneath a running scheduler, as it corrupts trigger/lock state.

### Spring Batch

Spring Batch maintains `JobRepository`/`JobExecution`/`StepExecution` metadata and restartable parameters. Deleting business rows in `@AfterEach` does not erase batch executions. Use unique test job parameters, launch/await completion or stop via Spring Batch lifecycle, and clean metadata with FK/transaction-aware test utilities without deleting active executions. Never use `@DirtiesContext` as a substitute for managing batch repositories.

### Kubernetes CronJobs or External Schedulers

If schedules are driven by Kubernetes/Cloud Scheduler/Airflow, Spring does not own those schedules. Local integration tests verify handlers/HTTP endpoints or fake triggers only. Real orchestration tests run in dedicated environments and clean up external schedules/jobs by namespace via provider APIs; never draw conclusions from `@Scheduled` tests.

## 27. Thread Leaks, Queue Leaks, and Measuring Without False Positives

### Observing Spring-Owned Executors

`ThreadPoolTaskExecutor` exposes helpful diagnostics:

~~~java
ThreadPoolTaskExecutor executor = reportJobExecutor;

int active = executor.getActiveCount();
int queueDepth =
    executor.getThreadPoolExecutor().getQueue().size();
int poolSize = executor.getPoolSize();

// Log these alongside jobId and lease token,
// but do not assert poolSize == 0 while context stays alive.
~~~

With a live executor in a shared context, pool threads legitimately sit idle ready for reuse. **Never** demand total JVM thread count return to 0 after every test.

### Better Verification Signals

| Signal | Interpretation |
| --- | --- |
| Fixture accepted tasks == completed tasks | No accepted attempts for fixture remain running/queued |
| Executor active count = 0 after drain | Pool currently executing zero tasks at measurement |
| Queue depth = 0 after drain | Zero pending tasks at observation |
| `ScheduledFuture` cancelled | That schedule will not fire new runs per cancel semantics |
| DB holds no test-owned `RUNNING` leases | No unfinished attempts belong to the fixture |
| Zero test-owned `READY`/`RETRY` scheduled | No jobs will wake up after the test |
| No open file/HTTP streams | I/O resources closed |
| No threads with prefix after context close | Leak signal, interpreted accounting for timing/framework internals |

### Detecting Thread Leaks

You can snapshot thread names/states before and after **a dedicated test-owned context/executor** filtering by prefix `report-job-worker-`/`report-job-clock-`. However:

- Thread sampling is asynchronous with lifecycles and can false-positive/negative.
- Thread names are not globally unique IDs if multiple contexts share prefixes.
- JVM GC, Testcontainers, Kafka, and HTTP client threads belong to different lifecycles.
- Asserting queue/probe/termination on **specific executor instances** is far more reliable than checking global `Thread.activeCount()`.

When cleanup fails, capture filtered thread dumps, stack traces, and thread names into diagnostics per internal policy without logging secrets/sensitive payloads. Avoid taking repetitive thread dumps on every poll iteration.

### ThreadLocal and MDC

If workers use `ThreadLocal`/MDC/security context/tenant context, pooled thread reuse can **leak context from one job to the next** unless cleared in `finally`. Submit two sequential tenant A/B jobs through the same executor and assert headers/logs/authorization on job B carry zero tenant A state. Clear `MDC.clear()` or restore contexts in task decorators/security integrations rather than deleting job rows alone.

## 28. CI Isolation: PostgreSQL, Kafka, HTTP Fakes, Files, and Time

| Contamination Source | Failure Behavior | Isolation Design |
| --- | --- | --- |
| Shared Spring context | Test A shuts down executor; B gets rejected | Never shut down shared beans per test |
| Shared DB `jobs` table | Ticks steal another test's fixtures | Per-run job IDs/tenants/schemas or scheduler disabled |
| `@Transactional` rollback | Workers miss `READY` or commit late | Commit fixtures, explicit cleanup |
| Advanced singleton `Clock` | Next test's retry/due times shift | Reset clock or dedicate contexts |
| Global mutable fault flag | One test fails another test's job | Fault gates scoped by `jobId` |
| Shared `CountDownLatch` | Workers A/B both stall | Per-job gates and `finally` release |
| Shared Kafka group/topic | Late messages recreate outputs | Test-owned event IDs, group/topic namespaces |
| External HTTP fake | Prior test's stubs intercept next test's calls | Per-test reset or isolated server |
| Local file/object store | Old files remain or get deleted by mistake | Dedicated key prefixes/temp roots, exact cleanup |
| In-flight listeners | Test deletes DB then consumer re-writes | Await/quiesce all relevant consumers |
| Cached scheduler context | Test ends yet ticks keep running | Disable auto-ticks or isolate context |
| Unbounded executor queue | CI memory grows, tests hang | Bounded capacity and rejection policy |
| DB `NOW()` leases with fake Java `Clock` | Leases never expire as expected | Single clock source for due/lease logic |
| Parallel suites sharing resources | Workers claim each other's jobs | Partition namespaces/DBs or disable parallelism |

### Never Run Background Cleanup Against Production DBs

Helpers deleting fixture job IDs should enforce explicit test-environment guards. Never run `DELETE FROM background_jobs WHERE status = 'RUNNING'` against live applications; it can wipe legitimate production jobs. Use dedicated Testcontainers DBs or test schemas/tenants.

### Use Testcontainers Selectively

PostgreSQL Testcontainers isolates databases and runs real migrations. If Kafka consumers/producers exist, use Kafka Testcontainers to test redelivery/offsets/cleanup; for partner HTTP APIs, use WireMock/`MockWebServer` with per-`jobId` faults; for file/object storage, use temp paths or test-only storage containers. Not every test needs every container; group suites by the boundary under verification.

## 29. Test Matrix for Executor, Scheduler, and Job Cleanup

| Case | How Triggered | Passing Evidence |
| --- | --- | --- |
| One `READY` job succeeds | Manual dispatcher, real DB | `SUCCEEDED` + one output + attempt exited |
| No due jobs | Dispatcher tick | Zero claims or task side effects |
| Backoff retry | Fault gate + test `Clock` | `RETRY`→`SUCCEEDED` with right attempts |
| Retry budget exhausted | Fault gate always fails | Terminal `FAILED`, no infinite loop |
| Queue full/rejection | Controlled saturation of bounded executor | Lease released/retried, not stuck `RUNNING` |
| Claim then crash pre-submit | Skip submit after DB claim | Lease expiry/recovery |
| Unexpected worker throw | Injected exception | State/reaper policy applied, no leaked worker |
| Cancel before effect | Latch + `CANCEL_REQUESTED` | `CANCELLED`, zero output, attempt exited |
| Cancel after external effect | Stateful fake provider | Accurate outcome/reconciliation, no false success |
| Lease A expires then B claims | Clock + latch + 2 workers | Stale A cannot overwrite B |
| Duplicate scheduled tick | Concurrent dispatcher calls | Single claim per policy |
| Two jobs same tenant | Parallel executor runs | No mixed outputs/idempotency |
| Two jobs different tenants | Thread reuse/MDC | Zero leaked tenant/security context |
| Test fails mid-checkpoint | Throw assertion then `@AfterEach` | Latches released, workers unstuck |
| `@AfterEach` fixture cleanup | Create job + output + audit | Only fixture IDs removed; other jobs untouched |
| Teardown with pending `RETRY` | Scheduler disabled/cancelled | Zero late retries post-cleanup |
| `@Scheduled` enabled wiring | Dedicated context, real ticks | Eventual processing, clean context close |
| Shared context reuse | 2 test methods | Zero `RejectedExecutionException` |
| Test-owned executor | `shutdown` + `awaitTermination` | Zero owned threads remaining |
| Spring-managed executor shutdown | Close isolated context | Follows lifecycle without hanging |
| Late Kafka result arrives | Delayed injected message | Never recreates cleaned-up fixtures |
| HTTP timeout + late callback | Stateful fake provider | Stable operation ID + reconciliation |
| PostgreSQL transaction rollback | Fail during completion | No half-committed markers/outputs |
| Suite re-run repeatedly | CI | No growing orphaned threads/queues/rows |

You do not need one test method per row; group smoke, transaction, concurrency, cancellation, and resource-lifecycle tests by cost. High-risk areas must have **at least one real integration test** at the relevant boundary.

## 30. Practice Exercise

**Context:** Report Export Service accepts API requests, inserts `READY` `background_jobs` in PostgreSQL, `@Scheduled` dispatchers claim jobs and submit them to `ThreadPoolTaskExecutor`, and workers generate outputs/upload to storage and update state.

Complete the following:

1. Draw a lifecycle diagram of test methods, Spring context, executor, scheduler, job rows, and external outputs; label the owner of each resource.
2. Write PostgreSQL migrations as in Section 6 with `status`, `attempt_count`, `next_run_at`, and `lease` owner/token/until.
3. Implement claiming via `FOR UPDATE SKIP LOCKED` or SQL CAS; commit before task submission.
4. Implement worker completion with lease-token guards, keeping DB output + state transactional when in one DB.
5. Configure bounded `ThreadPoolTaskExecutor`, rejection policy, thread names, and graceful shutdown.
6. Configure `@Scheduled` behind an enabled property so most integration tests drive the dispatcher manually.
7. Build `AdjustableClock` for tests and ensure retries/leases use one consistent time source.
8. Use PostgreSQL Testcontainers, JUnit 5, Spring TestContext, and Awaitility; avoid `@Transactional` around full async tests.
9. Write a `READY`→`SUCCEEDED` test checking DB output and accepted-vs-finished barriers.
10. Write a test with two retryable failures followed by success; assert attempts, `next_run_at`, and single output.
11. Write an executor queue-rejection test ensuring jobs do not stay stuck `RUNNING` forever.
12. Write a claim-then-"crash"-pre-submit test, advance `Clock`, and reclaim with a new owner.
13. Write a safe-point latch cancellation test, always releasing in `finally`.
14. Write a stale-worker A/B test proving new leases cannot be overwritten by A.
15. Implement `@AfterEach` fixture cleanup following: stop submissions → release gates → await quiescence → clean external/DB → reset probes.
16. Write a separate test class enabling real scheduling with `@DirtiesContext(AFTER_CLASS)`, verifying ticks and lifecycle.
17. If Kafka/HTTP/storage exist, add late-message, timeout, and idempotency tests; never assume DB rollbacks erase external effects.
18. Run the suite twice in randomized order confirming zero `REJECTED` errors from prematurely shut-down executors, zero orphan jobs, and zero accumulating leaked threads.

**Completion criteria:** no fixture job can continue writing after teardown; all accepted attempts are observed to exit; pending retries/cancellations follow policy; Spring-managed resources close only under their lifecycle owners; crash/overlap cases yield zero duplicate outputs or corrupted states. When cleanup fails, tests **report failure and preserve evidence** instead of blindly wiping data for a false green.

## 31. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Are test/context/executor/job lifecycles distinguished? | Ownership diagram and cleanup scopes |
| Are DB job states clear (`READY`/`RUNNING`/`RETRY`/terminal)? | Migrations, state machine |
| Does job claiming use transactions and lease tokens? | PostgreSQL claim/reclaim test |
| Are stale worker completions blocked? | Token CAS/guard |
| Are external effects idempotent? | Stable operation IDs + reconciliation |
| Does the executor have a bounded queue and rejection policy? | Config + rejection test |
| Does queue rejection release the lease? | Never stuck `RUNNING` |
| Does `@Async` route through Spring proxies? | Thread/proxy paths, zero self-invocation |
| Are auto-schedulers disabled in most tests? | Test properties and manual dispatcher |
| Is there a separate real scheduler wiring test? | Enabled context, bounded completion |
| Are `ScheduledFuture`s cancelled by the right owner? | Handles/cancellations and zero new ticks |
| Do tests await in-flight runs after timer cancel? | Barriers/attempt probes |
| Does `@AfterEach` release latches in `finally`? | Failing assertion scenario |
| Are accepted-vs-finished tracked even for queued tasks? | Probe/queue/future evidence |
| Is `Future.cancel` distinguished from actually stopped tasks? | Cooperative cancellation tests |
| Do `shutdown`/`awaitTermination` have bounded deadlines? | Test-owned executor lifecycle |
| Do tests avoid shutting down shared Spring executors per test? | Context reuse test |
| Do tests avoid `@DirtiesContext` as a crutch for cleanup? | Independent fixture cleanup |
| Does a controllable `Clock` drive retries/leases? | Zero multi-minute sleeps |
| Do Java and DB share one time source? | Due/lease tests |
| Are PostgreSQL Testcontainers used? | Migration/lock/transaction evidence |
| Do tests avoid test-managed transaction rollbacks hiding commits? | Reads post-worker-commit |
| Are rows/outputs/outbox cleaned up by test ID? | Exact FK-safe deletes |
| Are late-running `READY`/`RETRY` jobs handled? | Disable/tombstone then drain |
| Are tenants and `ThreadLocal`/MDC protected across tasks? | Cross-tenant worker reuse test |
| Are late Kafka/HTTP workers tested if needed? | Event/fake provider state |
| Are thread/queue leaks measured at the right scope? | Executor instance + thread-prefix diagnostics |
| Are Quartz/Batch/external scheduler lifecycles separated? | Technology-specific cleanup strategy |
| Do cleanup failures fail the test? | Diagnostics, no silent suppression |
| Does CI isolate fixtures and dependency namespaces? | Per-job/test-run IDs |
| Does the suite pass repeated runs without accumulating resources? | Repeated-run evidence |

**Remember:** for background jobs and scheduled tasks, a passing assertion does not mean the test environment is clean. For durable integration test suites, **halt new work, wait for or cancel running work per exact semantics, verify job states and side effects, and then clean up fixtures by ownership scope**. Executors/schedulers belong to the Spring context or whichever test created them; databases and external systems have their own lifecycles. Clean teardown lets the next test start from a known state instead of gambling on leftover threads and timers.
