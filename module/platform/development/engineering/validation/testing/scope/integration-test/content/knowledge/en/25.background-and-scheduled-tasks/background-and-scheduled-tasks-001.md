# Boundary Between Trigger Calls and Background Work

## 1. A Returning Call Does Not Mean the Work Is Complete

An API receiving a report export request can return HTTP 202 very quickly:

~~~text
POST /reports
  → validate request
  → create report job in PostgreSQL
  → enqueue work
  → return 202 Accepted

Background worker
  → claim job
  → query data
  → render file
  → store artifact
  → mark job COMPLETED
~~~

A test that only checks:

~~~java
mvc.perform(post("/reports").content(request))
    .andExpect(status().isAccepted());

verify(reportService).generate(any());
~~~

can pass even if the worker has not run, the executor rejected the task, the task was lost on process restart, the transaction has not committed so the worker cannot see the data, or the file was never created.

**The trigger/submission call and background execution are two distinct boundaries.** Integration tests must verify the exact contract at each boundary: requests are accepted or rejected according to policy; work is persisted durably if required; the worker executes; the result is committed; and errors/retries/shutdown have clear semantics.

This lesson belongs to the **Background and Scheduled Tasks** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module scope is learning to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between trigger, submission, acceptance, execution, completion, and durable result.
2. Define the HTTP/API contract when a task runs asynchronously or on a schedule.
3. Test `@Async`/executor, queue, scheduler, database job table, and message broker across the integration boundary.
4. Write tests that do not rely on arbitrary timing, using latches/barriers or bounded polling.
5. Verify that a task only starts after transaction commit and is not lost on restart.
6. Test idempotency, retry, duplicate triggers, lease/claim, timeout, and concurrent workers.
7. Test scheduled tasks by clock/time zone and prevent duplicate executions.
8. Test exception handling, security context propagation, and graceful shutdown.
9. Distinguish real execution tests from tests that only verify method invocation.
10. Design fixtures, cleanup, and CI so no background threads/jobs remain running after a test.

## 2. Six Milestones of a Background Workflow

| Milestone | Meaning | Appropriate Evidence |
| --- | --- | --- |
| Trigger | An action requests work | HTTP request, domain event, timer tick |
| Submission | Work is submitted to an executor/queue | Future/queue acceptance, broker ack |
| Acceptance | The system commits to accepting the request per contract | 202 + durable job ID or persisted command |
| Execution | A worker actually begins processing | Job state/attempt record, controlled probe |
| Completion | Work finishes successfully or reaches terminal failure | DB state + output artifact/result |
| Recovery | Work can retry/resume after failure/restart | Retry metadata, lease expiry, outbox |

Not every application has six separate steps. An `@Async` method might be called directly after an HTTP request without durable acceptance; a scheduler might create a job record and then a worker claims it. What matters is that the contract clearly states **when acceptance is considered official** and **who is responsible when the process stops**.

### 2.1. HTTP 202 Does Not Mean the Worker Is Done

HTTP 202 typically expresses that the server has accepted the request for later processing. The response may return:

~~~http
HTTP/1.1 202 Accepted
Location: /reports/jobs/8f2e6c7a
Content-Type: application/json

{
  "jobId": "8f2e6c7a",
  "status": "QUEUED"
}
~~~

The client can poll GET job status or receive a callback/event upon completion. Do not return 200/202 and let the user assume the file is ready if the response contract does not state that.

### 2.2. Future Completion and Business Job Completion Are Different Things

A `CompletableFuture` may complete when an async method returns, but if the method only enqueues the next step, that future does not represent the entire workflow. Conversely, an API may return 202 before the worker starts; that is correct behavior if the job has been durably persisted.

Name things clearly:

- `submissionFuture`: result of submitting the task to the executor.
- `executionFuture`: result of executing a specific task.
- `jobStatus`: business status persisted and read via the API.
- `artifactReady`: file/result is durable and accessible.

Do not use a Future with undefined semantics as the sole oracle.

## 3. Distinguishing Background Execution Models

| Model | How It Starts | State/Queue | Primary Risk |
| --- | --- | --- | --- |
| In-process async | Service calls executor/`@Async` | Memory queue/Future | Task lost if process dies |
| Durable job table | API writes job row, worker polls/claims | PostgreSQL | Duplicate claim, stuck lease |
| Message broker | Outbox/producer publishes, consumer processes | Kafka/RabbitMQ | Duplicate delivery, lost ack |
| Scheduled trigger | Cron/fixed delay/fixed rate | Scheduler registry | Overlap, time-zone, multi-instance duplicate |
| Batch workflow | Job/step execution engine | Metadata store | Restartability, partial step |
| External orchestrator | Workflow engine/cloud scheduler | External state | Callback/retry/authorization |

Choose the test topology to match the real architecture. An `@Async` test does not automatically prove a job is durable; an outbox test does not automatically prove a cron trigger will not run twice.

### 3.1. In-Process Executor

~~~mermaid
sequenceDiagram
    participant API
    participant S as Service
    participant E as Executor
    participant W as Worker
    API->>S: submit(command)
    S->>E: execute(task)
    E-->>S: accepted/rejected
    S-->>API: response
    E->>W: run task later
    W-->>E: success/failure
~~~

Tasks reside in process memory. If the JVM stops after the executor accepts the task but before it runs, the task can be lost. This can be a valid design for best-effort work; do not claim "accepted durably" without a persistent queue/job record.

### 3.2. Durable Job Table

~~~mermaid
flowchart LR
    A[API trigger] --> DB[(jobs table)]
    DB --> P[Worker poller]
    P --> C[Claim job]
    C --> W[Execute]
    W --> DB
    DB --> S[Status API]
~~~

