# Observing Job Start, Completion, and Failure States

> **Chapter:** Background and Scheduled Tasks  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learning to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies. This lesson practices JUnit, Spring TestContext, PostgreSQL/Testcontainers, transactions, fixtures, deadlines, and data isolation to verify that jobs observably **start, complete, or fail** in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **scheduler trigger**, a **job run**, an **attempt**, a **business operation**, and a **side effect**.
2. Define `RUNNING`, `SUCCEEDED`, `FAILED`, `UNKNOWN` (and `QUEUED`/`RETRYING` if the system needs them), along with invariants for start times, end times, and outcomes.
3. Explain why a `"Job started"` log line or an `@Scheduled` method returning is **insufficient** proof that data committed and consumers/downstream finished.
4. Design a durable `job_runs` table and test **start records**, business transactions, and terminal statuses across proper transaction boundaries.
5. Write Spring Boot/JUnit/PostgreSQL Testcontainers integration tests verifying success, processing **0 items**, pre-commit failures, retries, and orphaned states after crashes.
6. Know how to **inject deterministic failures** mid-transaction, avoiding `Thread.sleep` or arbitrary cron execution times.
7. Observe schedulers, workers, databases, and messaging using **metrics, structured logs, and trace/correlation IDs** while avoiding high-cardinality metric labels or sensitive information.
8. Distinguish test deadlines, attempt timeouts, cron schedules, retry/backoff, and `lease` across multiple instances.
9. Understand traps in Spring `@Scheduled`, `@Async`, AOP `@Transactional`, exception handlers, Quartz/Kubernetes CronJobs, and worker process restarts.
10. Design a CI checklist explicitly stating **which boundaries were actually tested**, uncertain states, and inconclusive cases.

## 1. What Does "A Job Ran" Mean?

Suppose the learning platform has a periodic job: marking expired `Enrollment` records as `EXPIRED` so another service stops granting learning access.

Example flow:

```text
Spring scheduler: every 5 minutes
  -> EnrollmentExpirySchedule.tick()
  -> EnrollmentExpiryRunner.runOnce(runId, cutoff)
       -> Write job_runs: RUNNING
       -> EnrollmentExpiryWorker.expireBefore(cutoff)
            -> PostgreSQL: UPDATE enrollments
            -> COMMIT transaction
       -> Write job_runs: SUCCEEDED, processed_count=N
  -> Scheduler continues to next cycle
```

In production, the task might extend to a transactional outbox publishing `EnrollmentExpired` to Kafka. Yet a single log line `"Job started"` does not reveal:

- Did the scheduler **actually reach schedule** or did a thread merely initialize?
- Did execution enter the worker method or get skipped by a lock/feature flag?
- Did the worker process any rows?
- Was an exception caught and swallowed?
- Did the worker transaction commit, roll back, or end with an **ambiguous** commit outcome due to a dropped connection?
- Was the status durably persisted before the process died?
- If the job emits events, has the Kafka broker/consumer processed them yet?
- Could two pods running the job concurrently overwrite each other or perform the same side effect twice?

For reliable testing, we must **define what is observable at each boundary** rather than assuming "method returned = done" across every architecture.

## 2. Distinguishing Trigger, Job Run, Attempt, and Business Effect

| Concept | Definition | Example | Easily Confused With |
| --- | --- | --- | --- |
| **Schedule/trigger** | Signal requesting execution evaluation | Cron 00:05 UTC | Does not guarantee job starts |
| **Job definition** | Type of work to perform | `enrollment-expiry` | Not a single run |
| **Job run** | One logical execution with its own `runId` | Run R-42 | Not the entire job history |
| **Attempt** | One try of a run/operation, possibly retried | Attempt 2 after timeout | Not always a new job run |
| **Business key** | Target entity/intent being processed | Enrollment ID | Not replaceable with `runId` |
| **Side effect** | Committed mutation or externally accepted action | DB UPDATE, Kafka event, email | Does not equate to "job SUCCEEDED" |
| **Correlation ID** | Identifier linking logs/hops | `it-job-42` | Not authentication/idempotency |
| **Trace ID/span ID** | Distributed tracing context | One trace containing many spans | Not used as a business key |

A scheduler might trigger twice while the worker runs only once due to a distributed lock. Conversely, one run might involve three attempts due to retries. When reporting metrics and states, state explicitly **what is being counted**.

### 2.1. Missed Schedules Might Not Create a Job Run

If the application is down at 02:00, an in-process `@Scheduled` cron normally **does not automatically store** missed triggers to replay upon restart. A `job_runs` table containing only created runs is insufficient to prove schedule adherence.

To verify "on schedule", additional observability is needed:

- Configured schedule and actual time zone.
- `scheduler.trigger`/`scheduler.skip` metrics or dedicated audits.
- Last successful run and `expected_next_run_at` (if specified).
- Missed-trigger/latency alerts, or a **durable** job scheduler with misfire policies like Quartz.
- If using Kubernetes CronJob, observe controller schedules and Jobs/Pods, not just application tables.

## 3. State Machine: Started, Succeeded, Failed, Unknown

### 3.1. Minimal State Machine

```mermaid
stateDiagram-v2
    [*] --> RUNNING: insert job_runs + commit
    RUNNING --> SUCCEEDED: worker transaction commit + status commit
    RUNNING --> FAILED: confirmed rollback error + status commit
    RUNNING --> UNKNOWN: crash/commit outcome ambiguous/recovery
    UNKNOWN --> SUCCEEDED: reconcile confirms success
    UNKNOWN --> FAILED: reconcile confirms failure
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Here `UNKNOWN` does not mean "the job definitely failed". It records **insufficient evidence** to conclude; a committed effect may exist even though status was not written in time.

Other systems may require `QUEUED`, `CLAIMED`, `RETRYING`, `CANCELLED`, `TIMED_OUT`, or `ABANDONED`. There is no single mandatory set of state names for all applications. What matters is stable transition semantics without illicitly reversing outcomes.

### 3.2. State Invariants

| Invariant | What to Check |
| --- | --- |
| Each `runId` is unique | No two `job_runs` rows share the same run ID |
| `RUNNING` has `started_at` | Start was durably recorded |
| `RUNNING` lacks `finished_at` | Do not assume forever running if process died |
| `SUCCEEDED` has `finished_at` and result | Worker committed and terminal update confirmed |
| `FAILED` has proper error code and end time | Error classified, no exception/secret dumps |
| `UNKNOWN` is not shown as definite `FAILED` | Requires recovery/reconciliation |
| Never revert terminal states to `RUNNING` arbitrarily | Prevents re-running same run and corrupting audit |
| `processed_count = 0` can be `SUCCEEDED` | Having no data to process is not an error |
| Never mark success before DB commit | Avoids "false green" if transaction rolls back |
| A business effect is not duplicated on retry | Idempotency at DB/provider/message boundaries |

### 3.3. Start Does Not Mean Acceptance Succeeded

If the scheduler invokes `runOnce` while the database is unavailable, even the `RUNNING` row may **fail to be created**. That is an error at the **start-observation step**, not a business worker failure.

Conversely, if `RUNNING` is recorded first and then the worker cannot run because a dependency is down, the `job_runs` table must reflect that the run started and ended as `FAILED` or `UNKNOWN` per evidence. Never falsely record `SUCCEEDED` just because the trigger method finished without throwing.

## 4. Standard Timeline and Gaps to Test

### 4.1. Success Path

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant R as JobRunner
    participant A as JobRunStore
    participant W as ExpiryWorker
    participant DB as PostgreSQL
    S->>R: runOnce(runId, cutoff)
    R->>A: start RUNNING
    A->>DB: INSERT job_runs + COMMIT
    R->>W: expireBefore(cutoff)
    W->>DB: UPDATE enrollments
    DB-->>W: COMMIT business transaction
    W-->>R: processedCount=N
    R->>A: succeeded(runId, N)
    A->>DB: UPDATE job_runs + COMMIT
    R-->>S: SUCCEEDED
```

Only after **both the business commit and the terminal status commit** do we have durable evidence of `SUCCEEDED` for the run in this design.

### 4.2. Failure Before Business Commit

```text
start RUNNING: COMMITTED
    |
business UPDATE enrollments (transaction still open)
    |
failpoint throws runtime exception
    |
business transaction ROLLBACK
    |
mark FAILED: separate transaction COMMITTED
    |
run has status FAILED, enrollment stays ACTIVE
```

Tests must assert **both facts**: the business effect rolled back and the failure record persisted. Recording `FAILED` inside **the same rolled-back transaction** loses that status—a common audit design bug.

### 4.3. Crash After Commit Before Terminal Status

```text
start RUNNING: committed
business UPDATE: committed
          |
          X crash before mark SUCCEEDED
          |
database: enrollment already EXPIRED
job_runs: still RUNNING
```

You cannot conclude `FAILED` merely because a run remains `RUNNING` for a long time. Recovery must reconcile authoritative data, leases/heartbeats, job semantics, and downstream evidence to transition to `UNKNOWN` and reconcile.

### 4.4. Terminal Status Update Fails

If the worker commits successfully yet `UPDATE job_runs SET status='SUCCEEDED'` fails due to a database outage, do **not** catch that error and write `FAILED` as if the business worker rolled back. The job state may remain `RUNNING`/`UNKNOWN` while the business effect has already occurred.

This is a critical distinction between "failing **business processing**" and "failing **to record the outcome**".

## 5. Data Model for Observing Durable State

### 5.1. Example PostgreSQL Migration

```sql
CREATE TABLE enrollments (
    id           UUID PRIMARY KEY,
    learner_sub  VARCHAR(160) NOT NULL,
    course_id    VARCHAR(120) NOT NULL,
    status       VARCHAR(30) NOT NULL
                    CHECK (status IN ('ACTIVE','EXPIRED')),
    expires_at   TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ
);

CREATE INDEX ix_enrollments_expiry_due
    ON enrollments(expires_at, id)
    WHERE status = 'ACTIVE';

CREATE TABLE job_runs (
    run_id          UUID PRIMARY KEY,
    job_name        VARCHAR(120) NOT NULL,
    trigger_source  VARCHAR(50) NOT NULL,
    status          VARCHAR(20) NOT NULL
                      CHECK (status IN (
                        'RUNNING','SUCCEEDED','FAILED','UNKNOWN')),
    cutoff_time     TIMESTAMPTZ NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL
                      DEFAULT CURRENT_TIMESTAMP,
    finished_at     TIMESTAMPTZ,
    processed_count INTEGER NOT NULL DEFAULT 0
                      CHECK (processed_count >= 0),
    error_code      VARCHAR(80),
    attempt         INTEGER NOT NULL DEFAULT 1
                      CHECK (attempt >= 1),
    correlation_id  VARCHAR(160) NOT NULL
);

CREATE INDEX ix_job_runs_recent
    ON job_runs(job_name, started_at DESC);

CREATE INDEX ix_job_runs_incomplete
    ON job_runs(job_name, started_at)
    WHERE status IN ('RUNNING','UNKNOWN');
```

This is a teaching schema. Production might add `next_retry_at`, `leased_until`, `worker_id`, `heartbeat_at`, `error_category`, `input_hash`, aggregate keys, execution parameters, or other correlation metadata.

### 5.2. Do Not Store Raw Exceptions in Status

A stable `error_code` like `BUSINESS_RULE`, `DEPENDENCY_TIMEOUT`, `DATABASE_UNKNOWN`, or `CANCELLED` is far more useful for dashboards than verbatim exception messages. Messages can leak SQL parameters, endpoints with secrets, PII, or tokens.

Detailed (redacted) stack traces belong in logs/access-controlled telemetry under a retention policy, **not in an open DB field returned to every caller**.

### 5.3. Timestamps Must Not Be Misinterpreted

- `started_at`: when the start record commits, according to the DB clock if `CURRENT_TIMESTAMP` is used.
- `cutoff_time`: the instant against which business data is evaluated; should be passed into the run deterministically.
- `finished_at`: when the terminal status is written.
- `duration`: difference between meaningful points; for accurate execution duration, use a monotonic in-process timer and/or Micrometer Timer.
- `heartbeat_at`: liveness signal; does not guarantee a transaction committed.
- `next_scheduled_at`: projected scheduler fire time, not `started_at`.

Do not use adjustable JVM wall-clock time to compute durations sensitive to clock jumps; `System.nanoTime` or metrics Timers are more appropriate. When comparing DB timestamps against Java `Instant.now`, account for clock skew/time zones.

## 6. Spring Scheduler Is Only the Trigger Point

### 6.1. Cron-Based @Scheduled

In a Spring Boot Servlet application, you can configure:

```java
import java.time.Clock;
import java.util.UUID;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "jobs.enrollment-expiry",
    name = "enabled",
    havingValue = "true")
public class EnrollmentExpirySchedule {

    private final EnrollmentExpiryJobRunner runner;
    private final Clock clock;

    public EnrollmentExpirySchedule(
            EnrollmentExpiryJobRunner runner,
            Clock clock) {
        this.runner = runner;
        this.clock = clock;
    }

    @Scheduled(
        cron = "${jobs.enrollment-expiry.cron:0 */5 * * * *}",
        zone = "UTC")
    public void tick() {
        runner.runOnce(
            UUID.randomUUID(), clock.instant(), "CRON");
    }
}
```

For the annotation to be scanned, the app must enable scheduling (e.g., `@EnableScheduling`) in the appropriate configuration. The `Clock` bean can be:

```java
@Configuration
class JobClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

If the application already defines a `Clock` bean, do not create a duplicate arbitrarily.

### 6.2. Tests Should Not Wait for Real Cron

In integration tests, **disable only the scheduler trigger**, without mocking/replacing the runner or worker:

```java
@SpringBootTest(properties = {
    "jobs.enrollment-expiry.enabled=false"
})
class EnrollmentExpiryJobIT {
    // Call runner.runOnce(...) explicitly with fixed runId/cutoff.
}
```

This tests real transactions, database, and state without depending on whether test execution lands on the 5th minute. It does not prove the cron schedule fires correctly; add a separate scheduler configuration/trigger integration test if that is a goal.

### 6.3. Cron, fixedRate, and fixedDelay Are Not Equivalent

| Mechanism | General Meaning | Risk |
| --- | --- | --- |
| `@Scheduled(cron=...)` | Runs on hour/day schedule, per time zone/config | Missed fire when app down; DST/time zone |
| `fixedDelay` | Wait interval after previous execution finishes | Not an absolute calendar instant |
| `fixedRate` | Aims for even intervals from start points | May bunch/overlap depending on scheduler/executor |
| Spring scheduler per replica | Each instance has its own schedule | N pods may run N times |
| Quartz persistent job store | Persists trigger/job metadata per config | More complex misfire/locking/cluster config |
| Kubernetes CronJob | Controller creates K8s Jobs/Pods on schedule | Job Pods can overlap or be missed per policy |

Spring cron typically uses **six fields** (second, minute, hour, day-of-month, month, day-of-week), unlike five-field cron in some other tools. `zone="UTC"` clarifies schedule interpretation; it does not solve running once across multiple pods.

### 6.4. @Async Can Report Success Too Early

Wrong if status is marked when a new future is merely created:

```java
@Async
public CompletableFuture<Void> processLater() {
    return CompletableFuture.runAsync(this::doBusinessWork);
}