The job row can store `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, attempt count, next run time, lease owner, and output reference. If the process restarts, another worker can reclaim the job after lease expiry.

### 3.3. Broker-Backed Work

~~~mermaid
flowchart LR
    A[Command] --> DB[(Business row + outbox)]
    DB --> R[Outbox relay]
    R --> B[Broker]
    B --> W[Consumer]
    W --> DB2[(Result/ledger)]
~~~

The outbox preserves the intent to send alongside the business transaction. The broker/consumer still has duplicate/retry semantics; the handler needs to be idempotent. A broker ack does not mean the business job has completed.

## 4. Writing Contracts for Trigger and Worker Separately

An export job might have the following contract:

**Trigger contract**

- The user is authorized to request the export.
- Input is validated and scoped by tenant.
- One idempotency key creates at most one job.
- The response returns job ID and status QUEUED after the job record commits.
- If the durable job cannot be persisted, the request must not report accepted.
- The trigger does not wait for file rendering to finish.

**Execution contract**

- The worker only claims jobs in an eligible state.
- One job must not have two workers independently creating business output.
- The worker writes the result/artifact before marking SUCCEEDED according to the transaction/storage protocol.
- Retryable errors increment the attempt and reschedule; terminal errors transition to FAILED.
- Restart/lease expiry can recover the job.
- The worker does not exceed the tenant/actor permissions recorded and checked per policy.

**Completion contract**

- GET status returns SUCCEEDED only when the artifact/result exists and is accessible.
- FAILED has a redacted reason/code and a clear retry policy.
- The download endpoint checks tenant/owner and artifact readiness.
- A completion event is emitted via a durable mechanism if downstream depends on it.

### 4.1. Acceptance Should Be a Durable State

If the API returns 202 before persisting the job, the server could crash and forget the request. Under an "accepted means durable" contract, a transaction is required:

~~~sql
BEGIN;

INSERT INTO report_jobs(
    id, tenant_id, request_id, status, created_at
) VALUES (
    :jobId, :tenantId, :requestId, 'QUEUED', NOW()
);

INSERT INTO job_outbox(
    event_id, job_id, event_type, payload
) VALUES (
    :eventId, :jobId, 'ReportRequested', :payload
);

COMMIT;
~~~

A unique constraint on `(tenant_id, request_id)` can protect idempotency. The API only returns accepted after a successful commit; if commit fails, return an error per contract and do not leave a half-created job.

### 4.2. If Using Only @Async, State the Guarantee Level Accurately

An `@Async` method typically submits a task to an in-process executor. If the API 202 response only means "the executor accepted it into an in-memory queue", durability across a process crash is not guaranteed. If the business requires no task loss, move to a durable job table/broker or add persistence/outbox; do not use a test that waits for the method to run to mask an architectural gap.

## 5. Spring @Async: Proxy, Executor, and Exception Boundary

### 5.1. Configuring an Async Executor with an Explicit Name

~~~java
@Configuration
@EnableAsync
public class AsyncConfig {

    @Bean(name = "reportExecutor")
    public ThreadPoolTaskExecutor reportExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("report-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        executor.initialize();
        return executor;
    }
}
~~~

This example uses an executor with a bounded queue and shutdown policy for illustration. Production needs rejection policy, queue capacity, metrics, and timeouts configured for the workload. An unbounded queue can turn overload into memory exhaustion; a caller-runs policy can cause an "async" task to execute directly on the request thread.

### 5.2. Calling Through the Spring Proxy

~~~java
@Service
public class ReportSubmissionService {

    private final ReportWorker worker;

    public ReportSubmissionService(ReportWorker worker) {
        this.worker = worker;
    }

    public UUID submit(ReportCommand command) {
        UUID jobId = UUID.randomUUID();
        worker.generate(jobId, command);
        return jobId;
    }
}

@Service
public class ReportWorker {

    @Async("reportExecutor")
    public void generate(
            UUID jobId, ReportCommand command) {
        // Generate output and persist result.
    }
}
~~~

Separating the worker into its own Spring bean ensures the call goes through the proxy. Anti-pattern:

~~~java
@Service
public class BrokenReportService {

    public void submit(ReportCommand command) {
        this.generate(command);
    }

    @Async("reportExecutor")
    public void generate(ReportCommand command) {
        // ...
    }
}
~~~

In common proxy mode, self-invocation via `this` bypasses the Spring AOP proxy, so `@Async` may not be applied. Tests must verify the actual thread/execution boundary, not just reflectively check for the annotation.

### 5.3. Exception Handling Differs by Return Type

- `void @Async`: exceptions cannot return to the caller; requires `AsyncUncaughtExceptionHandler`/logging/job state.
- `Future`/`CompletableFuture`: exceptions are captured inside the future; the caller must observe completion.
- Durable job worker: errors must durably update attempt/status/retry state.
- Scheduler: exceptions may affect the next execution depending on scheduler/config; an error handler must be defined.

A test that merely waits until "the thread is no longer running" does not prove the exception was handled properly or that the job status became FAILED.

## 6. Thread Pool: Acceptance, Rejection, and Backpressure

A bounded executor can reject tasks when its queue is full. That is a business boundary:

~~~text
Request A → executor accepts task.
Request B → executor accepts task.
Request C → queue full → RejectedExecutionException.
~~~

You must decide whether the API returns 429/503, persists the job and waits for capacity, or uses another durable queue. Do not return 202 if the task is rejected without a durable record/recovery path.

### 6.1. Testing Queue Saturation in a Controlled Way

Use a small test executor, for example one worker and queue capacity one; block the worker with a latch:

~~~text
1. Submit task A; worker enters and blocks at latch.
2. Submit task B; queue holds B.
3. Submit task C; executor is saturated.
4. Assert C follows configured rejection contract.
5. Release latch; await A and B completion.
6. Shutdown executor in finally.
~~~

Do not use sleep hoping the queue fills up. Latches/barriers create deterministic states. The test must distinguish between a task entering the executor queue and a job being persisted.

### 6.2. CallerRunsPolicy Can Change API Latency

With `CallerRunsPolicy`, the task may run on the calling thread submitting it when the executor is overloaded. Tests must check the thread name/request latency per contract if this is the policy; do not assume `@Async` always runs on a different thread.

### 6.3. Queue Capacity Is Not Job Durability

An in-memory queue holds tasks briefly while the process is alive; it is not a persistent queue. If the app restarts, queued tasks can be lost. Shutdown/restart tests must clearly determine whether that is acceptable behavior or a critical defect.

## 7. @Scheduled: Trigger Time Is Not Execution Completion

Spring Scheduler can trigger on cron, fixed delay, or fixed rate:

| Trigger | Meaning | What to Test |
| --- | --- | --- |
| Cron | Runs on a calendar schedule/time zone | Correct calculation of due times |
| Fixed delay | Waits a delay after the previous run completes | No overlap per scheduler/task semantics |
| Fixed rate | Runs periodically from start time | May overlap depending on scheduler/pool/config |
| One-shot delayed | Runs once at a future instant | Task registration and cancellation |

Example:

~~~java
@Component
public class ExpiredReportScheduler {

    private final ExpiredReportService service;

    public ExpiredReportScheduler(ExpiredReportService service) {
        this.service = service;
    }

    @Scheduled(
        cron = "0 */5 * * * *",
        zone = "UTC")
    public void trigger() {
        service.enqueueExpiredReports();
    }
}
~~~

The scheduler method here **triggers/enqueues** work; it should not be treated as proof that all reports have finished rendering. If `enqueueExpiredReports()` runs long and the scheduler invokes it again, an overlap/idempotency policy is needed.

### 7.1. Fixed Delay and Fixed Rate Differ

- Fixed delay measures the pause after one invocation finishes.
- Fixed rate schedules on a cadence; when execution runs long, overlap depends on the scheduler implementation/pool/annotation processing.
- Multiple application instances can all run the same cron; an `@Scheduled` method is not a distributed singleton by default.
- DST/time zones can cause a cron time to be skipped or duplicated according to the local clock.

Tests must state explicitly whether the scheduler is single-instance or clustered, which zone applies, and the expected overlap behavior.

### 7.2. Do Not Wait for Real Cron in Tests

Do not write a test that waits 5 minutes for a cron tick. Extract the "what is due to enqueue" logic into a directly callable service, use an injected `Clock`/scheduler abstraction to test scheduling logic, or test the scheduler with a controllable trigger. A separate test can verify annotation/cron configuration if that is a contract worth protecting, rather than waiting on the production wall clock.

## 8. Scheduled Jobs in a Multi-Instance Environment

An application has three replicas, each having the `@Scheduled` bean. Without distributed coordination, the same cron trigger can run three times:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Instance C
    participant DB as PostgreSQL
    A->>DB: find expired reports
    B->>DB: find expired reports
    C->>DB: find expired reports
    DB-->>A: same 100 rows
    DB-->>B: same 100 rows
    DB-->>C: same 100 rows
    A->>DB: enqueue jobs
    B->>DB: enqueue duplicate jobs
    C->>DB: enqueue duplicate jobs
~~~

A plain scheduler method is not a distributed lock on its own. Choose one of these contracts:

- Any instance can trigger, but enqueueing is idempotent by unique key.
- Only one instance is allowed to trigger via a distributed lock/leader election.
- Multiple instances claim rows using an atomic mechanism such as `FOR UPDATE SKIP LOCKED`.
- The scheduler only emits a message with a deduplication key, and the consumer processes it idempotently.

### 8.1. Do Not Only Test Scheduler Running Once on One JVM

A single-instance test with one `@Scheduled` bean can pass while production running multiple pods enqueues duplicates. For multi-instance deployments, integration tests must simulate at least two scheduler/worker instances or two independent transactions against the same PostgreSQL/broker.

### 8.2. Distributed Locks Require Semantics

If using ShedLock or DB advisory locks, check:

- Does the lock name/scope identify the right task?
- Does the lease/`lockAtMostFor` expire if the task runs longer?
- Does `lockAtLeastFor` delay the next run per policy?
- Does a dead process release the lock or wait for expiry?
- Does clock skew between hosts affect lock timestamps?
- Is the lock held throughout execution or only during trigger/enqueue?

Do not merely verify that `lockProvider.lock()` was called. Run two scheduler instances concurrently and check the count of durable jobs/business effects.

## 9. Clock and Time Zone: Testing Schedules Without Waiting for Real Time

"Is due" logic should depend on `Clock` or an injectable time provider:

~~~java
@Component
public class ExpiryPolicy {

    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !expiresAt.isAfter(clock.instant());
    }
}
~~~

Production bean:

~~~java
@Bean
Clock systemClock() {
    return Clock.systemUTC();
}
~~~

A test can provide a fixed clock:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-06-01T10:00:00Z"),
    ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T09:59:59Z"))).isTrue();

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T10:00:01Z"))).isFalse();
~~~

This is a unit/policy test for the time boundary. A scheduler integration test still needs to check trigger registration and wiring; it does not necessarily have to wait on the real clock.

### 9.1. Cron Time Zone Must Be Declared

`0 0 9 * * MON-FRI` does not mean the same thing across different time zones. With UTC, the schedule is 09:00 UTC; with a local time zone, DST can shift the offset. Put the time zone explicitly in configuration, avoiding dependence on the container/host default time zone.

### 9.2. DST: Local Time Can Be Missing or Repeated

When clocks transition for DST:

- A local time may not exist on a spring-forward day.
- A local time may occur twice when clocks fall back.
- A cron scheduler may apply its own semantics when computing the next execution.

If a business schedule uses local business time, test around DST transitions with `ZoneId`/`ZonedDateTime`, defining the skip/run-once/run-twice policy. Do not hardcode an assumption that every day has 24 hours.

### 9.3. A Test Clock Does Not Automatically Drive the Scheduler Thread

Replacing the `Clock` bean does not necessarily replace the internal clock of `TaskScheduler`/Quartz. To test the scheduler, invoke the trigger service via a test-controlled scheduler/trigger, or configure the scheduler with a supported clock/test hook. Do not assume a fixed `Clock` makes `@Scheduled` fire immediately on its own.

## 10. Durable Job Table: States, Claim, and Lease

If work must not be lost when the process restarts, a job table might contain:

~~~sql
CREATE TABLE background_jobs (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    job_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'QUEUED', 'RUNNING', 'RETRY_WAIT',
            'SUCCEEDED', 'FAILED', 'CANCELLED'
        )),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(80),
    result_reference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, job_type, idempotency_key)
);

CREATE INDEX idx_background_jobs_ready
    ON background_jobs(available_at, created_at)
    WHERE status IN ('QUEUED', 'RETRY_WAIT');
~~~

This schema is an example; production may need a separate attempt table, priority, scheduled time, heartbeat, cancellation request, and retention/archive policy. Do not store secrets/raw PII in the payload unnecessarily.

### 10.1. Job State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: claim
    RETRY_WAIT --> RUNNING: due + claim
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> RETRY_WAIT: retryable failure
    RUNNING --> FAILED: terminal/exhausted
    QUEUED --> CANCELLED: cancel
    RETRY_WAIT --> CANCELLED: cancel
    RUNNING --> RETRY_WAIT: lease expired/reclaim
~~~

Transitions must be checked atomically. For instance, a worker must not transition a CANCELLED job to SUCCEEDED just because an old thread finished late, unless the cancellation contract allows "too late to cancel".

### 10.2. Claiming Rows with SKIP LOCKED

A worker can claim a batch of jobs in a transaction:

~~~sql
WITH candidates AS (
    SELECT id
    FROM background_jobs
    WHERE status IN ('QUEUED', 'RETRY_WAIT')
      AND available_at <= NOW()
    ORDER BY available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batchSize
)
UPDATE background_jobs j
SET status = 'RUNNING',
    lease_owner = :workerId,
    lease_until = NOW() + INTERVAL '60 seconds',
    attempt_count = attempt_count + 1,
    updated_at = NOW()
FROM candidates c
WHERE j.id = c.id
RETURNING j.*;
~~~

This is an illustrative PostgreSQL pattern; it must run inside a transaction with lease/batch tuned to the workload. `SKIP LOCKED` lets other workers pick up other unlocked rows. It does not automatically protect against side effects after lease expiry, nor guarantee that the old worker has stopped.

### 10.3. Lease and Heartbeat

~~~text
Worker A claims job J, 60s lease.
A processes for 75s without renewing.
After 60s worker B reclaims J.
A and B both create artifact/payment.
~~~

Heartbeat/lease renewal or splitting tasks into short steps is needed. Yet even when leases work, a network pause/process pause can cause worker A to wake up after lease expiry. Use a fencing token/version so downstream rejects stale owners when side effects require exclusivity.

### 10.4. Fencing Token Differs from Lease Owner String

Each claim can increment a `lease_version`/fencing token. Downstream writes only accept a token newer than the last recorded token. Comparing only `lease_owner='worker-A'` fails to distinguish two ownership epochs if worker A reclaims the job. The token must be monotonic per job/lock scope and enforced downstream; storing a token in the job table without checking it at the side effect provides no real fencing.

## 11. Job Idempotency and At-Least-Once Execution

A worker may process a task, commit the result, and crash before marking the job SUCCEEDED. After restart, the job is reclaimed and runs again:

~~~text
A claims J.
A writes artifact/result.
A commits result.
A crashes before marking SUCCEEDED.
Lease expires.
B claims J and runs again.
~~~

This is at-least-once execution. If the output is a file with a random name each time, a retry may create two artifacts; if sending email, it may send twice. You need an idempotency key/business effect ledger or an operation that can safely overwrite.

### 11.1. Generating Results Keyed by Job ID

If a job produces one logical report, the storage key can be deterministic by job ID/version:

~~~text
reports/{tenantId}/{jobId}/result-v1.pdf
~~~

Retries can overwrite/verify the same artifact per contract. Do not generate a new random object key each time without cleanup/manifest; if artifact versioning is required, store separate output generations and publish only one authoritative pointer.

### 11.2. Do Not Mark SUCCEEDED Before Result Durability

Anti-pattern:

~~~text
UPDATE background_jobs SET status='SUCCEEDED';
COMMIT;
write artifact to object storage;
~~~

A process crash after the DB commit but before upload causes the API to report SUCCEEDED when the file does not exist. A protocol can upload to a temporary key, verify the durable object, and then commit result reference + SUCCEEDED; or use a `FINALIZING`/reconciliation result state. Tests must observe the real object storage stub/MinIO within scope, not just the status row.

### 11.3. Remote Side Effects Need Their Own Idempotency

A job may send a webhook, email, or charge a provider. Job idempotency does not automatically make external APIs idempotent. Sending the same job twice needs the same provider idempotency key/business event ID; test the remote simulator ledger to prove effects are not duplicated.

## 12. Retry, Backoff, and Terminal Failure

A job typically classifies errors:

| Error Type | Examples | Behavior |
| --- | --- | --- |
| Retryable | HTTP 503, connection reset, transient DB deadlock | Increment attempt, backoff, retry |
| Terminal | Invalid input, unsupported file type, forbidden operation | FAILED, no automatic retry |
| Unknown outcome | Provider timeout after it may have processed | Reconcile/idempotent retry |
| Cancellation | User requested stop | CANCELLED if before point-of-no-return |
| Worker crash | Process died, lease expired | Reclaim/restart per policy |

Backoff can be exponential with jitter, but needs a cap and max attempts. Do not use a short fixed delay that subjects downstream to retry storms; do not infinitely retry terminal errors.

### 12.1. Testing Retries Without Waiting Several Minutes

Inject a `Clock`/retry scheduler or configure small test backoffs while preserving production semantics. Test:

~~~text
Attempt 1 → stub 503 → RETRY_WAIT.
Advance controllable clock / trigger due retry.
Attempt 2 → stub 503 → RETRY_WAIT.
Attempt 3 → stub 200 → SUCCEEDED.
Assert attempt_count=3 and one business result.
~~~

If retry scheduling depends directly on `Instant.now()`, deterministic testing is difficult; inject `Clock`. Do not sleep for production backoff durations in CI.

### 12.2. Jitter Must Not Make Assertions Random

With full jitter, the actual delay falls within a range. Policy tests should verify the value is within bounds using a seeded random/test source or check that `available_at` falls in the expected interval; do not assert an exact random duration. For end-to-end integration tests, use a test strategy with deterministic delay/clock.

### 12.3. Dead-Letter and Operator Retry

When max attempts are exhausted, the job becomes FAILED or moves to a DLQ/queue. If manual retry exists, it needs an audited new command/attempt generation; do not arbitrarily edit status and cause duplicate external effects. Test operator retry after terminal failure and verify idempotency/attempt history.

## 13. Transaction Boundary: Workers Must Not Read Uncommitted Data

A common bug:

~~~java
@Transactional
public UUID createOrderAndSchedule() {
    Order order = repository.save(new Order(...));
    worker.processAsync(order.getId());
    return order.getId();
}
~~~

A worker running on a different thread/transaction can query before the order-creation transaction commits. It sees not found or processes incomplete data. If the caller rolls back, the task may still have run and created side effects for a nonexistent order.

### 13.1. Synchronizing with Commit

One option is triggering the worker after commit:

~~~java
@Transactional
public UUID createOrder() {
    Order order = repository.save(new Order(...));
    applicationEventPublisher.publishEvent(
        new OrderCreated(order.getId()));
    return order.getId();
}

@Component
public class OrderCreatedListener {

    @Async("reportExecutor")
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void onCreated(OrderCreated event) {
        worker.process(event.orderId());
    }
}
~~~

`@TransactionalEventListener(AFTER_COMMIT)` ensures the listener runs only when the transaction commits. However, an in-memory event can be lost if the process crashes after commit before listener execution; it does **not** replace a transactional outbox when durable delivery is required.

### 13.2. Rollback Integration Test

Scenario:

1. Open a transaction creating an order and publishing a domain event.
2. Intentionally roll back the transaction.
3. Verify the worker does not create a report/notification/charge for that order.
4. Verify the event listener did not execute after rollback.
5. Run the happy-path commit and verify the worker can see the committed row.

Use the real Spring transaction manager/DB; do not mock `TransactionSynchronizationManager`. Event listener tests must wait/observe completion with a deadline and clean up the executor.

### 13.3. Outbox When Loss Is Unacceptable

If the process crashes between DB commit and in-memory listener execution, the outbox row remains for the relay to recover. Crash/restart tests must check outbox persistence and eventual job execution, not just `@TransactionalEventListener` invocation.

## 14. Testing @Async Through a Real Spring Context and Executor

Integration tests for `@Async` need to go through the Spring proxy and use a real executor if the goal is verifying wiring, queuing, and lifecycle. Do not replace the executor with a mock when aiming to prove the execution boundary.

### 14.1. Probe with Latches

~~~java
@Component
public class AsyncProbe {
    private final CountDownLatch started = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicReference<String> threadName =
            new AtomicReference<>();

    @Async("reportExecutor")
    public CompletableFuture<String> run() throws InterruptedException {
        threadName.set(Thread.currentThread().getName());
        started.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Probe timeout");
        }
        return CompletableFuture.completedFuture("DONE");
    }

    public boolean awaitStarted(Duration timeout)
            throws InterruptedException {
        return started.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    public void release() { release.countDown(); }
    public String threadName() { return threadName.get(); }
}
~~~

The test calls through the injected Spring bean:

~~~java
@Test
void asyncMethodRunsOnConfiguredExecutor() throws Exception {
    CompletableFuture<String> future = probe.run();
    try {
        assertThat(probe.awaitStarted(Duration.ofSeconds(3))).isTrue();
        assertThat(probe.threadName()).startsWith("report-");
    } finally {
        probe.release();
    }
    assertThat(future.get(3, TimeUnit.SECONDS)).isEqualTo("DONE");
}
~~~

Required imports include JUnit, Spring, AssertJ, and concurrency classes. The latch confirms the worker started; do not use `Thread.sleep`. Always release latches in `finally`, set timeouts on futures, and shut down the executor/context. If an assertion fails before release, the thread can keep the Spring context alive and hang CI.

### 14.2. Proxy and Exceptions

Separating the worker into its own Spring bean ensures calls go through the proxy. Self-invocation via `this` in proxy mode can bypass `@Async`. With return type `CompletableFuture`, exceptions are stored in the future; the caller must observe completion. With `void @Async`, you need to check `AsyncUncaughtExceptionHandler`, job state, or error channel because exceptions do not propagate back to the caller.

### 14.3. Testing Executor Rejection

Configure a test executor with one thread and queue capacity one. Use a latch to block task A in the worker, submit B to occupy the queue, and submit C to trigger saturation. Assert C is rejected or caller-runs per policy; the API must not report accepted without a durable job record. Release A and await A/B completion; shut down the executor in `finally`.

## 15. Durable Job Integration Tests with PostgreSQL Testcontainers

If the job table is the source of acceptance, tests must prove the trigger writes a durable record, the worker claims it, and the result/status commits. Use PostgreSQL Testcontainers with real migrations; do not replace the repository with a mock.

### 15.1. API Returns 202 After Job Record Commits

~~~java
@Test
void acceptedResponseHasDurableJob() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();

    MvcResult result = mvc.perform(post("/api/reports")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"tenantId":"%s","format":"CSV"}
                """.formatted(tenantId)))
        .andExpect(status().isAccepted())
        .andReturn();

    UUID jobId = UUID.fromString(
        JsonPath.read(result.getResponse().getContentAsString(),
                      "$.jobId"));

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM background_jobs
        WHERE id=? AND tenant_id=?
        """, Integer.class, jobId, tenantId);

    assertThat(count).isEqualTo(1);
}
~~~

This is a fragment; imports, authentication/tenant fixtures, DTOs, migrations, and the JsonPath dependency are required. The worker may transition status from QUEUED to RUNNING/SUCCEEDED before the assertion; therefore check that the row exists and has a valid state, or pause the worker if an acceptance snapshot is needed.

### 15.2. Worker Does Not Read Uncommitted Data

~~~text
Thread A:
  BEGIN
  INSERT business row + job row
  signal inserted-but-uncommitted
  wait for test release
  COMMIT

Worker B:
  attempt claim/read while A transaction is open
  must not observe uncommitted job

Test:
  verify B has not executed before A commit
  release A to commit
  wait B claims and completes
~~~

Under PostgreSQL READ COMMITTED, worker B does not see uncommitted rows. If code enqueues an in-memory task before commit, the test can reproduce the worker reading a missing row; an after-commit/outbox design lets the worker see the job only after commit.

### 15.3. Checking Completion and Artifact

~~~sql
SELECT status, attempt_count, result_reference,
       lease_owner, lease_until
FROM background_jobs
WHERE id = :jobId;
~~~

Expect SUCCEEDED, a valid attempt count, a non-null result reference, and lease released/expired per contract. If the job creates a file, HEAD/read the artifact in real test storage (e.g., MinIO) to prove the file exists and its metadata/content are accurate. The status row alone is insufficient.

### 15.4. Restart and Lease Reclaim

1. Worker A claims the job and commits RUNNING + lease.
2. Stop A at a checkpoint before side effect or after an idempotent side effect.
3. Advance controllable `Clock` or expire the lease via test configuration.
4. Worker B reclaims in a new transaction.
5. Assert B resumes per the checkpoint/idempotency contract.
6. Assert no duplicate artifact/email/payment.
7. Verify the job eventually reaches a terminal state.

Do not sleep for the production lease duration; inject a small `Clock`/lease duration in tests while keeping state transition logic unchanged.

## 16. Concurrent Claim: Two Workers Must Not Own One Job Simultaneously

An integration test runs two worker instances or two independent transactions against the same PostgreSQL Testcontainer:

~~~text
Seed one QUEUED job J.
Start transaction A and B concurrently.
Both execute claim query using SKIP LOCKED.
Expected:
  exactly one worker returns J.
  other worker returns no J (or a different job).
  persisted lease owner/version belongs to winner.
~~~

With multiple jobs, each worker may pick up different rows. The oracle is that **one job never has two concurrent valid owners** in the same lease epoch.

### 16.1. Lease Expiry and Stale Worker

~~~text
A claims token 4 and pauses before result write.
Lease expires.
B claims token 5 and writes result + SUCCEEDED.
A resumes and attempts write with token 4.
Expected: stale write rejected; B result remains.
~~~

Merely checking that the job table has token 5 without passing/checking the token at the result store does not prove fencing. Downstream side effects must accept and reject stale tokens.

## 17. Scheduled Trigger Integration Test Without Waiting for Cron Wall Clock

Separate due-job discovery and enqueueing into a service:

~~~java
@Service
public class ReminderTrigger {
    private final Clock clock;
    private final ReminderJobRepository repository;

    public ReminderTrigger(
            Clock clock, ReminderJobRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }

    public int enqueueDueReminders() {
        return repository.enqueueDueBefore(clock.instant());
    }
}
~~~

A fixed-Clock unit test verifies the boundary; an integration test uses real PostgreSQL to check due-time queries and uniqueness:

~~~java
@Test
void triggerEnqueuesOnlyDueReminders() {
    Instant now = Instant.parse("2026-06-01T10:00:00Z");
    insertReminder("due-1", now.minusSeconds(1));
    insertReminder("due-2", now);
    insertReminder("future-1", now.plusSeconds(1));

    int enqueued = trigger.enqueueDueReminders();

    assertThat(enqueued).isEqualTo(2);
    assertThat(countJobs("due-1")).isEqualTo(1);
    assertThat(countJobs("due-2")).isEqualTo(1);
    assertThat(countJobs("future-1")).isZero();
}
~~~

Helpers/schema must map to the project. The `<= now` boundary must match policy. The test invokes the trigger service directly; a separate smoke test can check the scheduler bean/cron/time zone without waiting for real wall time.

### 17.1. Two Concurrent Triggers

Seed a due reminder and invoke the trigger from two concurrent transactions/instances. The database unique key can be `(reminder_id, schedule_occurrence)` or an idempotency key representing the occurrence. After both complete, only one job exists for that occurrence.

### 17.2. Schedule Occurrence Needs Identity

~~~text
(reminderId, scheduledForInstant)
(reminderId, businessDate, timezone)
(reportType, tenantId, scheduleWindow)
~~~

If cron runs again due to a restart, the same occurrence does not create a second job; the next occurrence must still be created normally.

## 18. Security Context and Tenant Context Across Background Boundaries

An HTTP request has a principal, security context, and tenant context bound to the request thread. An async executor runs on another thread; `ThreadLocal` does not propagate safely on its own.

You must decide which identity a background job runs under:

- **Actor-bound:** job stores actor/tenant, worker revalidates permissions or uses a policy snapshot.
- **Service principal:** worker uses a workload identity with limited permissions.
- **System job:** system job with explicit scope, audit, and tenant iteration.
- **Delegated action:** stores necessary authorization grant/consent with expiry/revocation semantics.

Do not pass the raw mutable `SecurityContext` across threads as a shortcut to bypass checks; do not assume a user's current role remains valid hours after job creation.

### 18.1. Testing Independence from Request ThreadLocal

~~~text
Given:
  User A of tenant A creates export job J.
When:
  HTTP request completes, worker thread executes J.
Then:
  Worker uses designed tenant/actor policy.
  Does not use request B's principal on reused thread.
  Does not access another tenant's data.
  Audit records correct initiator/service actor.
~~~

Create two users/tenants, submit jobs concurrently, and verify files/outputs and DB scope per tenant. Thread pool reuse is critical: a worker processing job A then B must not retain `ThreadLocal`/MDC/tenant context from A into B.

### 18.2. Intentional SecurityContext Propagation

Spring Security provides wrappers like `DelegatingSecurityContextExecutor`, but propagation is appropriate only if policy intends execution under that principal and the context lifecycle is cleared. For durable jobs running after a request or restart, storing principal ID/tenant ID/controlled authorization context is usually better than trying to propagate an in-memory `SecurityContext`.

Tests must reflect the production model, not just use `@WithMockUser` on the test thread.

### 18.3. MDC/Tracing Context

Correlation ID/trace context must be propagated through the task so logs can be linked, then cleared after execution. Test thread reuse on the worker:

1. Submit task A with trace A.
2. Submit task B with trace B.
3. Verify B's logs/probe do not carry trace A.
4. Submit a task without trace and verify it does not inherit stale context.

Do not log raw tokens or PII in MDC.

## 19. Cancellation, Timeout, and Graceful Shutdown

Cancellation cannot always stop work that has already started:

- QUEUED: can usually be cancelled before claim.
- RUNNING: cancellation is cooperative; the worker must check flags/interruption.
- Committed side effects: cannot pretend to roll back by cancelling a future.
- SUCCEEDED: cancellation is too late, requires compensation if supported by the domain.
- Shutdown: the system can drain, persist pending work, or abandon best-effort tasks per contract.

### 19.1. Testing Cancelling a Queued Job

Seed a QUEUED job and send cancel before the worker claims it. Then trigger the poller and verify the job executes no side effects and ends in status CANCELLED. If worker and cancel race, use locking/conditional updates so only one transition wins.

### 19.2. Testing Cancelling a Running Job

~~~text
Worker claims J → RUNNING → signals started → waits.
API cancel J → sets cancellation_requested.
Test releases worker.
Worker checks cancellation token at safe point.
Worker records CANCELLED or compensation state.
Assert no later side effects.
~~~

If the worker is non-cooperative or is calling an external provider without cancellation support, the API may return "cancellation requested" rather than declaring CANCELLED immediately. Tests must distinguish acceptance of the cancel request from actual completion.

### 19.3. Graceful Shutdown

An application shutting down can:

- Stop accepting new jobs.
- Drain running tasks within a grace period.
- Persist/release leases for unstarted jobs.
- Allow lease expiry/reclaim after restart.
- Enforce a shutdown deadline.

Tests must verify worker threads finish, job state is not falsely marked SUCCEEDED, and pending jobs have a recovery path. `waitForTasksToCompleteOnShutdown=true` only waits for executor tasks per configuration; it does not persist an in-memory queue.

### 19.4. Testing Shutdown Leaves No Stray Threads

After each integration test, stop owned schedulers/listeners/executors and await termination. Do not use daemon threads to hide resource leaks. Tests can check that the executor terminated and no job-owned side effects happen after teardown; do not assert zero threads across the whole JVM because Spring/containers have their own background threads.

## 20. Retry and Unknown Outcomes of Background Jobs

A job calling an HTTP provider can time out after the remote side already processed it. Classification:

| Outcome | Handling |
| --- | --- |
| Failure before side effect | Retry is generally safe per policy |
| Remote returns 503 definitely unprocessed | Bounded retry |
| Timeout/connection reset with unknown remote state | Query status/reconcile or idempotent retry |
| Side effect succeeded, DB mark failed | Retry must recognize existing result |
| Invalid payload | Terminal failure/quarantine |
| Max attempts exhausted | FAILED + alert/manual repair if needed |

### 20.1. Testing Unknown Outcomes

A stateful HTTP stub records the effect and drops the response. The worker retries with the same idempotency key. The oracle verifies the provider ledger has one business effect, the job produces no duplicate output, and eventually reaches the policy-defined outcome.

### 20.2. Attempt Count and Business Effect Count Differ

A job might run 4 attempts while creating only one report artifact or one charge. Do not assert `attempt_count=1` when retrying is valid behavior; check attempts against retry policy and business effects against invariants.

### 20.3. Retries Must Be Bounded

Test max attempts, backoff cap, jitter bounds, next run time, error classification, and dead-letter/manual repair. Do not let a poison job continuously occupy an executor thread or starve the scheduler of capacity for other jobs.

## 21. Scheduled Jobs in a Multi-Instance Environment

An application has three replicas, each with an `@Scheduled` bean. Without distributed coordination, the same cron trigger can run three times:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Instance C
    participant DB as PostgreSQL
    A->>DB: find due reminders
    B->>DB: find due reminders
    C->>DB: find due reminders
    DB-->>A: same rows
    DB-->>B: same rows
    DB-->>C: same rows
    A->>DB: enqueue jobs
    B->>DB: enqueue duplicate jobs
    C->>DB: enqueue duplicate jobs
~~~

A simple scheduler method is not a distributed lock by itself. Choose a clear contract:

- Any instance can trigger, but enqueueing is idempotent by unique key.
- Only one instance has trigger rights via distributed lock/leader election.
- Multiple instances claim rows using an atomic mechanism such as `FOR UPDATE SKIP LOCKED`.
- The scheduler emits a message with a deduplication key and the consumer processes idempotently.

### 21.1. Testing Multiple Scheduler Instances

Seed a due reminder. Start two independent scheduler/trigger instances sharing the same PostgreSQL Testcontainer and call enqueue concurrently. After both transactions complete, only one job exists for that occurrence; no duplicate notifications/artifacts. A unique key could be `(reminder_id, schedule_occurrence)`.

A single-instance test on one JVM can pass while production running multiple pods enqueues three times. For multi-instance deployments, tests must simulate real concurrency or check idempotency at the database boundary.

### 21.2. Distributed Locks Need Semantics

If using ShedLock or DB advisory locks, check:

- Lock name/scope matches the task.
- Whether lease/`lockAtMostFor` expires when a task runs long.
- Whether `lockAtLeastFor` delays the next run.
- Whether process death releases the lock or waits for expiry.
- How clock skew affects timestamps.
- Whether the lock is held across execution or only during trigger/enqueue.

Do not merely verify `lockProvider.lock()` was called. Run two lock clients concurrently and verify durable jobs/business effects.

### 21.3. Lease Expiry While Task Still Runs

~~~text
Instance A acquires lock, task A blocks at barrier.
Lease expires.
Instance B acquires lock and starts same task.
A has not stopped yet.
~~~

Lock expiry does not kill process A. If the task has side effects, idempotency or a fencing token checked downstream is required. Tests use latches to coordinate A/B, not sleep guessing lease expiry.

## 22. Clock, Time Zone, and DST

"Is due" logic should depend on `Clock`:

~~~java
@Component
public class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !expiresAt.isAfter(clock.instant());
    }
}
~~~

A production bean could be:

~~~java
@Bean
Clock systemClock() {
    return Clock.systemUTC();
}
~~~

Tests use a fixed `Clock`:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-06-01T10:00:00Z"),
    ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T09:59:59Z"))).isTrue();

assertThat(policy.isExpired(
    Instant.parse("2026-06-01T10:00:01Z"))).isFalse();
~~~

This is a unit/policy test for the time boundary. Swapping the `Clock` bean does not necessarily replace the internal clock of `TaskScheduler`/Quartz; scheduler tests should use a controllable trigger or an appropriate scheduler test hook.

### 22.1. Cron Must Specify a Time Zone

Cron `0 0 9 * * MON-FRI` does not mean the same across all time zones. With UTC, it schedules 09:00 UTC; with a local time zone, DST can shift the offset. Put `ZoneId` explicitly in configuration rather than relying on the host/container default time zone.

### 22.2. DST Can Make Local Times Missing or Repeated

A local time may not exist when clocks spring forward, or occur twice when falling back. If a business schedule uses local business time, test around DST transitions using `ZoneId`/`ZonedDateTime` and define skip/run-once/run-twice behavior. Do not assume every day is exactly 24 hours.

### 22.3. Schedule Occurrence Needs Identity

~~~text
(reminderId, scheduledForInstant)
(reminderId, businessDate, timezone)
(reportType, tenantId, scheduleWindow)
~~~

If cron re-runs due to restart, the same occurrence must not create a second job; the next occurrence must still be created normally. Do not use reminder ID alone as an idempotency key if the business requires daily/hourly execution.

## 23. Security Context and Tenant Context Across Background Boundaries

An HTTP request has a principal, security context, and tenant context tied to the request thread. An async executor runs on a different thread; `ThreadLocal` does not propagate safely automatically.

Define which identity the worker runs under:

- **Actor-bound:** store actor/tenant; worker revalidates permissions or uses an authorization snapshot with expiry.
- **Service principal:** workload identity with limited permissions.
- **System job:** explicit tenant scope, audit, and controlled iteration.
- **Delegated action:** stored grant/consent with expiry/revocation semantics.

Do not pass the raw mutable `SecurityContext` between threads as a way to skip checks; do not assume a user's current role remains valid hours after job creation.

### 23.1. Testing Tenant Isolation and Thread Reuse

~~~text
Given:
  User A tenant A creates export job JA.
  User B tenant B creates export job JB.
When:
  One worker thread processes JA then JB.
Then:
  Output JA contains only A data.
  Output JB contains only B data.
  Audit records correct initiator/service actor.
  JB does not inherit JA's ThreadLocal/MDC/tenant context.
~~~

Create two users/tenants and check output + DB scope per tenant. Spring Security has wrappers like `DelegatingSecurityContextExecutor`, but use them only if policy requires principal propagation and contexts are cleared. For durable jobs after restart, storing controlled principal ID/tenant ID/authorization context is usually more appropriate than propagating an in-memory `SecurityContext`.

### 23.2. MDC/Tracing Context

Correlation ID/trace context needs to propagate through the task and then be cleared after execution. Test worker thread reuse: task A carries trace A, task B carries trace B, and a task without trace must not inherit the prior trace. Do not log raw tokens or PII in MDC.

## 24. Cancellation, Timeout, and Graceful Shutdown

Cancellation cannot always stop work that has already started:

- QUEUED: usually cancellable before claim.
- RUNNING: cancellation is cooperative; the worker must check flags/interruption.
- Committed side effects: cannot pretend to roll back by cancelling a future.
- SUCCEEDED: cancellation is too late; compensation is needed if the domain supports it.
- Shutdown: drain, persist pending work, or abandon best-effort per contract.

### 24.1. Testing Cancelling a Queued Job

Seed a QUEUED job and send cancel before the worker claims it. Trigger the poller and verify the job produces no side effects and ends in status CANCELLED. If worker and cancel race, use locking/conditional updates so only one transition wins.

### 24.2. Testing Cancelling a Running Job

~~~text
Worker claims J → RUNNING → signals started → waits.
API cancel J → sets cancellation_requested.
Test releases worker.
Worker checks cancellation token at safe point.
Worker records CANCELLED or compensation state.
Assert no later side effects.
~~~

If the worker is non-cooperative or is calling an external provider that does not support cancellation, the API may return "cancellation requested" instead of declaring CANCELLED immediately. Tests distinguish acceptance of the cancel request from actual completion.

### 24.3. Graceful Shutdown

An application can stop accepting new jobs, drain tasks during a grace period, persist/release leases for unstarted jobs, and allow lease expiry/reclaim after restart. Tests verify worker threads terminate, job state is not falsely marked SUCCEEDED, and pending jobs have a recovery path.

`waitForTasksToCompleteOnShutdown=true` only waits for executor tasks per configuration; it does not persist an in-memory queue. After tests, stop owned schedulers/listeners/executors and await termination. Do not use daemon threads to mask resource leaks; do not assert zero threads across the whole JVM because Spring/containers have their own background threads.

## 25. Retry and Unknown Outcomes of Background Jobs

A job calling an HTTP provider can time out after the remote side already processed it:

| Outcome | Handling |
| --- | --- |
| Failure before side effect | Retry is generally safe per policy |
| Remote returns 503 definitely unprocessed | Bounded retry |
| Timeout with unknown remote processing state | Query status/reconcile or idempotent retry |
| Side effect succeeded, DB mark failed | Retry recognizes existing result |
| Invalid payload | Terminal failure/quarantine |
| Max attempts exhausted | FAILED + alert/manual repair |

### 25.1. Testing Unknown Outcomes

A stateful HTTP stub records the effect and drops the response. The worker retries with the same idempotency key. The oracle verifies the provider ledger has one business effect, the job creates no duplicate output, and eventually reaches the policy-defined outcome.

### 25.2. Attempts and Business Effects Differ

A job may run 4 attempts while creating only one report artifact or one charge. Do not assert `attempt_count=1` when retrying is valid behavior; verify attempts against retry policy and business effects against invariants.

### 25.3. Retries Are Bounded

Verify max attempts, backoff cap, jitter bounds, next run time, error classification, and dead-letter/manual repair. Do not let a poison job occupy an executor indefinitely or prevent the scheduler from processing other jobs.

## 26. Artifacts and Business Results Must Be Durable Before Reporting SUCCEEDED

An export job may produce a CSV/PDF file, object storage key, checksum, and metadata. Ordering should follow a contract:

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant S as Object Storage
    participant D as PostgreSQL
    W->>S: Upload temporary artifact
    S-->>W: Durable object reference
    W->>S: Verify metadata/checksum
    W->>D: Save result reference + SUCCEEDED
    D-->>W: COMMIT
~~~

If upload succeeds but the DB update fails, a retry can inspect the deterministic object key and proceed. If the DB marks SUCCEEDED before upload, the API can report a missing file.

### 26.1. Testing with MinIO/Testcontainers

If the storage boundary is in scope, use a MinIO container or local object storage emulator:

- Worker runs the job with synthetic data.
- Wait for job status SUCCEEDED.
- Read the object using the key in the result reference.
- Verify content type, size, checksum, and file content.
- Verify the object belongs to the right tenant/job namespace.
- Retry after failure does not create multiple artifacts outside policy.

Do not merely mock `ObjectStorage.put()`. If the provider lacks a suitable Testcontainers image, use a local HTTP stub/stateful storage fake over sockets and state the limitations explicitly.

### 26.2. Failure Between Upload and DB Commit

Inject a failure after the object upload succeeds but before the DB transaction records the result. After recovery, the job must not report SUCCEEDED without a valid result reference; temporary objects can be reused or cleaned up by a reconciler. Tests check both the DB row and storage state, not just exceptions.

### 26.3. Download Is Another Boundary

A SUCCEEDED job does not automatically grant permission to download the file. The download endpoint must verify tenant/owner, artifact readiness, and signed URL TTL. Test that a tenant B user cannot read a tenant A file even when knowing the job ID/object key.

## 27. Email/Webhook and Side Effects Outside the Transaction

A worker may write to the DB, send email, publish events, and call webhooks. One DB transaction does not cover all those effects.

~~~text
Invoice row + EmailOutbox row COMMIT together.
Email relay sends with stable message ID.
Provider accepts email.
Relay crashes before marking sent.
Relay retries.
~~~

Standard SMTP does not guarantee global idempotency merely from reusing a Message-ID. If the provider does not support deduplication, the system must accept/mitigate duplicate risk or design reconciliation. Tests observe the email simulator ledger rather than merely verifying `mailSender.send`.

### 27.1. Transactional Event and Crash Window

`@TransactionalEventListener(AFTER_COMMIT)` prevents a worker from reading uncommitted data, yet an in-memory listener still has a post-commit crash window. For tasks that must be durable, the job row/outbox should be written in the same transaction. Two distinct scenarios:

- Rollback: no job/outbox and no worker side effect.
- Commit + process crash before trigger: durable job/outbox remains for the relay to recover.

A rollback test does not replace a crash-after-commit test.

### 27.2. Manual Retry and Audit

An operator retrying a FAILED job must create an audited attempt generation or retry command; do not arbitrarily edit status and repeat external effects. Verify actor, reason, permissions, idempotency key, and history. A manual retry must not erase evidence of prior attempts.

## 28. Failure Scenarios Matrix

| Failure Point | Observable State | Invariant to Check |
| --- | --- | --- |
| Request validation fails | No job | No phantom acceptance |
| Job insert/transaction fails | No durable job/outbox | Must not return false accepted |
| Executor rejects task | No durable acceptance if in-memory | Clear rejection contract |
| Process crash after memory enqueue | Task may be lost | Best-effort or durable guarantee |
| DB commits job, worker hasn't claimed | QUEUED | Recovers after restart |
| Worker claims then crashes | RUNNING + lease | Lease expiry/reclaim |
| Worker creates artifact then crashes | Artifact may exist, job not SUCCEEDED | Retry creates no duplicates |
| Provider effect succeeds, response lost | Unknown remote outcome | Idempotency/reconciliation |
| DB result commits then worker crashes | Result durable, status may not be terminal | Resume does not repeat side effect |
| Two scheduler instances | Duplicate trigger | One occurrence/job |
| Lock expires while task runs | Two workers may overlap | Fencing/idempotency |
| Concurrent cancel and claim | One transition wins | Do not run cancelled job against policy |
| Shutdown mid-task | Partial work | Graceful drain/reclaim |
| Retry attempts exhausted | FAILED/DLQ | No infinite retry |
| Tenant revoked after enqueue | Actor state changed | Revalidate/snapshot policy |
| DST/time zone transition | Cron ambiguity | Schedule occurrence contract |

### 28.1. Trigger Failure and Worker Failure Are Two Tests

A DB failing to save a job is an acceptance failure; a worker timing out after claiming is an execution failure. The two errors have different status/API behavior, retries, and observability. A trigger test does not replace a worker test.

## 29. Common Anti-Patterns

| Anti-Pattern | Why It Doesn't Prove Enough | Proper Verification |
| --- | --- | --- |
| HTTP 202 then test ends | Only knows the trigger returned accepted | Verify job persisted and result |
| Verify async method was called | Does not prove proxy/executor ran | Spring context + latch + outcome |
| Self-invocation `@Async` | Proxy may be bypassed | Separate worker bean |
| `@Async void`, ignore exceptions | Caller receives no errors | Error handler/job failure state |
| Unbounded executor queue | Overload accumulates in memory | Saturation/rejection test |
| Executor accepted task = durable | Process crash can lose it | Job table/outbox/broker |
| Cron runs once in test | Production has multiple replicas | Multi-instance/idempotent occurrence |
| Wait for real cron via sleep | Slow/flaky | Inject `Clock`/trigger |
| Fixed Clock while scheduler uses system clock | Trigger is not controlled | Controlled `TaskScheduler` |
| Worker runs before DB commit | Reads missing/partial data | `AFTER_COMMIT` or outbox |
| Verify `lockProvider.lock` | Does not prove lock exclusivity | Two instances + shared store |
| Lease owner string without fencing | Stale worker writes after reclaim | Monotonic token checked downstream |
| Mark SUCCEEDED before artifact upload | API falsely reports complete | Verify artifact durability before status |
| Retry generates random object key | Duplicate artifacts | Deterministic key/idempotency |
| Job idempotency treated as provider idempotency | Remote effect still duplicates | External simulator ledger |
| Cancel future = rollback side effect | Remote work may already be committed | Cooperative cancellation/compensation |
| Shutdown executor without drain | In-memory tasks may be lost | Shutdown/reclaim contract |
| ThreadLocal keeps tenant across tasks | Cross-tenant data leak | Context propagation/cleanup test |
| Clean up DB while worker still runs | Late writes recreate rows | Stop/await worker before cleanup |
| Test-managed transaction hides visibility | Worker cannot see fixture | Commit fixture before execution |

## 30. Practice Exercises

### Exercise 1 — HTTP 202 Yet Task Never Runs

The API returns 202 and verifies the worker method was called, but the file does not exist.

**Requirement:** Identify the missing boundary and completion oracle.  
**Hint:** Job status, worker execution, artifact storage, and bounded polling.

### Exercise 2 — @Async Self-Invocation

One method calls another `@Async`-annotated method in the same bean; the test thread remains the request thread.

**Requirement:** Explain the proxy boundary and fix the architecture.  
**Hint:** Separate worker bean, Spring proxy, latch test.

### Exercise 3 — Executor Saturation

An executor has one thread and queue capacity one. Three requests arrive while the first task blocks.

**Requirement:** Design a deterministic test for the third request.  
**Hint:** `CountDownLatch`, rejection policy, and API acceptance semantics.

### Exercise 4 — Worker Runs Before Commit

A request transaction creates an order and submits an async worker; the worker cannot find the order.

**Requirement:** Describe the failure window and write rollback/commit tests.  
**Hint:** Worker thread runs in a different transaction, `AFTER_COMMIT` or outbox.

### Exercise 5 — Multi-Replica Scheduler

Three instances share the same cron and create three jobs for one reminder occurrence.

**Requirement:** Design the invariant and test.  
**Hint:** Unique occurrence key, distributed lock or atomic claim; two independent contexts.

### Exercise 6 — Clock and DST

Cron runs at 09:00 local time, but the host time zone differs, on a DST transition day.

**Requirement:** Define the time zone contract and boundary tests.  
**Hint:** `ZoneId`, injected `Clock`, scheduled occurrence identity.

### Exercise 7 — Lease Expiry and Stale Worker

Worker A pauses; lease expires, B reclaims and finishes; A wakes up and writes the result.

**Requirement:** Test fencing.  
**Hint:** Monotonic fencing token checked at downstream writes.

### Exercise 8 — Artifact Exists Yet Status Is RUNNING

A worker uploads the file and crashes before updating DB status.

**Requirement:** Design retry/reconciliation without creating duplicate files.  
**Hint:** Deterministic storage key, checksum, and FINALIZING state.

### Exercise 9 — Status SUCCEEDED Yet File Missing

DB updates to SUCCEEDED before upload; process crashes.

**Requirement:** Fix the ordering and write integration assertions.  
**Hint:** Verify durable object before result reference/SUCCEEDED.

### Exercise 10 — Remote Provider Timeout

An email/payment provider processes successfully, but the response is lost; the job retries.

**Requirement:** Distinguish attempts from business effects.  
**Hint:** Stateful simulator ledger and stable idempotency key.

### Exercise 11 — Cancel and Claim Race

A worker claims a QUEUED job at the same time a user cancels it.

**Requirement:** Determine which transition wins and whether side effects may run.  
**Hint:** Conditional update/row lock, state machine, deterministic barrier.

### Exercise 12 — Leaked Tenant ThreadLocal

A worker processes tenant A then tenant B on the same thread; task B mistakenly accesses A.

**Requirement:** Test and fix it.  
**Hint:** Intentional context propagation, context clearing, scoped DB queries.

### Exercise 13 — Shutdown While Job Is Running

The application shuts down after a worker writes a partial result.

**Requirement:** Distinguish drain, retry, and compensation.  
**Hint:** Graceful timeout, lease/reclaim, idempotent side effects.

### Exercise 14 — Manual Retry of a FAILED Job

An operator retries a job that already sent a webhook once.

**Requirement:** Prevent sending a duplicate webhook or corrupting attempt history.  
**Hint:** Retry generation, idempotency contract, provider journal.

### Exercise 15 — Choosing Appropriate Tests

A team uses only unit tests for cron and a mock executor for the async worker.

**Requirement:** Propose a test matrix.  
**Hint:** Clock policy, Spring proxy, PostgreSQL job claim, multi-instance scheduler, artifact/provider boundary.

## 31. Review Checklist for Background and Scheduled Integration Tests

- [ ] Distinguishes trigger, submission, acceptance, execution, completion, and recovery.
- [ ] HTTP 202 is returned only per the acceptance contract; durable acceptance has a persisted job/outbox.
- [ ] In-process executor is documented at its true durability level.
- [ ] `@Async` tests go through the Spring proxy; do not rely on self-invocation.
- [ ] Executor has bounded capacity, rejection/backpressure policy, and a saturation test.
- [ ] Async exceptions are observed via `Future`/error handler/job state.
- [ ] Latches/futures/polling have timeouts and cleanup in `finally`.
- [ ] Scheduler logic is decoupled from wall-clock triggers for testability.
- [ ] Clock/time zone/cron/DST have explicit contracts.
- [ ] Multi-instance scheduler is tested or enqueueing is idempotent per occurrence.
- [ ] Distributed lock/lease covers expiry, crash, and stale-owner semantics.
- [ ] Durable job table has state machine, attempts, lease, and recovery.
- [ ] Worker claim uses a transaction/atomic query; concurrency tests use independent connections.
- [ ] Lease fencing tokens are enforced downstream where required.
- [ ] Workers do not read uncommitted fixtures.
- [ ] Outbox/job records are written in the same business transaction when tasks must not be lost.
- [ ] Job result/artifact is durable before status SUCCEEDED.
- [ ] Retry/unknown outcomes use idempotency for external effects.
- [ ] Max attempts, backoff, jitter, and terminal failures are tested.
- [ ] Cancellation distinguishes requested from completed; committed side effects have compensation policy.
- [ ] Graceful shutdown does not lose the recovery path or falsely mark success.
- [ ] Security/tenant context is propagated or revalidated properly; `ThreadLocal`/MDC is cleared.
- [ ] Workers do not use stale principals to bypass revoked permissions.
- [ ] Artifact/download endpoints check tenant/owner and readiness.
- [ ] Testcontainers uses real schema/migrations and test-owned endpoints.
- [ ] Parallel tests have isolated IDs/resources and do not delete shared jobs/queues.
- [ ] Cleanup stops schedulers/workers/executors before deleting fixtures.
- [ ] CI detects 0 integration tests and retains job/event diagnostics.
- [ ] CI deadlines are bounded; no sleeping for production cron/backoff intervals.
- [ ] Conclusions are strictly scoped to observed durability/execution contracts.

## 32. Summary

**The boundary between trigger calls and background work is the boundary between "the system accepted responsibility" and "the system produced a result".** An HTTP 202, `@Async` call, cron tick, executor acceptance, or broker acknowledgment does not by itself prove that the worker completed the business work.

Verify every milestone: triggers are authorized and idempotent; acceptance is durably persisted if required by contract; workers claim and execute under lease/ownership policy; transactions and external side effects have recovery; results/artifacts are durable before SUCCEEDED; retries/cancellations/shutdowns neither duplicate nor lose work. For schedulers, add clock/time zone, DST, and multi-instance coordination. For workers, add context propagation, tenant security, backpressure, and cleanup.

JUnit, Spring TestContext, Testcontainers, PostgreSQL, stateful broker/storage test doubles, latches/barriers, and bounded polling verify both trigger and execution. **A test is complete only when it proves the contract at both boundaries with observable, repeatable evidence in CI.**