public void tick() {
    markStarted();
    processLater(); // Not awaiting completion.
    markSucceeded(); // May mark before work actually finishes.
}
```

Besides creating an unmanaged executor via `runAsync`, the example highlights that **call completion** differs from task completion.

If choosing async execution, `SUCCEEDED` status must rely on a **completion signal after side effects commit**; exceptions must flow properly through the future/error handler without being ignored. Calling `@Async` internally within the same bean can suffer AOP self-invocation bypass. With `void @Async`, exceptions go to `AsyncUncaughtExceptionHandler` rather than being thrown back to the scheduler caller.

## 7. JobRunStore: Recording Start and Outcome in Separate Transactions

### 7.1. Principles

**JobRunStore** is a separate Spring bean so `@Transactional(REQUIRES_NEW)` methods are invoked through the Spring proxy rather than self-invocation within the same class.

- `start` commits a `RUNNING` row before the worker makes business changes.
- `succeeded` runs after the worker business transaction has committed.
- `markUnsuccessful` records `FAILED` or `UNKNOWN` after error handling, independent of the rolled-back business transaction.
- Each terminal update applies only while the row is still `RUNNING`.
- Any DB error during the terminal update must surface, and a reconciler will detect unfinished runs.

### 7.2. Illustrative Implementation

```java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class JobRunStore {

    private final JdbcTemplate jdbc;

    public JobRunStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void start(
            UUID runId, String jobName,
            String trigger, Instant cutoff) {

        jdbc.update("""
            INSERT INTO job_runs(
                run_id, job_name, trigger_source,
                status, cutoff_time, correlation_id)
            VALUES (?, ?, ?, 'RUNNING', ?, ?)
            """,
            runId, jobName, trigger,
            Timestamp.from(cutoff),
            "job-" + runId);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void succeeded(UUID runId, int processedCount) {
        int updated = jdbc.update("""
            UPDATE job_runs
            SET status = 'SUCCEEDED',
                finished_at = CURRENT_TIMESTAMP,
                processed_count = ?,
                error_code = NULL
            WHERE run_id = ?
              AND status = 'RUNNING'
            """, processedCount, runId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Cannot mark job run as SUCCEEDED");
        }
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markUnsuccessful(
            UUID runId, String status, String errorCode) {

        if (!"FAILED".equals(status)
                && !"UNKNOWN".equals(status)) {
            throw new IllegalArgumentException(
                "Unsupported terminal status");
        }

        // errorCode is a whitelisted code, not a raw exception.
        int updated = jdbc.update("""
            UPDATE job_runs
            SET status = ?,
                finished_at = CURRENT_TIMESTAMP,
                error_code = ?
            WHERE run_id = ?
              AND status = 'RUNNING'
            """,
            status, errorCode, runId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Cannot update job outcome");
        }
    }
}
```

**Why use `REQUIRES_NEW`?** So start/failure audit transactions **do not roll back along with the business transaction**. The example assumes the runner does not wrap the whole flow in an outer transaction; if a caller already has a transaction, `REQUIRES_NEW` suspends it per the appropriate manager/resources.

**Limitations:** This code does not yet handle multiple attempts, heartbeat/lease, run collisions, retention, or multi-tenant authorization. `markUnsuccessful` only accepts allowed statuses, and error codes should be standardized in the application rather than taken directly from public requests.

### 7.3. Why FAILED Status Is Not Always Accurate?

If a controlled business error is thrown **inside the worker transaction before commit**, the worker rolls back and the runner can record `FAILED`.

However, if connectivity drops right as the database commit is occurring, the transaction outcome may be uncertain. If the worker method throws in this scenario, **do not assume the business work did not commit**. Recording `UNKNOWN` and reconciling authoritative data is the safer approach.

### 7.4. Recording Failure Can Also Fail

Suppose the worker rolls back, yet the database remains unavailable so `markUnsuccessful` fails. The job may stay `RUNNING`. Therefore:

- Preserve/surface the original exception while logging/metering the status write failure.
- Use a reconciler to detect overdue `RUNNING` runs rather than assuming instant status accuracy during every outage.
- Do not infinitely retry status updates on the scheduler thread without a deadline.
- Do not turn `SUCCEEDED` into `FAILED` just because a subsequent metric update or HTTP response failed.

## 8. Worker Transaction: Real Business Processing and Deterministic Failpoints

### 8.1. A Worker Processing Overdue Enrollments

Business rules:

- Only `ACTIVE` transitions to `EXPIRED`.
- `expires_at <= cutoff`, with cutoff frozen for the run.
- Already `EXPIRED` rows are not updated again.
- A run with `processed_count = 0` still succeeds if no rows qualify.
- An error after UPDATE yet **before commit** must roll back all worker transaction changes.

### 8.2. Failpoint Interface

```java
public interface JobFailureProbe {
    void afterExpiryUpdate();
}

@Component
class NoopJobFailureProbe implements JobFailureProbe {
    @Override
    public void afterExpiryUpdate() {
        // No-op in production.
    }
}

// Error class guaranteed to be thrown before commit.
public class KnownJobFailure extends RuntimeException {
    public KnownJobFailure(String message) {
        super(message);
    }
}
```

`JobFailureProbe` is a **controllable seam in tests**. It is not a way to simulate every outage; it lets you test specifically "UPDATE ran, yet the worker transaction has not committed".

### 8.3. Real Worker Transaction

```java
import java.sql.Timestamp;
import java.time.Instant;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentExpiryWorker {

    private final JdbcTemplate jdbc;
    private final JobFailureProbe probe;

    public EnrollmentExpiryWorker(
            JdbcTemplate jdbc, JobFailureProbe probe) {
        this.jdbc = jdbc;
        this.probe = probe;
    }

    @Transactional
    public int expireBefore(Instant cutoff) {
        int changed = jdbc.update("""
            UPDATE enrollments
            SET status = 'EXPIRED',
                processed_at = CURRENT_TIMESTAMP
            WHERE status = 'ACTIVE'
              AND expires_at <= ?
            """, Timestamp.from(cutoff));

        // Tests can throw KnownJobFailure here.
        // When an exception occurs before commit,
        // Spring transaction interceptor rolls back.
        probe.afterExpiryUpdate();

        return changed;
    }
}
```

This is an illustrative Spring JDBC implementation. SQL `UPDATE ... WHERE status='ACTIVE'` allows re-running with the same cutoff without artificially inflating processed counts. If the domain requires emitting **one `EnrollmentExpired` event per row**, design a transactional outbox capturing row IDs/versions durably; do not merely UPDATE and publish directly to Kafka.

### 8.4. Do Not Self-Invoke `@Transactional` Methods on the Same Bean

Example self-invocation:

```java
public void run() {
    this.expireBefore(Instant.now()); // Self-invocation.
}

@Transactional
public void expireBefore(Instant cutoff) {
    // ...
}
```

can bypass the Spring AOP proxy in proxy-based transaction mode. Splitting runner and worker into two Spring beans as above ensures invocations go through the bean/proxy properly. With other transaction types or AspectJ weaving, mechanisms may differ; integration tests must prove real transaction commit/rollback, not merely inspect annotations.

## 9. Orchestrator: Record SUCCEEDED Only After Business Commit

### 9.1. Why Separate try/catch by Boundary?

Wrong:

```java
try {
    worker.expireBefore(cutoff);
    runs.succeeded(runId, processed);
} catch (Exception error) {
    runs.markUnsuccessful(runId, "FAILED", "ANY_ERROR");
}
```

If the worker **already committed**, yet `runs.succeeded` fails, the catch block writes `FAILED`, producing a false state. Separate **worker failures** from **terminal status recording failures**.

### 9.2. Illustrative Runner

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;

public record JobRunResult(
        UUID runId, String status, int processedCount) {}

@Service
public class EnrollmentExpiryJobRunner {

    private static final String JOB_NAME = "enrollment-expiry";

    private final JobRunStore runs;
    private final EnrollmentExpiryWorker worker;

    public EnrollmentExpiryJobRunner(
            JobRunStore runs,
            EnrollmentExpiryWorker worker) {
        this.runs = runs;
        this.worker = worker;
    }

    // No @Transactional on runner. Each boundary uses
    // its own Spring bean/transaction.
    public JobRunResult runOnce(
            UUID runId, Instant cutoff, String trigger) {

        runs.start(runId, JOB_NAME, trigger, cutoff);

        final int changed;
        try {
            // Returns after worker @Transactional has committed.
            changed = worker.expireBefore(cutoff);
        } catch (KnownJobFailure knownRollback) {
            // Failpoint/business exception thrown pre-commit:
            // worker transaction rolled back.
            recordSafely(
                runId, "FAILED", "KNOWN_ROLLBACK", knownRollback);
            throw knownRollback;
        } catch (RuntimeException unknownOutcome) {
            // Commit/network outcome may be uncertain:
            // do not default to FAILED.
            recordSafely(
                runId, "UNKNOWN", "PROCESSING_UNKNOWN", unknownOutcome);
            throw unknownOutcome;
        }

        // Executed only after business work committed.
        // If this terminal update fails, DO NOT record FAILED.
        // Reconciler must find stale RUNNING runs.
        runs.succeeded(runId, changed);

        return new JobRunResult(
                runId, "SUCCEEDED", changed);
    }

    private void recordSafely(
            UUID runId, String state, String errorCode,
            RuntimeException original) {
        try {
            runs.markUnsuccessful(runId, state, errorCode);
        } catch (RuntimeException auditFailure) {
            original.addSuppressed(auditFailure);
            // Production needs separate logger/metric alert,
            // avoiding sensitive data exposure in logs.
        }
    }
}
```

**Core principles:**

- `runs.start` runs before the worker and commits independently.
- The worker mutates enrollments inside its own transaction.
- Once the worker returns cleanly through the proxy, the business commit has completed under standard semantics.
- `runs.succeeded` commits a separate terminal status.
- `KnownJobFailure` is a known error thrown **before worker commit**, so `FAILED` can be recorded.
- Other `RuntimeException`s are conservatively classified as `UNKNOWN`; recovery is needed.
- If the terminal status update fails after business commit, the run may remain `RUNNING` and require reconciliation. Do not record a false failure.

**Limitations:** Classifying `KnownJobFailure` is a pedagogical pattern for testable failpoints. Production systems need a concrete error taxonomy (business validation, infrastructure/ambiguous commit, cancellation, timeout) and rollback contracts per exception category. A generic `RuntimeException` does not itself prove the transaction rolled back.

### 9.3. Exceptions Caught Inside the Worker Without Rethrowing

A code path might do:

```java
try {
    callProvider();
} catch (Exception error) {
    log.warn("Provider failed");
}
return processedCount;
```

The runner sees the worker "succeed" and may record `SUCCEEDED`, even though the provider action failed. If the job allows partial success, define a dedicated status/report (`PARTIAL`) with counters and retry policy. Otherwise, exceptions must propagate or be converted into structured results understood by the runner.

Never swallow exceptions merely to keep the scheduler from logging errors.

## 10. Integration Test: JUnit + Spring Boot + PostgreSQL Testcontainers

### 10.1. Prerequisites for a Meaningful Test

This example assumes the project has:

- Spring Boot 3.1+, Java 17+, Spring JDBC, and transaction manager.
- Flyway/Liquibase applying migrations as in Section 5.
- `JobRunStore`, `EnrollmentExpiryWorker`, and `EnrollmentExpiryJobRunner` as real Spring beans.
- Production `JobFailureProbe` and `KnownJobFailure` as above.
- A `Clock` bean if the scheduler needs to run in production.
- PostgreSQL Testcontainers (not H2 replacing PostgreSQL when the target is real transactions/SQL).
- Scheduler disabled in the test class so a real cron run does not interfere with fixtures.

Do not boot a full HTTP server if only the job service/DB boundary is needed; `@SpringBootTest(webEnvironment=NONE)` still creates the Spring TestContext and connects to real PostgreSQL.

### 10.2. Reference Dependencies

With Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

If using a newer Flyway version requiring a separate PostgreSQL module, declare it per the existing BOM/build. This is a reference list, not a requirement to run Gradle while authoring the lesson.

### 10.3. Failpoint Enabled Only in Spring Test Context

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

public class ControllableJobFailureProbe
        implements JobFailureProbe {

    private final AtomicBoolean failNext =
            new AtomicBoolean(false);

    void failNextRun() {
        failNext.set(true);
    }

    void reset() {
        failNext.set(false);
    }

    @Override
    public void afterExpiryUpdate() {
        if (failNext.compareAndSet(true, false)) {
            throw new KnownJobFailure(
                "Injected failure before business commit");
        }
    }
}

@TestConfiguration(proxyBeanMethods = false)
class JobFailureProbeTestConfig {

    @Bean
    @Primary
    ControllableJobFailureProbe testJobFailureProbe() {
        return new ControllableJobFailureProbe();
    }
}
```

The test-only bean has `@Primary` so Spring selects it over the production `NoopJobFailureProbe`. Never place this fault-injection behavior in a production profile. `AtomicBoolean` in this example fits **sequential tests within one context**; with parallel JUnit execution, use a failpoint keyed by `runId`/test key or isolated contexts so tests do not steal each other's failures.

### 10.4. Test Class Covering Three Critical Scenarios

```java
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@Import(JobFailureProbeTestConfig.class)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = "jobs.enrollment-expiry.enabled=false")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentExpiryJobIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired EnrollmentExpiryJobRunner runner;
    @Autowired JdbcTemplate jdbc;
    @Autowired ControllableJobFailureProbe probe;

    // Fixed cutoff, independent of CI wall clock.
    static final Instant CUTOFF =
        Instant.parse("2026-12-12T00:00:00Z");

    private final List<UUID> ownedEnrollmentIds =
        new ArrayList<>();
    private final List<UUID> ownedRunIds =
        new ArrayList<>();

    @BeforeEach
    void resetProbe() {
        probe.reset();
    }

    @AfterEach
    void cleanupOwnedRows() {
        probe.reset();
        // If real schema has outbox/FKs, clean up test-owned
        // rows in proper dependency order.
        for (UUID runId : ownedRunIds) {
            jdbc.update(
                "DELETE FROM job_runs WHERE run_id = ?", runId);
        }
        for (UUID enrollmentId : ownedEnrollmentIds) {
            jdbc.update(
                "DELETE FROM enrollments WHERE id = ?",
                enrollmentId);
        }
    }

    private UUID insertEnrollment(
            String state, Instant expiresAt) {
        UUID id = UUID.randomUUID();
        ownedEnrollmentIds.add(id);

        jdbc.update("""
            INSERT INTO enrollments(
                id, learner_sub, course_id, status, expires_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            id,
            "learner-it-" + id,
            "course-it-" + id,
            state,
            Timestamp.from(expiresAt));
        return id;
    }

    private UUID newRunId() {
        UUID id = UUID.randomUUID();
        ownedRunIds.add(id);
        return id;
    }

    private String enrollmentState(UUID id) {
        return jdbc.queryForObject("""
            SELECT status FROM enrollments WHERE id = ?
            """, String.class, id);
    }

    private Map<String, Object> runRow(UUID runId) {
        return jdbc.queryForMap("""
            SELECT status, started_at, finished_at,
                   processed_count, error_code
            FROM job_runs
            WHERE run_id = ?
            """, runId);
    }

    @Test
    void successRecordsStartAndTerminalAfterBusinessCommit() {
        UUID overdueA = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));
        UUID overdueB = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofMinutes(1)));
        UUID future = insertEnrollment(
            "ACTIVE", CUTOFF.plus(Duration.ofDays(1)));
        UUID alreadyExpired = insertEnrollment(
            "EXPIRED", CUTOFF.minus(Duration.ofDays(2)));
        UUID runId = newRunId();

        JobRunResult result = runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST");

        assertThat(result.status()).isEqualTo("SUCCEEDED");
        assertThat(result.processedCount()).isEqualTo(2);

        Map<String, Object> state = runRow(runId);
        assertThat(state.get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(state.get("started_at")).isNotNull();
        assertThat(state.get("finished_at")).isNotNull();
        assertThat(((Number) state.get("processed_count"))
                    .intValue())
            .isEqualTo(2);
        assertThat(state.get("error_code")).isNull();

        assertThat(enrollmentState(overdueA))
            .isEqualTo("EXPIRED");
        assertThat(enrollmentState(overdueB))
            .isEqualTo("EXPIRED");
        assertThat(enrollmentState(future))
            .isEqualTo("ACTIVE");
        assertThat(enrollmentState(alreadyExpired))
            .isEqualTo("EXPIRED");
    }

    @Test
    void zeroRowsIsSuccessfulNotFailed() {
        UUID future = insertEnrollment(
            "ACTIVE", CUTOFF.plus(Duration.ofDays(1)));
        UUID runId = newRunId();

        JobRunResult result = runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST");

        assertThat(result.status())
            .isEqualTo("SUCCEEDED");
        assertThat(result.processedCount()).isZero();
        assertThat(runRow(runId).get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(enrollmentState(future))
            .isEqualTo("ACTIVE");
    }

    @Test
    void failureBeforeCommitRollsBackWorkButPersistsFailedRun() {
        UUID overdue = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));
        UUID runId = newRunId();

        // Fail only one invocation inside worker transaction.
        probe.failNextRun();

        assertThatThrownBy(() -> runner.runOnce(
            runId, CUTOFF, "MANUAL_TEST"))
            .isInstanceOf(KnownJobFailure.class);

        // Business transaction rolled back.
        assertThat(enrollmentState(overdue))
            .isEqualTo("ACTIVE");

        // JobRunStore recorded status in a separate transaction.
        Map<String, Object> state = runRow(runId);
        assertThat(state.get("status"))
            .isEqualTo("FAILED");
        assertThat(state.get("started_at")).isNotNull();
        assertThat(state.get("finished_at")).isNotNull();
        assertThat(state.get("error_code"))
            .isEqualTo("KNOWN_ROLLBACK");
        assertThat(((Number) state.get("processed_count"))
                    .intValue())
            .isZero();
    }

    @Test
    void secondRunDoesNotCountExpiredRowsAgain() {
        UUID overdue = insertEnrollment(
            "ACTIVE", CUTOFF.minus(Duration.ofDays(1)));

        UUID firstRun = newRunId();
        UUID secondRun = newRunId();

        JobRunResult first = runner.runOnce(
            firstRun, CUTOFF, "MANUAL_TEST");
        JobRunResult second = runner.runOnce(
            secondRun, CUTOFF, "MANUAL_TEST");

        assertThat(first.processedCount()).isEqualTo(1);
        assertThat(second.processedCount()).isZero();
        assertThat(second.status()).isEqualTo("SUCCEEDED");
        assertThat(enrollmentState(overdue))
            .isEqualTo("EXPIRED");
        assertThat(runRow(firstRun).get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(runRow(secondRun).get("status"))
            .isEqualTo("SUCCEEDED");
    }
}
```

### 10.5. Why Is This an Integration Test?

- Real PostgreSQL runs in Testcontainers; `JdbcTemplate` is not mocked.
- Worker `@Transactional` and `JobRunStore`'s `REQUIRES_NEW` run through real Spring proxies.
- Errors are thrown **after SQL UPDATE yet before transaction commit** to test rollback deterministically.
- Assertions query the database **after the runner finishes/throws**, not just comparing in-memory objects.
- Success requires both business state and the `job_runs` terminal record.
- Failure requires business rollback while the `FAILED` status **still persists**.
- 0 items to process is also a successful outcome.
- The second run proves the UPDATE rule does not duplicate already applied changes.

**What is not yet proven:** real cron firing on schedule, multiple pods running together, crash between business commit and status update, Kafka/outbox publishing, or external providers. Those have dedicated tests in the following sections.

### 10.6. Transactions and Test Cleanup

The test method does **not** carry `@Transactional`. Fixture data is JDBC-committed before invocation, and the runner commits/rolls back via its own transactions. Adding `@Transactional` to the JUnit method can leave fixtures uncommitted in the test thread or make `REQUIRES_NEW`/worker behavior hard to reason about.

In the code, test cleanup deletes rows belonging strictly to the generated run/enrollment IDs. If the application has outbox/projections with FKs, delete test-owned rows in dependency order or use an isolated schema/namespace. Never `TRUNCATE CASCADE` a database shared across CI runners.

`@DirtiesContext(AFTER_CLASS)` mitigates the risk of a cached Spring context keeping a `DataSource` pointing to a stopped Testcontainers instance, trading off startup time.

## 11. Observing Real RUNNING State While a Job Is Processing

### 11.1. Post-Completion Tests Do Not Prove Intermediate State

Section 10 tests query after the runner completes, confirming start/end timestamps in the DB. Yet to prove **`RUNNING` is visible while the business worker has not committed**, you need to control a boundary between the two steps.

### 11.2. Using Barriers Instead of Sleep

A test-only `BlockingJobProbe` can:

1. Use `CountDownLatch entered` to signal the worker reached the failpoint after UPDATE.
2. Use `CountDownLatch release` to hold the worker transaction uncommitted.
3. Run `runner.runOnce` on a separate executor.
4. Await `entered.await(timeout)` successfully.
5. Query `job_runs` on another connection; must observe `RUNNING`/start time.
6. Query `enrollments` on another connection under proper isolation; must not see uncommitted updates.
7. Release the latch, await future completion; query `SUCCEEDED` and expired enrollment.

```java
// Test method sketch; requires dedicated ExecutorService/probe.
Future<JobRunResult> future = executor.submit(() ->
    runner.runOnce(runId, CUTOFF, "MANUAL_TEST"));

assertThat(probe.awaitEntered(Duration.ofSeconds(5)))
    .isTrue();

// JobRunStore.start committed before worker so it is visible.
assertThat(runRow(runId).get("status"))
    .isEqualTo("RUNNING");

// Ensure release in finally so CI does not hang.
probe.release();
JobRunResult result = future.get(10, TimeUnit.SECONDS);
assertThat(result.status()).isEqualTo("SUCCEEDED");
```

**Do not use `Thread.sleep(1000)`** to guess that the worker reached the observation point. Barriers/latches with deadlines provide exact evidence.

### 11.3. Connection Pool Note

The test holds one worker transaction open while querying the DB from the test thread, so the pool must have **enough connections**. A test running with pool size 1 can deadlock/time out even when application logic is sound. That is a fixture/environment setup issue, not evidence of a broken feature.

### 11.4. Long-Running Jobs and Heartbeat

For jobs running for hours, a `RUNNING` record with an old `started_at` is insufficient to tell whether it is still working or dead. You can add:

```sql
ALTER TABLE job_runs
    ADD COLUMN heartbeat_at TIMESTAMPTZ,
    ADD COLUMN leased_until TIMESTAMPTZ,
    ADD COLUMN worker_id VARCHAR(120);
```

A worker can update the heartbeat in a short separate transaction per policy. A reconciler checks overdue leases/heartbeats to mark `UNKNOWN` and decide recovery. **A fresh heartbeat does not prove effects committed**, and **a stale heartbeat does not always prove the job failed**; the worker may be paused due to GC, process freeze, or network partition.

## 12. Four Critical Failure Windows and How to Test Them

### 12.1. Before Start Record Commit

Failure injection: PostgreSQL rejects INSERT into `job_runs` or connection is unavailable.

Expectations:

- The worker **must not be called** if the runner designs `runs.start` as a mandatory gate.
- No `RUNNING` row exists if the start insert rolled back.
- Scheduler logs/meters `"unable to start"` with job name/error category.
- The system alerts if this repeats and expected triggers are missed.

You cannot expect DB queries to reflect the error if the DB itself is unavailable; secondary observability channels (logs/metrics/alerts) are needed.

### 12.2. After Start, Before Business Commit

This is the failpoint case in Section 10:

- `RUNNING` committed.
- Worker UPDATE ran yet has not committed.
- `KnownJobFailure` causes rollback.
- `JobRunStore.markUnsuccessful` writes `FAILED` in `REQUIRES_NEW`.
- No business effect remains.

If the worker called an HTTP provider **before** the error, DB rollback does not undo the external request. Dedicated idempotency/reconciliation/saga is required; do not let tests claim "all side effects rolled back".

### 12.3. After Business Commit, Before SUCCEEDED

Inject a test-only error right before `runs.succeeded` or cause the terminal status DB update to fail. Distinguish:

- Business rows may already be updated and committed.
- Job status may remain `RUNNING`.
- Runner may throw, yet **must not** attach a false business rollback.
- Recovery reconciles data/operation IDs to determine `SUCCEEDED`/`UNKNOWN`.
- Retries must be idempotent to avoid duplicates.

This is why a bare `job_runs` table alone does not guarantee exactly-once business effects.

### 12.4. After SUCCEEDED, Before Downstream Effects

If the worker writes to an outbox:

```text
Worker transaction:
  UPDATE enrollment -> EXPIRED
  INSERT outbox EnrollmentExpired
  COMMIT

JobRunStore:
  status SUCCEEDED
  COMMIT

Outbox relay:
  publish Kafka (may still be pending)

Consumer:
  update entitlement/read model (may still be pending)
```

`SUCCEEDED` here only means **the worker DB transaction and job status committed**. It does **not** mean Kafka published or the consumer finished processing. If business success requires downstream completion, define a separate workflow end state and test with real Kafka/consumers.

## 13. Job Failures Across External HTTP/Kafka Dependencies

Many jobs send emails, call payment providers, or export reports to object storage. These operations do not participate in the PostgreSQL transaction unless explicitly coordinated.

### 13.1. Provider Timeout Does Not Mean Unprocessed

For example, a job calls a notification system:

```text
Job -> Notification API: POST send-email
Provider sends email successfully
Response is lost
Job receives read timeout
```

Retrying with a new key can send the email twice. Status may be `UNKNOWN`, not definitely `FAILED`. Preserve the provider idempotency key, store provider references, and reconcile when supported.

### 13.2. Transactional Outbox for Message Side Effects

If the job must emit `EnrollmentExpired`:

- In the same DB transaction, update the enrollment and write an outbox record with a stable `eventId`.
- Relay publishes to Kafka after commit.
- Retries can redeliver the same logical event, so consumers use inbox/idempotency.
- Job `SUCCEEDED` reflects DB work; measure outbox backlog/Kafka consumer lag as separate observability.
- If Kafka publishing fails, the event remains pending in the outbox rather than deleting business state.

### 13.3. Partially Completed Tasks

A job processing 1,000 enrollments in batches might commit 600 rows and then fail. This **differs** from the single atomic SQL UPDATE example.

When designing partial commits, provide:

- Per-item/per-batch checkpoints and `processed`/`succeeded`/`failed` counters.
- Job state `PARTIAL` or `FAILED` with defined progress metadata.
- Retry only unfinished work, idempotent for already-committed portions.
- Never record `processed_count=1000` just for scanning 1,000 rows.
- Never show `SUCCEEDED` simply because the scheduler method threw no exception while swallowing item errors internally.

## 14. Retry, Idempotency, and Multiple Schedulers

### 14.1. RunId and Retry Identity

Two valid models exist, but the choice must be declared:

**Model A — each retry is a new run:**

```text
runId=R1 status=FAILED
runId=R2 status=SUCCEEDED
business operation key=K (unchanged)
```

**Model B — one run has multiple attempts:**

```text
runId=R1
attempt 1 FAILED_RETRYABLE
attempt 2 SUCCEEDED
final run status=SUCCEEDED
```

With Model B, a dedicated `job_attempts` table or state/counters sufficient to describe each attempt are needed. Do not overwrite the first attempt's history and pretend it never failed.

### 14.2. Multiple Spring Boot Pods with @Scheduled

If three pods all run `@Scheduled(cron=...)`, each pod can invoke the runner independently. `@Scheduled` **does not provide cluster-wide singleton execution**.

Options:

- Distributed lock with safe lease/timeout (e.g., tested library and suitable backend).
- Job table/claim via row locks, `FOR UPDATE SKIP LOCKED`, and ownership tokens.
- Quartz JDBC clustered scheduler where appropriate.
- Kubernetes CronJob concurrency policy (when running under K8s).
- Design business operations to be **idempotent** even if overlap occurs.

Locks reduce duplicate runs under normal conditions; network partitions, lease expiry, or GC pauses can still leave two workers believing they hold the lock. Side effects still need idempotency/version guards.

### 14.3. Claim and Lease Do Not Replace Completion State

```text
TRIGGERED
  -> CLUSTER LOCK ACQUIRED
  -> RUNNING
  -> BUSINESS COMMITTED
  -> SUCCEEDED
  -> RELEASE LOCK
```

If lock acquisition fails, per contract record `SKIPPED`/metric `lock_miss`, not `FAILED`. If a pod dies after business commit before release, the lease expires and another run may execute. Tests should verify business idempotency.

### 14.4. Idempotent SQL Is Insufficient for All Side Effects

`UPDATE enrollments SET status='EXPIRED' WHERE status='ACTIVE'` reduces duplicate updates, yet if the system publishes Kafka messages **on every scan** without an outbox/unique event key, it can still double-emit. Enforce business-effect idempotency per resource: database unique constraints, outbox event IDs, Kafka consumer inboxes, or provider idempotency.

## 15. Metrics, Logs, and Traces: Three Complementary Observability Layers

### 15.1. Recommended Metrics

| Metric/Measurement | Meaning | Appropriate Labels |
| --- | --- | --- |
| `jobs.runs.started` counter | Number of runs started per definition | `job_name`, `trigger_source` |
| `jobs.runs.completed` counter | Number of runs reaching terminal SUCCEEDED | `job_name`, `outcome=success` |
| `jobs.runs.failed` counter | Number of FAILED runs per taxonomy | `job_name`, `failure_category` |
| `jobs.runs.unknown` counter/gauge | Unknown outcomes | `job_name` |
| `jobs.run.duration` timer | Attempt/run duration per definition | `job_name`, `outcome` |
| `jobs.running` gauge | Currently RUNNING runs | `job_name` |
| `jobs.last_success_age` gauge | Time since last success | `job_name` |
| `jobs.backlog.count` gauge | Overdue enrollments remaining | `job_name` |
| `jobs.backlog.oldest_age` gauge | Age of oldest pending item | `job_name` |
| `jobs.scheduler.missed` counter | Missed triggers per scheduler policy | `job_name`, `reason` |

These names are **illustrative conventions**, not metrics automatically generated by Spring Boot. With Micrometer, ensure counter/gauge/timer types and tag names fit your existing monitoring system.

### 15.2. Never Use runId as a Metric Tag

Wrong:

```text
jobs.run.duration{job="expiry", runId="<UUID>"}
```

Every run creates a new time series, exploding **cardinality** and metric costs. `runId`/`correlationId` belong in **structured logs/traces**, whereas metrics should only use low-cardinality tags such as job name, outcome, error category, or environment.

### 15.3. Illustrative Micrometer Timer

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "unknown";

try {
    JobRunResult result = runner.runOnce(
        runId, cutoff, "MANUAL");
    outcome = "succeeded";

    meterRegistry.counter(
        "jobs.runs.completed",
        "job", "enrollment-expiry").increment();
} catch (KnownJobFailure failure) {
    outcome = "failed";
    meterRegistry.counter(
        "jobs.runs.failed",
        "job", "enrollment-expiry",
        "category", "known_rollback").increment();
    throw failure;
} finally {
    sample.stop(Timer.builder("jobs.run.duration")
        .tag("job", "enrollment-expiry")
        .tag("outcome", outcome)
        .register(meterRegistry));
}
```

This illustrates instrumentation in **a separate wrapper layer**; requires Micrometer dependency, registry, and imports. Do not place the success metric in `finally`, because the method can exit via exception. On unknown infrastructure errors, emit an `unknown` metric/dedicated alert. The timer measures from the start of the wrapper and does not replace committed DB `started_at`/`finished_at`.

### 15.4. Structured Logs

Useful log example without PII:

```text
event=job_started
job=enrollment-expiry
runId=03b71b32-72b3-433f-888d-865fa4729073
trigger=CRON
cutoff=2026-12-12T00:00:00Z
correlationId=job-03b71b32-72b3-433f-888d-865fa4729073

event=job_succeeded
job=enrollment-expiry
runId=03b71b32-72b3-433f-888d-865fa4729073
processedCount=42
durationMs=728

event=job_failed
job=enrollment-expiry
runId=4de4a989-e03b-4d7e-972b-322c8c3b7c24
errorCode=KNOWN_ROLLBACK
durationMs=124
```

Do not log raw authentication headers, access tokens, database credentials, or bulk learner IDs. Trace/log retention and access controls must also comply with policy.

### 15.5. Trace Context in Background Jobs

An `@Scheduled` trigger **is not implicitly inside an HTTP request trace**. The scheduler can start a new root span/trace per run. If triggered by a Kafka event or HTTP request, verified context may be propagated per trust policy.

When using Micrometer Observation/OpenTelemetry:

- Create a span for the job run with low-sensitivity attributes such as job name and `runId` (in traces, not metrics).
- Create child spans for DB, Kafka, and HTTP providers via instrumentation.
- If a relay runs long after the HTTP request, the business correlation ID may stay the same while distributed trace relationships are explicitly designed (e.g., span links).
- Do not blindly copy old `traceparent` or place tokens/PII into baggage.
- Do not assert outbound `traceparent` equals inbound byte-for-byte if instrumentation properly creates child spans.

## 16. Measuring Status Properly When Jobs Use Kafka or Background Queues

### 16.1. Enqueueing a Job Does Not Mean It Started

If an HTTP endpoint accepts a report job request:

```http
POST /reports/jobs HTTP/1.1
Content-Type: application/json

{"reportType":"monthly"}
```

The response may be:

```http
HTTP/1.1 202 Accepted
Location: /reports/jobs/a35d6ee1-4a90-4d90-88b5-f0d43ee7da99

{"runId":"a35d6ee1-4a90-4d90-88b5-f0d43ee7da99","status":"QUEUED"}
```

`202 Accepted` means the request was accepted for processing per contract; it does **not** prove the job started or finished. Clients must poll the status endpoint or receive callbacks per design. Returning `200 OK` also does not automatically mean background workers finished unless stated in the contract.

### 16.2. When a Worker Consumes Messages from Kafka

```text
HTTP -> enqueue Kafka message (QUEUED)
Kafka consumer -> claim job, RUNNING
Worker -> DB/side effects
Worker -> SUCCEEDED/FAILED/UNKNOWN
Consumer -> offset commit per policy
```

If the consumer's DB commit succeeds yet it crashes before Kafka offset commit, the message may be redelivered. Needed:

- Idempotency by business key and job run/attempt identity.
- Durable claim/lease so duplicate work is not initiated infinitely.
- Handling duplicate messages for already-terminal runs per policy.
- Dedicated observation of DLT, retries, and dead-letter conditions.
- Do not treat offset commit as workflow completion proof unless the consumer transaction/workflow supports that conclusion.

### 16.3. Outbox-Based Jobs Still Have Eventual Consistency

In the expiration job:

```text
RUNNING
  -> UPDATE enrollments + INSERT outbox (commit)
  -> SUCCEEDED
  -> relay publishes EnrollmentExpired later
  -> consumer updates entitlement even later
```

When the job status is `SUCCEEDED`, what is confirmed may only be the **internal DB transaction**. If SLOs require downstream entitlements to update within X seconds, monitor consumer lag, outbox age, and dedicated eventual-consistency integration tests.

## 17. Detecting Stuck Jobs and Designing a Reconciler

### 17.1. Prolonged RUNNING Is a Signal, Not a Conclusion

A query can find candidates:

```sql
SELECT run_id, job_name, started_at,
       heartbeat_at, leased_until
FROM job_runs
WHERE status = 'RUNNING'
  AND started_at < CURRENT_TIMESTAMP - INTERVAL '30 minutes';
```

This query assumes the schema added heartbeat/lease from Section 11. It only locates **suspect runs**. The reconciler must not blindly switch all of them to `FAILED` if a worker may still be alive or the business transaction already committed.

### 17.2. Evidence-Based Recovery

For the `enrollment-expiry` job:

1. Identify the stale run and worker lease/heartbeat.
2. Check whether the worker currently holds a valid lease or is processing a batch.
3. Reconcile enrollment states, cutoff, processed counts/checkpoints, and outbox rows if present.
4. Transition the run to `UNKNOWN` if the outcome is unclear.
5. With sufficient evidence, finalize as `SUCCEEDED` or `FAILED`; otherwise schedule an idempotent retry attempt.
6. Record the reconciliation decision and actor/system; never erase old state without a trace.

### 17.3. Do Not Create a New Race in the Reconciler

If the reconciler and worker update `job_runs` concurrently:

- Use `UPDATE ... WHERE status='RUNNING' AND leased_until < now()` or version/CAS per design.
- Check updated row count before claiming ownership of the transition.
- If the worker just completed, the reconciler must not overwrite `SUCCEEDED` with `UNKNOWN`.
- Use fencing tokens/lease generations when multiple workers might hold old locks.
- Reconcile business effects by durable ID, never relying solely on pod name.

## 18. Testing Time and CI Stability

### 18.1. Multiple Independent "Wait Times"

| Parameter | Scope | How to Test |
| --- | --- | --- |
| Cron/fixedDelay | When to trigger | Fake clock/scheduler test or verify config separately |
| Business cutoff | Which enrollments are expired | Fixed `Instant` in input |
| Worker transaction timeout | Max DB work duration | Controlled fault/slow query |
| HTTP provider timeout | Waiting on external dependency | Stub with delay/connection fault |
| Lease/heartbeat timeout | Detecting dead workers | Manipulate lease data/controlled `Clock` |
| Retry backoff | Next attempt schedule | Fake `Clock`, test state |
| JUnit/Awaitility deadline | Test observation limit | Bounded polling by `runId` |
| Kafka eventual consistency | When message/consumer converge | Poll broker/DB with correlation ID |

Do not tweak Kafka timeouts to "fix" a test where "the job hasn't hit cron time yet", nor put `Thread.sleep(60_000)` to test business cutoffs.

### 18.2. Awaitility for Async States

When a job genuinely runs asynchronously:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Map<String, Object> row = jdbc.queryForMap("""
            SELECT status, finished_at
            FROM job_runs WHERE run_id = ?
            """, runId);

        assertThat(row.get("status"))
            .isEqualTo("SUCCEEDED");
        assertThat(row.get("finished_at")).isNotNull();
    });
```

Use a dedicated `runId` and query the authoritative DB. Do not poll log strings as the sole source; logs can experience buffering, sampling, or sink delays.

With async Kafka/outbox, await **the exact target state** (Kafka record, consumer projection) in the corresponding test; do not use job status `SUCCEEDED` as a proxy for everything downstream.

### 18.3. Negative "No Side Effect" Tests Need Boundaries

A database query right after throwing can confirm transaction rollback if all DB writes live inside that transaction and the method exited. Yet with still-running background workers or async relays, "no effect seen after 100ms" does not prove it will never appear.

Control scheduler/worker lifecycles, await completion/rollback, use transaction assertions, and only then draw conclusions within the test's scope.

### 18.4. Isolation and Cleanup

- Each run uses a `UUID runId`, and each fixture uses synthetic enrollment IDs and learner subjects.
- Disable cron in the integration test class and call the runner actively.
- To test the real scheduler, run it in a separate context/namespace so it does not interfere with other tests.
- Database migrations create the schema; do not assume tables pre-exist.
- `@ServiceConnection`/`@DynamicPropertySource` registers container-provided endpoints/credentials; never hardcode ports.
- Clean up rows by test-owned IDs respecting FKs; never `TRUNCATE` a shared DB.
- With Kafka, isolate topics/groups/event IDs; never delete another runner's topics.
- With class-level static `@Container`, manage Spring context caching/lifecycle properly.
- If running in parallel, never share a mutable `AtomicBoolean` failpoint across test threads; use per-run keyed controls.
- Tests must have finite timeouts and emit diagnostic error categories.

## 19. Diagnostic Table for Common Failures

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| No `job_runs` row despite cron declared | Scheduler disabled, missing `@EnableScheduling`, trigger never fired, or start DB error | Config, time zone, scheduler logs, start-failure metrics |
| `RUNNING` exists yet never finishes | Worker crash, deadlock, status update failed, or lost lease | Heartbeat/lease, DB transactions, error metrics |
| Job `SUCCEEDED` yet enrollment stays `ACTIVE` | Worker used wrong cutoff/WHERE or marked success too early | Fixed-cutoff fixture, query DB post-commit |
| Job `FAILED` yet enrollment already `EXPIRED` | Terminal status error post-commit misclassified | Separate worker vs. status-update try/catch |
| Business rollback wiped out `FAILED` audit | `job_runs` written in same transaction | `@Transactional(REQUIRES_NEW)` in separate bean |
| Flaky test failures | Waiting on cron/fixedDelay via sleep, shared fixtures | Manual trigger, `Clock`, UUIDs, Awaitility |
| 0 rows reported as `FAILED` | Conflated no-op with error | Success contract for `processed_count=0` |
| `@Transactional` test misses start row | Test thread holds uncommitted tx/fixtures | Remove `@Transactional` on JUnit, clarify tx boundaries |
| Two pods process same batch | Every pod has `@Scheduled`, no cluster coordination | Lock/claim metrics, idempotency |
| Retrying job sends email twice | Missing provider idempotency key | Stub/provider reconciliation test |
| DB committed yet `job_runs` stays `RUNNING` | Crash before terminal update | Reconciler `RUNNING->UNKNOWN` |
| `@Async` method fails yet caller reports success | Future not awaited, exception handler ignored | Completion signal/error handling test |
| Consumer received message yet report un-updated | Async outbox/Kafka, consumer lag | Poll downstream projection with deadline |
| Alerts miss failing job | Error swallowed/logged then returned | Failure-injection test, failure counters |
| Metrics monitoring overloaded | Tags include `runId`/learner ID | Low-cardinality tags |
| Status endpoint leaks stack traces/PII | Raw exceptions stored in `job_runs` | Safe error codes, redacted logs |
| `RUNNING` heartbeat stays fresh yet task stalls | Heartbeat thread alive while business stuck | Progress checkpoints, duration SLAs, lease/fencing |
| Successful job flipped to `FAILED` | Reconciler race/stale worker | Conditional UPDATE/CAS/versioning |

## 20. Hands-On Exercise: Learning Progress Snapshot Export Job

**Context:** The system has a periodic `LearnerProgressSnapshotJob` aggregating learner progress from PostgreSQL, writing snapshots and an `ProgressSnapshotReady` outbox event for the Reporting Service. Snapshots are processed in batches and may fail mid-run.

### 20.1. Exercise Contract

- `job_name=learner-progress-snapshot`.
- Each run has UUID `runId`, `cutoff_time`, `trigger_source`, `correlationId`.
- On start: record `RUNNING` with `started_at`.
- On success: business snapshot + outbox commit, then record `SUCCEEDED` and `finished_at`.
- On pre-commit error: snapshot/outbox roll back, record `FAILED` with standardized error code.
- On commit-time timeout or post-commit crash before final status: mark/recover `UNKNOWN` based on evidence; never falsely report rollback.
- When no learners qualify: `SUCCEEDED` with `processed_count=0`.
- When Kafka relay runs after commit: job `SUCCEEDED` does **not** mean Reporting Service received the event.
- On retry: no duplicate snapshots for the same business key/cutoff and no new logical outbox events outside policy.
- With multiple workers: use claim/lease/fencing or business operation idempotency.

### 20.2. Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| J01 | 1 valid batch | `RUNNING` observed; post-commit `SUCCEEDED`, accurate count |
| J02 | No qualifying data | `SUCCEEDED`, count 0, no false failure |
| J03 | Failpoint after snapshot INSERT pre-commit | Snapshot + outbox roll back, run `FAILED` |
| J04 | Crash after worker commit before mark success | Effect exists; run `RUNNING`/`UNKNOWN`; reconciler does not blindly mark `FAILED` |
| J05 | Unable to write start audit | Worker does not run; start-failure metric |
| J06 | DB out of connections during terminal update | Does not record false `FAILED`; alert/recovery |
| J07 | Async future fails | Does not report `SUCCEEDED` before future completion |
| J08 | Two concurrent triggers | Lock/claim and idempotency, no double count |
| J09 | Run retry after known failure | Accurate checkpoint/idempotent restart |
| J10 | Outbox relay has not run yet | Snapshot committed, outbox pending, job `SUCCEEDED` per contract |
| J11 | Relay publishes duplicate event | Consumer inbox creates only one downstream effect |
| J12 | Reporting consumer slow | Job `SUCCEEDED` while downstream lag observed separately |
| J13 | Provider storage times out after upload | `UNKNOWN`/reconcile or stable idempotency key |
| J14 | Cron disabled in test | Manual runner still works |
| J15 | Reconciler races with worker success | Terminal state not overwritten |
| J16 | Kafka DLT retry fails unrecoverably | Job/error metrics distinguished from consumer failure |

### 20.3. Implementation Steps

1. Write migrations for `job_runs`, `progress_snapshots`, and `outbox_events`.
2. Separate `Scheduler`, `Runner`, `Worker`, `JobRunStore`, and `OutboxRelay` into clear beans/boundaries.
3. Use `@Scheduled` for production triggers while disabling triggers in JUnit integration classes.
4. Use PostgreSQL Testcontainers and synthetic learner fixtures.
5. Generate dedicated `runId`/`cutoff`, invoke runner actively, observe `RUNNING` via barrier and `SUCCEEDED` post-commit.
6. Inject an error mid-business-transaction; verify rows roll back yet `FAILED` audit persists.
7. Inject an error post-business-commit; prove no false `FAILED` conclusion and verify `UNKNOWN`/reconciliation.
8. Add metric counters/timers/gauges and non-sensitive logs keyed by `runId`/`correlationId`.
9. Add Kafka Testcontainers when proving real outbox relay and consumer.
10. Verify duplicate events, consumer inbox/idempotency, and downstream projections on retry.
11. Practice concurrent triggers with lease/fencing and idempotency keys.
12. Create a CI checklist covering isolation, deadlines, cleanup, and failure categories.

### 20.4. Solution Sketch

```text
scheduler tick
  -> capture runId, cutoff, triggerSource, correlationId
  -> jobRuns.start() REQUIRES_NEW COMMIT
       status = RUNNING
  -> worker.process(cutoff) @Transactional
       write progress snapshots + outbox
       COMMIT or ROLLBACK
  -> if committed:
       jobRuns.succeeded() REQUIRES_NEW COMMIT
  -> if known rollback:
       jobRuns.failed() REQUIRES_NEW COMMIT
  -> if ambiguous:
       jobRuns.unknown() if possible
       reconcile by snapshot/outbox business key
  -> publish metrics/logs
  -> outbox relay (asynchronously, separate)
       Kafka ack -> mark published
  -> consumer (asynchronously, separate)
       inbox/idempotent projection + commit
```

### 20.5. Self-Assessment Questions

1. **Does `@Scheduled` being invoked mean the run started durably?** No; the start record could fail or the scheduler could skip due to a lock.
2. **Why should the start audit commit separately?** So `RUNNING`/`FAILED` history is not lost when the business transaction rolls back.
3. **Why should `SUCCEEDED` only be recorded after business commit?** To avoid reporting success for uncommitted or rolled-back data.
4. **If the worker committed yet the terminal status update failed, can we record `FAILED`?** No; the business outcome may have succeeded, requiring `UNKNOWN`/reconciliation.
5. **Is `processed_count` 0 necessarily a failure?** No; if no data qualifies, it is a valid success.
6. **Do `@WithMockUser` or Mockito worker mocks prove DB rollback?** No; real transaction/DB integration is required.
7. **Why not wait for cron with `Thread.sleep`?** It creates flaky tests; invoke the runner actively and test the scheduler separately.
8. **How can `@Async` make a job falsely succeed?** The caller returns before the future completes or throws.
9. **Are two Spring Boot pods both having `@Scheduled` guaranteed one cluster-wide run?** No; coordination/idempotency is required.
10. **Is `RUNNING` over 30 minutes definitely `FAILED`?** No; the worker might still be running or already committed without writing the terminal status.
11. **Does job `SUCCEEDED` mean the Kafka consumer finished updating?** No when outbox/consumers run asynchronously.
12. **Why should metrics not attach `runId` to tags?** Very high cardinality consumes memory/cost and degrades monitoring effectiveness.
13. **Where is Kafka Testcontainers needed?** When scope includes broker publishing, consumer offsets, redelivery, or downstream effects.
14. **If a provider times out after a request, can we retry with a new key?** Unsafe if the provider may have processed it; idempotency/reconciliation is required.
15. **Is a negative test asserting `FAILED` status sufficient?** No; business rollback/side effects must be verified at the boundaries.
16. **Why is a reconciler needed for `UNKNOWN`?** Crashes/timeouts can leave actual effects out of sync with audit status.
17. **Why is `last_success_age` needed?** A job might never run, leaving zero `FAILED` records; alerting on the last success is more useful.
18. **Why doesn't a job run ID replace a business idempotency key?** An operation may retry across multiple runs/attempts while remaining one logical business intent.

## 21. Checklist Before Placing Job-Observability Integration Tests in CI

- [ ] I distinguish trigger, run, attempt, business operation, and side effect.
- [ ] `RUNNING` is durably persisted with `runId` and `started_at` before the worker per contract.
- [ ] Scheduler trigger and job start are measured separately; missed crons have independent monitoring.
- [ ] `SUCCEEDED` is recorded only after business transaction commit per the published boundary.
- [ ] `FAILED` is used only with evidence of processing failure/rollback per taxonomy.
- [ ] `UNKNOWN` is handled when transaction commit outcomes or terminal statuses are uncertain.
- [ ] Job status is not treated as proof that Kafka consumers or external HTTP providers finished out-of-scope work.
- [ ] `processed_count=0` counts as success when no data qualifies.
- [ ] `@Transactional` sits on a Spring bean/method invoked via real proxy; no accidental self-invocation.
- [ ] Start/failure audits use separate transactions when needing to survive business rollback.
- [ ] Failure statuses/metrics never swallow original exceptions or leak raw secrets.
- [ ] Integration tests use PostgreSQL Testcontainers and real migrations, never mocking `JdbcTemplate`.
- [ ] Schedulers are disabled in worker tests; manual invocation uses deterministic `runId`/cutoff.
- [ ] Tests cover start record, post-commit success, rollback + `FAILED` audit, no-op, and idempotent repeats.
- [ ] Tests verify `RUNNING` while the worker is active using latches/barriers with deadlines if needed.
- [ ] Failure injection exists post-worker-commit and pre-mark-success to guard `UNKNOWN` logic.
- [ ] Reconcilers never blindly flip stale runs to `FAILED` without evidence.
- [ ] CAS/version/lease/fencing prevents reconcilers from overwriting terminal success.
- [ ] Under multiple pods, scheduling/lock/claim strategies are tested; `@Scheduled` is never assumed cluster-wide.
- [ ] Retry attempts and logical business idempotency keys are modeled separately.
- [ ] Async job completion is genuinely awaited/observed; exceptions are never swallowed.
- [ ] Metrics cover counters, timers, and gauges/backlogs with low-cardinality tags.
- [ ] Logs/traces carry `runId`/`correlationId` without tokens, learner PII, or sensitive raw exceptions.
- [ ] Clock, cron timezone, lease, timeout, backoff, and Awaitility deadlines are distinguished.
- [ ] Polling queries authoritative state by run ID rather than relying on log flushes or fixed `Thread.sleep`.
- [ ] DB fixtures use isolated synthetic IDs, commit prior to the worker, and clean up only test-owned data.
- [ ] Shared resources are never `TRUNCATE`d/dropped across CI runners.
- [ ] If the job uses outbox/Kafka, dedicated tests cover Kafka Testcontainers, event IDs, consumer idempotency, and downstream lag.
- [ ] If calling external providers, ambiguous timeouts include idempotency/reconciliation and sandbox contracts.
- [ ] Spring context caching/Testcontainers lifecycle, dynamic ports, and startup readiness are configured properly.
- [ ] Conclusions explicitly state the verified scope across scheduler triggers, DB job state, worker transactions, Kafka, and external effects.

## Key Takeaways

Proper job observability means tracking **every durable boundary**: scheduler triggers, start record committed, worker processes and commits, terminal status persisted, and asynchronous side effects continuing to converge. `RUNNING` does not guarantee a live job, `FAILED` does not always mean all side effects rolled back, and `SUCCEEDED` does not automatically prove Kafka consumers or external providers finished. Use **`JobRunStore` with separate transactions, real `@Transactional` workers, `UNKNOWN` status when outcomes are ambiguous, JUnit + PostgreSQL Testcontainers, failpoints, latches, and bounded polling**. Combine low-cardinality metrics, structured logs, correlation IDs, idempotent retries, and reconcilers so the test suite reliably reflects real job health in CI.
