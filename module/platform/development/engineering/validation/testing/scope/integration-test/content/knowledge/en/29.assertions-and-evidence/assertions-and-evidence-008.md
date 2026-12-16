# Assertion Messages That Clearly State What Was Awaited and Observed

> **Chapter:** Assertions and Evidence  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable, diagnosable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Write assertion messages stating **subject**, **condition to reach**, **actual observed value**, **observation source**, and **wait duration** instead of context-free `expected/actual` output.
2. Distinguish **assertions on immediate values**, **assertions on states that must be reached within a deadline**, and **assertions on states that must remain stable**.
3. Use AssertJ `as(...)`, `withFailMessage(...)`, JUnit `assertAll(...)`, and Awaitility `alias(...)`/`untilAsserted(...)` in their proper roles.
4. Record the **last observed state** on every poll without hiding real errors or turning a failed business state into a vague "timeout".
5. Report clearly whether observations come from HTTP responses, PostgreSQL rows, outbox events, Kafka consumers, or external HTTP providers without blending boundaries into one oracle.
6. Build a Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers integration test with an async worker controlled by a test gate, testing from HTTP 202 through terminal state.
7. Inject worker failures and verify `FAILED` with safe error codes and zero business effects; craft helpful failure messages when deadlines expire.
8. Write negative assertions on **absence of side effects** with proper scope and timestamps, avoiding equating "not seen after 100 ms" with "never happens".
9. Design diagnostics for Kafka/WireMock, retries/idempotency, concurrency, SQL transactions, and eventual consistency so CI failures are reproducible.
10. Constrain failure reports: use synthetic IDs and never expose credentials, access tokens, secrets, or personal data.

## 1. When an Integration Test Fails, What Must the Message Help Answer?

Suppose an API accepts report generation requests:

```text
POST /report-jobs
    -> HTTP 202 Accepted + jobId
    -> PostgreSQL report_jobs: PENDING
    -> background worker: RUNNING
    -> PostgreSQL report_artifacts: output committed
    -> report_jobs: SUCCEEDED
GET /report-jobs/{jobId}
    -> PENDING | RUNNING | SUCCEEDED | FAILED
```

An asynchronous test might write:

```java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(getStatus(jobId)).isEqualTo("SUCCEEDED"));
```

On failure, some library versions print only `expected: SUCCEEDED, actual: RUNNING`. That is a start, yet a CI investigator also needs to know:

- **Which job?** The test's synthetic `jobId`/`requestId`.
- **Which condition?** Terminal state must be `SUCCEEDED` and artifact committed.
- **How long did it wait?** 10-second deadline; was actual elapsed 10.2 seconds or 1 second?
- **Where was it observed?** `GET /report-jobs/{id}`, PostgreSQL query, or Kafka?
- **What was the last actual value?** `PENDING`, `RUNNING`, `FAILED`, HTTP 503, or empty response body?
- **Were there intermediate states?** PENDING→RUNNING; did it progress or stay stuck?
- **How many polls ran?** Should we inspect a hung service or unready dependency?
- **Terminal business error or merely slow?** `FAILED` + `WORKER_FAILED` differs from `RUNNING` past deadline.
- **What evidence remains unverified?** Job `SUCCEEDED` does not automatically prove a downstream Kafka consumer processed it.

Example of an **actionable** failure message:

```text
Job convergence assertion failed
jobId=7a80105c-5e4b-4cda-9cdb-f3fe971d48a2
source=GET /report-jobs/{jobId}
expected=state SUCCEEDED within 10s
lastObservedHttp=200
lastObservedState=RUNNING
lastObservedErrorCode=<none>
pollAttempts=51
elapsedMs=10124
scope=public job-status API
nextCheck=worker logs by synthetic jobId; DB lock/queue status
```

These values **illustrate** a failure report. Real tests must populate `actual`, attempts, and elapsed from real observations—**never hardcode** them in messages just to look "clear".

## 2. Six Parts of a Good Assertion Message

| Element | Question | Example |
| --- | --- | --- |
| **Subject/identity** | Which resource is being checked? | `jobId=...` or `requestId=...` |
| **Expected condition** | Exactly what must hold? | `state=SUCCEEDED AND artifactCount=1` |
| **Actual observation** | Latest value actually seen? | `state=RUNNING, artifactCount=0` |
| **Source/boundary** | Read from where, with what authority? | `HTTP GET /report-jobs/{id}` |
| **Time/retry context** | How long/many polls waited vs. limit? | `elapsed=10.1s, deadline=10s, polls=51` |
| **Safe diagnostic context** | Any ID/error code/fault marker aiding triage? | `errorCode=DB_TIMEOUT, requestId=...` |

A concise template:

```text
<subject> expected <business condition>
within <deadline> at <source>;
last observed <actual> after <elapsed>/<polls>;
correlation=<synthetic identifier>
```

**Not every assertion needs all six parts.** A synchronous `remaining=0` check needs only resource ID, expected/actual, and DB source. An eventual consistency test usually needs timing and last-observed snapshots to avoid unhelpful "Timed out waiting for condition" errors.

### 2.1. Observed Values Must Be Real Observed Values

Wrong:

```java
assertThat(status)
    .as("Job must be SUCCEEDED; actual should be SUCCEEDED")
    .isEqualTo("SUCCEEDED");
```

The description only repeats the expectation without the `status` read. Better:

```java
assertThat(status)
    .as("jobId=%s, expected state=SUCCEEDED, actual state=%s",
        jobId, status)
    .isEqualTo("SUCCEEDED");
```

AssertJ already prints expected/actual for `isEqualTo`. `as` mainly adds **business identity and source**, without duplicating values when the framework already formats them clearly. Still, across multi-state polling, preserving the final snapshot remains invaluable.

### 2.2. Never Build the Failure Message from a Second Read

Dangerous:

```java
assertThat(readStatus(jobId))
    .as("actual=%s", readStatus(jobId))
    .isEqualTo("SUCCEEDED");
```

Two calls to `readStatus` can return **two different states** if the worker progresses in between. The message may report `actual=SUCCEEDED` even though the assertion compared `RUNNING`, or vice versa.

Right:

```java
String observed = readStatus(jobId);

assertThat(observed)
    .as("jobId=%s, source=job-status API", jobId)
    .isEqualTo("SUCCEEDED");
```

**Take one snapshot and use that exact snapshot to assert, log, and build messages.**

## 3. Distinguishing Three Temporal Assertion Types

| Type | Condition | Technique | Pitfall |
| --- | --- | --- | --- |
| **Now/immediate** | **Current** value must match | Direct AssertJ/JUnit | Reading async state before convergence |
| **Eventually** | Value **must be reached** within deadline | Awaitility `untilAsserted`/`until` | Dropping last actual, vague timeout |
| **Always/continuously** | Value **must hold** over observation window | Awaitility `during`/controlled observation | True once ≠ always true |
| **Never within bounded window** | Effect not seen within defined window | Controlled consumer/worker + window | Does not prove "never" |
| **Terminal transition** | Terminal `SUCCEEDED`/`FAILED`/`CANCELLED` must appear | State-machine-aware polling | Treating `FAILED` like `PENDING` until deadline |
| **Atomicity at commit** | Post-transaction state must be consistent | Post-commit DB query | Confusing flush with commit |

### 3.1. Synchronous Assertion

After a synchronous `POST` whose contract commits the transaction before responding:

```java
assertThat(response.getStatusCode())
    .as("POST /enrollments for requestId=%s", requestId)
    .isEqualTo(HttpStatus.CREATED);

int count = jdbc.queryForObject("""
    SELECT COUNT(*) FROM enrollments
    WHERE request_id = ?
    """, Integer.class, requestId);

assertThat(count)
    .as("committed enrollment rows for requestId=%s",
        requestId)
    .isEqualTo(1);
```

Awaitility is unnecessary for waiting on an already-completed transaction **unless** an async read model/replica is in scope.

### 3.2. Eventually Assertion

After `202 Accepted`, a worker executes on another thread:

```java
await()
    .alias("job " + jobId + " must reach SUCCEEDED")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(150))
    .untilAsserted(() -> {
        JobView observed = getJob(jobId);
        assertThat(observed.state())
            .as("jobId=%s source=GET /report-jobs, actual=%s",
                jobId, observed.state())
            .isEqualTo("SUCCEEDED");
    });
```

`untilAsserted` re-invokes the lambda until assertions pass, per polling settings. Awaitility's deadline is a **test wait deadline**, not proof of production p95 latency or SLO compliance.

### 3.3. State Must Remain Stable

Sometimes the requirement is "for 1 second after becoming terminal, the job must never revert to RUNNING" or "capacity never turns negative within an observation window".

With Awaitility versions supporting `during`:

```java
JobAssertions.awaitState(
    http, jobId, "SUCCEEDED", Duration.ofSeconds(10));

await()
    .alias("jobId=" + jobId + " remains SUCCEEDED")
    .during(Duration.ofSeconds(1))
    .atMost(Duration.ofSeconds(3))
    .pollInterval(Duration.ofMillis(100))
    .until(() ->
        "SUCCEEDED".equals(getJob(jobId).state()));
```

**Limitation:** this checks polled samples over an interval, not a mathematical proof across every instant between polls. For strict DB invariants, constraints/transactions are stronger oracles; `during` tests add monitoring verification.

### 3.4. Async Negative Tests Must Not Overclaim

"No record read in 300 ms" only means **none was observed in that window**. To prove an invalid request cannot emit an event, verify no committed outbox record exists at the source, no pending task exists for the business key, and worker lifecycles have finished. Never write failure messages saying "event never published" when the oracle only polled briefly.

## 4. AssertJ and JUnit: Tools for Clear Messages

### 4.1. AssertJ `as` Describes the Assertion Subject

```java
assertThat(response.getStatusCode())
    .as("requestId=%s: POST /enrollments status", requestId)
    .isEqualTo(HttpStatus.CREATED);

assertThat(body.enrollmentId())
    .as("requestId=%s: enrollment ID in response", requestId)
    .isNotNull();
```

`as` prepends a description before AssertJ's expected/actual output. Use it to state **business meaning**, not repeat "assert equals".

### 4.2. AssertJ `withFailMessage` When Full Formatting Control Is Needed

```java
assertThat(actualCount)
    .withFailMessage(
        "requestId=%s expected 1 committed outbox event, " +
        "actual=%d; source=PostgreSQL outbox_events",
        requestId, actualCount)
    .isEqualTo(1);
```

`withFailMessage` replaces AssertJ's default message for that assertion. When custom formatting isn't required, prefer `as` to preserve natural expected/actual formatting. Avoid vague messages like `"Test failed"`.

### 4.3. JUnit `assertEquals` Message Supplier

```java
assertEquals(
    "SUCCEEDED",
    actualState,
    () -> "jobId=" + jobId +
          " expected SUCCEEDED; actual=" + actualState +
          "; source=job status API");
```

Suppliers defer message construction until failure (for supporting overloads), useful when formatting is costly. Never run another DB/network query inside the supplier: state may change after the assertion and contradict the original `actual`.

### 4.4. `assertAll`: Combining Evidence from the Same Snapshot

```java
JobView view = readJob(jobId);

assertAll(
    "job status snapshot for " + jobId,
    () -> assertEquals("SUCCEEDED", view.state()),
    () -> assertNotNull(view.resultRef()),
    () -> assertNull(view.errorCode()));
```

`assertAll` surfaces multiple issues within **one snapshot**. Never call `readJob` inside each lambda and combine results from different points in time.

### 4.5. `SoftAssertions` Inside Polling

AssertJ `SoftAssertions.assertSoftly` can evaluate multiple fields per poll, provided each poll creates a **fresh soft assertions object** and calls `assertAll()`. Reusing one collector across polls retains errors from an earlier poll even after convergence, failing falsely.

Inside Awaitility, one or a few direct assertions in `untilAsserted` are usually clearer than complex soft-assertion blocks.

### 4.6. "Assertion Messages" Are Not Just the Final Exception

When a test fails:

- **Test name** describes the scenario (e.g., `failsWithObservedStateWhenWorkerNeverCompletes`).
- **Awaitility alias** describes the awaited condition.
- **AssertJ description** names the resource/snapshot.
- **Terminal message** summarizes expected, actual, elapsed, and source.
- **Structured logs/traces** allow investigation by synthetic IDs.
- **CI artifacts** preserve root causes/harness stack traces when needed rather than dropping causes behind "timeout".

## 5. Polling Structure That Preserves the Last Observed Value

### 5.1. Problem: Knowing It Timed Out Without Knowing What Was Seen Last

Code like this runs:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() ->
        "SUCCEEDED".equals(getJob(jobId).state()));
```

Because the expression returns boolean, timeout messages often report only that the condition stayed false. The test records no `RUNNING`, `FAILED`, error code, or HTTP status. Investigators have to rerun or dig through logs.

### 5.2. Solution: An Immutable Observation per Poll

On each poll, capture a snapshot:

```java
record JobObservation(
    int httpStatus,
    String state,
    String resultRef,
    String errorCode) {
}
```

Taken from **one** `GET /report-jobs/{id}`:

```java
ResponseEntity<JobView> response = http.getForEntity(
    "/report-jobs/" + jobId, JobView.class);

JobView body = response.getBody();

JobObservation observed = new JobObservation(
    response.getStatusCode().value(),
    body == null ? "<no-body>" : body.state(),
    body == null ? null : body.resultRef(),
    body == null ? null : body.errorCode());
```

Store the latest snapshot in `AtomicReference<JobObservation>` so timeouts report the exact last seen values, even across multiple polls inside `untilAsserted`.

### 5.3. Do Not Cross Boundaries Silently in Diagnostics

If the test verifies the **public HTTP status API**, each poll calls real HTTP. Never run `GET` and then fetch `actual` from the DB labeled "actual from HTTP", because replication lag, caching, or serialization can make them differ.

When comparing multiple boundaries, label each source explicitly:

```text
publicApi.state=RUNNING
primaryDb.state=SUCCEEDED
observedAt=<timestamp>
interpretation=possible stale read path or cache
```

Two differing values are not automatically a bug: evaluate consistency contracts and observation timing.

### 5.4. Do Not Turn Observability into Side Effects

- Snapshot functions must be **read-only**, never mutating state or triggering retries.
- Never poll a `POST` endpoint to "check status".
- Never call external providers hundreds of times solely to print diagnostics.
- Bound poll intervals; 1 ms polling creates DB contention.
- Never put every UUID into high-cardinality metric labels.
- Never embed tokens/passwords/PII in assertion messages.

## 6. Designing the Practice Example: Job State and Artifacts

### 6.1. Contract

The application supports:

```http
POST /report-jobs HTTP/1.1

HTTP/1.1 202 Accepted
Location: /report-jobs/9d10df48-ab52-4264-8442-862da07364cb
Content-Type: application/json

{"jobId":"9d10df48-ab52-4264-8442-862da07364cb"}
```

Client polling:

```http
GET /report-jobs/9d10df48-ab52-4264-8442-862da07364cb

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"9d10df48-ab52-4264-8442-862da07364cb",
  "state":"RUNNING",
  "resultRef":null,
  "errorCode":null
}
```

State machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    PENDING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Illustrative contract:

- `POST` creates a new `jobId` and durably writes `PENDING` **before** returning 202.
- An async worker transitions `RUNNING` and then `SUCCEEDED` or `FAILED`.
- On `SUCCEEDED`, a `report_artifacts` row exists in PostgreSQL and `resultRef` is populated.
- On `FAILED` before artifact commit, no artifact exists; `errorCode` belongs to a safe set.
- `GET` returns the latest state from the primary database in this example (no replica/cache).
- Tests never assume HTTP 202 means the job is done.
- Tests use a **test-owned gate** to hold the worker in `PENDING` deterministically; production gates do not block.
- For simplicity, the worker runs inside the same JVM on an in-memory task executor. This lesson does not claim durability across process crashes; production needs durable job queues, leases, and recovery.

### 6.2. PostgreSQL Migration

```sql
CREATE TABLE report_jobs (
    job_id      UUID PRIMARY KEY,
    state       VARCHAR(20) NOT NULL
                CHECK (state IN (
                    'PENDING','RUNNING','SUCCEEDED','FAILED')),
    result_ref  VARCHAR(240),
    error_code  VARCHAR(80),
    created_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE report_artifacts (
    job_id      UUID PRIMARY KEY
                REFERENCES report_jobs(job_id),
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP
);
```

Real business requirements may add indexes on `state`/`updated_at` to find stuck jobs; this schema simply illustrates observability and transactions. Run migrations via Flyway/Liquibase in tests rather than assuming manual schemas exist.

### 6.3. DTOs/Contract and Test-Only Interfaces

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

record JobAccepted(UUID jobId) {}

record JobView(
    UUID jobId,
    String state,
    String resultRef,
    String errorCode) {}

interface WorkerGate {
    void beforeWork(UUID jobId);
}

interface WorkerFailureProbe {
    void beforeArtifactWrite(UUID jobId);
}

@Component
class NoopWorkerGate implements WorkerGate {
    @Override
    public void beforeWork(UUID jobId) { }
}

@Component
class NoopWorkerFailureProbe
        implements WorkerFailureProbe {
    @Override
    public void beforeArtifactWrite(UUID jobId) { }
}
```

Classes in the example assume a shared package in a Java 17+ project, adding `@Component`/related imports when split across files. `WorkerGate` and `WorkerFailureProbe` are seams defaulted to no-ops in production and overridden with `@Primary` in tests. They are not public API features.

### 6.4. Bounded Executor Instead of Spawning Unmanaged Threads per Request

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class ReportWorkerConfig {

    @Bean("reportWorkerExecutor")
    ThreadPoolTaskExecutor reportWorkerExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("report-worker-");
        return executor; // Spring initializes and manages lifecycle.
    }
}
```

This is an in-memory demo executor; **if the process stops after `POST` writes `PENDING` and before the thread runs**, the job remains stuck in `PENDING`. Durable jobs require outboxes/durable queues, recovery, and worker leases. Tests here deliberately focus on assertion message quality for observed states **within a live process**.

### 6.5. Service: Separating the `RUNNING` Transaction from the `SUCCEEDED` Transaction

```java
import java.util.UUID;
import java.util.concurrent.Executor;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class ReportJobService {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final Executor executor;
    private final WorkerGate gate;
    private final WorkerFailureProbe probe;

    ReportJobService(
            JdbcTemplate jdbc,
            TransactionTemplate tx,
            @Qualifier("reportWorkerExecutor") Executor executor,
            WorkerGate gate,
            WorkerFailureProbe probe) {
        this.jdbc = jdbc;
        this.tx = tx;
        this.executor = executor;
        this.gate = gate;
        this.probe = probe;
    }

    UUID submit() {
        UUID jobId = UUID.randomUUID();

        // Not inside a test-level/business @Transactional:
        // JDBC autocommit persists PENDING before scheduling task.
        jdbc.update("""
            INSERT INTO report_jobs(job_id, state)
            VALUES (?, 'PENDING')
            """, jobId);

        executor.execute(() -> process(jobId));
        return jobId;
    }

    private void process(UUID jobId) {
        try {
            // Test can block before RUNNING without sleep.
            gate.beforeWork(jobId);

            tx.executeWithoutResult(status ->
                jdbc.update("""
                    UPDATE report_jobs
                    SET state='RUNNING',
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                    """, jobId));

            // Separate transaction for artifact and terminal status.
            tx.executeWithoutResult(status -> {
                probe.beforeArtifactWrite(jobId);

                jdbc.update("""
                    INSERT INTO report_artifacts(job_id, payload)
                    VALUES (?, ?::jsonb)
                    """, jobId, "{\"rows\":1}");

                jdbc.update("""
                    UPDATE report_jobs
                    SET state='SUCCEEDED',
                        result_ref=?,
                        error_code=NULL,
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                    """, "artifact:" + jobId, jobId);
            });
        } catch (RuntimeException failure) {
            // Write failure status in a fresh transaction.
            // Never expose exception messages/stack traces over HTTP.
            tx.executeWithoutResult(status ->
                jdbc.update("""
                    UPDATE report_jobs
                    SET state='FAILED',
                        error_code='WORKER_FAILED',
                        updated_at=CURRENT_TIMESTAMP
                    WHERE job_id=?
                      AND state <> 'SUCCEEDED'
                    """, jobId));
        }
    }

    JobView find(UUID jobId) {
        return jdbc.query("""
            SELECT job_id, state, result_ref, error_code
            FROM report_jobs
            WHERE job_id=?
            """,
            rs -> rs.next()
                ? new JobView(
                    rs.getObject("job_id", UUID.class),
                    rs.getString("state"),
                    rs.getString("result_ref"),
                    rs.getString("error_code"))
                : null,
            jobId);
    }
}
```

Key characteristics:

- `submit` writes `PENDING` via JDBC auto-commit and then enqueues the worker. It assumes no outer transaction; if callers wrap `submit` in `@Transactional`, schedule after commit or via durable outbox to avoid racing uncommitted rows.
- `RUNNING` commits separately so `GET` can observe the intermediate state. Combining `RUNNING` and `SUCCEEDED` in one transaction makes external readers see only `PENDING`→`SUCCEEDED`.
- Artifact insert and `SUCCEEDED` commit or roll back together. If `probe` throws before insert, that transaction rolls back and the error handler marks `FAILED`.
- If an infrastructure error occurs after artifact/`SUCCEEDED` commits before returning, the catch block will not overwrite `SUCCEEDED` due to `WHERE state <> 'SUCCEEDED'`. In production, lost DB commit responses still create `UNKNOWN` requiring reconciliation.
- If the process is killed, catch blocks won't run and rows can remain `RUNNING`; out-of-scope schedulers/reconcilers are needed.
- If the executor rejects the task right after `INSERT PENDING`, the demo does not roll back or mark failed; production must handle rejections/durable recovery.
- Test code does not try to simulate broker/network timing; the focus is whether assertion messages reflect **real observed values**.

### 6.6. Controller: Public Responses

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/report-jobs")
class ReportJobController {

    private final ReportJobService jobs;

    ReportJobController(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @PostMapping
    ResponseEntity<JobAccepted> submit() {
        UUID jobId = jobs.submit();

        return ResponseEntity.accepted()
            .location(URI.create("/report-jobs/" + jobId))
            .body(new JobAccepted(jobId));
    }

    @GetMapping("/{jobId}")
    JobView status(@PathVariable UUID jobId) {
        JobView view = jobs.find(jobId);
        if (view == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Job not found");
        }
        return view;
    }
}
```

Where security, ownership, or tenant scoping is needed, implement and test those boundaries separately. The demo uses only synthetic job IDs with zero PII. The HTTP contract here could return 202 when the worker finishes ultra-fast; tests never assume `PENDING` without a controlled gate.

## 7. Test Gates and Failpoints for Deterministic Observation

### 7.1. Why Use Gates Instead of `Thread.sleep`?

A test waiting 100 ms and asserting `PENDING` flakes on fast machines (worker finished under 100 ms) or slow machines (HTTP hadn't reached the server yet). A gate lets JUnit **know for certain the worker arrived at the checkpoint** and remains paused.

### 7.2. Two-Latch Gate with Deadline

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ControlledWorkerGate implements WorkerGate {

    private volatile CountDownLatch entered =
        new CountDownLatch(1);
    private volatile CountDownLatch release =
        new CountDownLatch(1);

    void reset() {
        entered = new CountDownLatch(1);
        release = new CountDownLatch(1);
    }

    @Override
    public void beforeWork(UUID jobId) {
        CountDownLatch localEntered = entered;
        CountDownLatch localRelease = release;

        localEntered.countDown();

        try {
            if (!localRelease.await(
                    12, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "test gate not released");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "test worker interrupted", ex);
        }
    }

    boolean awaitWorkerEntered(Duration timeout)
            throws InterruptedException {
        return entered.await(
            timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    void releaseWorker() {
        release.countDown();
    }
}
```

The 12-second timeout prevents blocking worker threads forever; it is not a feature SLO. On failure, always call `releaseWorker()` in `finally` so teardown does not hang executor threads. If JUnit runs multiple jobs in parallel within the same context, key the gate by `jobId` or isolate contexts; this default handles sequential tests.

### 7.3. One-Shot Failpoint

```java
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

final class FailNextArtifactWrite
        implements WorkerFailureProbe {

    private final AtomicBoolean next =
        new AtomicBoolean(false);

    void failNext() {
        next.set(true);
    }

    void reset() {
        next.set(false);
    }

    @Override
    public void beforeArtifactWrite(UUID jobId) {
        if (next.compareAndSet(true, false)) {
            throw new IllegalStateException(
                "synthetic artifact failure");
        }
    }
}
```

The failpoint throws **before artifact INSERT** and after `RUNNING` commit. Expected final business state: `FAILED` + error code `WORKER_FAILED`, no artifact. This is an **application failpoint**, never to be confused with PostgreSQL connection resets or Kafka failures.

### 7.4. Override No-Op Hooks in Tests Only

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class ReportFaultTestBeans {

    @Bean
    @Primary
    ControlledWorkerGate controlledWorkerGate() {
        return new ControlledWorkerGate();
    }

    @Bean
    @Primary
    FailNextArtifactWrite failNextArtifactWrite() {
        return new FailNextArtifactWrite();
    }
}
```

Both test beans replace the no-ops via `@Primary`. Ensure the worker test context does not enable extra schedulers from other suites that would hit the same mutable gate or failpoint.

## 8. Building an Awaitility Helper That Preserves Last Observed State

### 8.1. Design Principles

A helper checking that `jobId` reaches `expected` must:

1. Use the **public status API** to read one snapshot per poll.
2. Record HTTP status, job state, `resultRef`, and safe `errorCode` from that snapshot.
3. Update poll count and elapsed time measured with `System.nanoTime()`.
4. Assert expectations inside `untilAsserted`; never return a raw boolean that discards actuals.
5. On hitting **terminal `FAILED`** while awaiting `SUCCEEDED`, fail fast with a terminal failure message instead of waiting 10 seconds to time out.
6. When the deadline expires without reaching `expected`, report expected, last actual, source, elapsed, deadline, polls, and safe IDs.
7. Preserve `ConditionTimeoutException` as the cause of the new error so stack traces retain library details.
8. Never make a second `GET` just to construct the timeout message: the new value might differ from the last asserted actual.

### 8.2. `JobAssertions.awaitState` Helper

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.awaitility.core.ConditionTimeoutException;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

final class JobAssertions {

    private JobAssertions() {}

    private record JobObservation(
            int httpStatus,
            String state,
            String resultRef,
            String errorCode) {

        static JobObservation from(
                ResponseEntity<JobView> response) {
            JobView body = response.getBody();
            return new JobObservation(
                response.getStatusCode().value(),
                body == null ? "<no-body>" : body.state(),
                body == null ? null : body.resultRef(),
                body == null ? null : body.errorCode());
        }
    }

    static JobView awaitState(
            TestRestTemplate http,
            UUID jobId,
            String expectedState,
            Duration deadline) {

        AtomicReference<JobObservation> last =
            new AtomicReference<>(
                new JobObservation(
                    -1, "<not-observed>", null, null));

        AtomicReference<JobView> successfulBody =
            new AtomicReference<>();

        AtomicInteger polls = new AtomicInteger();
        long startedNanos = System.nanoTime();

        try {
            await()
                .alias("jobId=" + jobId +
                       " expectedState=" + expectedState)
                .atMost(deadline)
                .pollInterval(Duration.ofMillis(150))
                .untilAsserted(() -> {
                    ResponseEntity<JobView> response =
                        http.getForEntity(
                            "/report-jobs/" + jobId,
                            JobView.class);

                    JobObservation observed =
                        JobObservation.from(response);

                    last.set(observed);
                    polls.incrementAndGet();

                    assertThat(response.getStatusCode())
                        .as("jobId=%s status GET response; " +
                            "source=GET /report-jobs/{jobId}",
                            jobId)
                        .isEqualTo(HttpStatus.OK);

                    JobView body = response.getBody();

                    assertThat(body)
                        .as("jobId=%s has a JSON status body",
                            jobId)
                        .isNotNull();

                    // FAILED is terminal in this demo.
                    // When expecting SUCCEEDED, do not wastefully poll
                    // until deadline once FAILED is seen.
                    if ("FAILED".equals(body.state())
                            && !"FAILED".equals(expectedState)) {
                        throw new JobTerminalFailure(
                            "jobId=" + jobId +
                            " expected=state " + expectedState +
                            "; actual=FAILED" +
                            "; errorCode=" + body.errorCode() +
                            "; source=GET /report-jobs/{jobId}");
                    }

                    assertThat(body.state())
                        .as("jobId=%s expectedState=%s; " +
                            "actualState=%s; source=GET job status",
                            jobId, expectedState, body.state())
                        .isEqualTo(expectedState);

                    successfulBody.set(body);
                });
        } catch (ConditionTimeoutException timeout) {
            JobObservation observed = last.get();

            long elapsedMs = TimeUnit.NANOSECONDS
                .toMillis(
                    System.nanoTime() - startedNanos);

            throw new AssertionError(
                "Job-state convergence assertion timed out: " +
                "jobId=" + jobId +
                "; source=GET /report-jobs/{jobId}" +
                "; expected=state " + expectedState +
                " within " + deadline +
                "; lastObservedHttp=" + observed.httpStatus() +
                "; lastObservedState=" + observed.state() +
                "; lastObservedResultRef=" +
                    observed.resultRef() +
                "; lastObservedErrorCode=" +
                    observed.errorCode() +
                "; polls=" + polls.get() +
                "; elapsedMs=" + elapsedMs,
                timeout);
        }

        return successfulBody.get();
    }

    private static final class JobTerminalFailure
            extends IllegalStateException {
        JobTerminalFailure(String message) {
            super(message);
        }
    }
}
```

### 8.3. What the Helper Does Right

- `JobObservation` is an immutable snapshot of **one HTTP GET**.
- `last.set(observed)` runs before assertions, so even unsuccessful polls save their actuals for timeout reporting.
- `AtomicReference` handles cross-thread visibility if Awaitility polls on another thread; never rely on mutable locals.
- `AtomicInteger` counts **successful HTTP reads reaching snapshot creation**, not low-level client network retries.
- `System.nanoTime()` measures monotonic elapsed time rather than `Instant.now()`, avoiding system-clock jumps.
- `ConditionTimeoutException` is wrapped preserving its cause; final message includes source, expected, actual, deadline, elapsed, and polls.
- Hitting terminal `FAILED` (when not expecting `FAILED`) throws a meaningful `IllegalStateException` immediately instead of waiting until deadline.
- When tests **expect** `FAILED`, the helper returns the body with `errorCode` for further assertions.
- Never reads the DB secretly inside the helper while labeling it HTTP; the source is transparent.

### 8.4. Limitations and Customizations Needed in Practice

- The helper assumes `JobView.state()` is only `PENDING/RUNNING/SUCCEEDED/FAILED`; if `CANCELLED/TIMED_OUT/UNKNOWN` exist, update terminal logic to match your state machine.
- If the status API returns HTTP 404 briefly right after enqueue due to an eventual read model, define whether early 404s retry or break the contract; currently HTTP != 200 retries until deadline.
- If the status API returns 401/403, treat it as a **fail-fast** security failure rather than retrying until deadline.
- HTTP I/O exceptions from `getForEntity` exit immediately. That preserves signals rather than hiding everything under `ignoreExceptions()`. If policy permits retrying transient 503s, classify explicitly, record last error, and bound retries.
- When a worker is expected to fail and does, the helper returns that terminal state. Still assert `errorCode` and **business side effects** outside the helper.
- Final messages contain safe fields only. If `resultRef` or `errorCode` could embed user inputs/secrets, redact or use normalized codes.
- `JobTerminalFailure` sits **outside** `AssertionError`, so standard Awaitility does not retry it. Avoid broad `ignoreExceptions()` settings if fail-fast behavior matters.
- For multi-stage conditions (e.g., `SUCCEEDED AND artifactCount=1`), pass a dedicated predicate/assertion snapshotting the same observation pass rather than hardcoding status-only checks.

### 8.5. Example Failure Messages Produced by the Helper

If the worker was never released from the gate:

```text
Job-state convergence assertion timed out:
jobId=<synthetic UUID>;
source=GET /report-jobs/{jobId};
expected=state SUCCEEDED within PT0.65S;
lastObservedHttp=200;
lastObservedState=PENDING;
lastObservedResultRef=null;
lastObservedErrorCode=null;
polls=5;
elapsedMs=667
```

`PT0.65S` is Java's `Duration.toString()` format, not a mandatory convention. Poll counts and elapsed times are **actual run measurements**—never assert exact values for them.

If the worker `FAILED` early, terminal message:

```text
jobId=<synthetic UUID>;
expected=state SUCCEEDED;
actual=FAILED;
errorCode=WORKER_FAILED;
source=GET /report-jobs/{jobId}
```

Investigators immediately see the work ended in business failure rather than wasting time reading "Condition timed out".

## 9. JUnit Integration Test with a Controllable Worker

### 9.1. Test Configuration

Example uses Spring Boot 3.1+ (`@ServiceConnection`), JUnit Jupiter, AssertJ, Awaitility, Spring MVC/JDBC, and PostgreSQL Testcontainers. Put section 6's migration into real Flyway/Liquibase. `ReportJobService`, `ReportJobController`, `ReportWorkerConfig`, `ReportFaultTestBeans`, and `JobAssertions` share the same package.

### 9.2. Test Class: HTTP 202, Controlled `PENDING`, and `SUCCEEDED`

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ReportFaultTestBeans.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ReportJobAssertionEvidenceIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ControlledWorkerGate gate;
    @Autowired FailNextArtifactWrite failureProbe;

    private final List<UUID> ownedJobIds =
        new CopyOnWriteArrayList<>();

    @BeforeEach
    void resetTestSeams() {
        gate.reset();
        failureProbe.reset();
    }

    private UUID startJobViaHttp() {
        ResponseEntity<JobAccepted> response =
            http.postForEntity(
                "/report-jobs",
                null,
                JobAccepted.class);

        assertThat(response.getStatusCode())
            .as("POST /report-jobs must acknowledge submission")
            .isEqualTo(HttpStatus.ACCEPTED);

        assertThat(response.getBody())
            .as("POST /report-jobs response body")
            .isNotNull();

        UUID jobId = response.getBody().jobId();
        ownedJobIds.add(jobId);

        assertThat(response.getHeaders().getLocation())
            .as("jobId=%s public status URL", jobId)
            .isNotNull();

        assertThat(response.getHeaders().getLocation().getPath())
            .isEqualTo("/report-jobs/" + jobId);

        return jobId;
    }

    private int artifactCount(UUID jobId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM report_artifacts
            WHERE job_id = ?
            """, Integer.class, jobId);
    }

    @Test
    void waitsForSuccessAndReportsActualJobState()
            throws Exception {
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5)))
                .as("jobId=%s worker reached controlled gate",
                    jobId)
                .isTrue();

            ResponseEntity<JobView> pending =
                http.getForEntity(
                    "/report-jobs/" + jobId,
                    JobView.class);

            assertThat(pending.getStatusCode())
                .isEqualTo(HttpStatus.OK);
            assertThat(pending.getBody().state())
                .as("jobId=%s is still gated before work",
                    jobId)
                .isEqualTo("PENDING");

            // Never use Thread.sleep to guess when the
            // worker starts.
            gate.releaseWorker();

            JobView finished = JobAssertions.awaitState(
                http,
                jobId,
                "SUCCEEDED",
                Duration.ofSeconds(10));

            assertThat(finished.resultRef())
                .as("jobId=%s resultRef on SUCCEEDED",
                    jobId)
                .isEqualTo("artifact:" + jobId);

            assertThat(finished.errorCode())
                .as("jobId=%s errorCode on SUCCEEDED",
                    jobId)
                .isNull();

            assertThat(artifactCount(jobId))
                .as("jobId=%s committed artifact rows",
                    jobId)
                .isEqualTo(1);
        } finally {
            gate.releaseWorker();
        }
    }

    @Test
    void failedWorkerShowsTerminalCodeAndNoArtifact()
            throws Exception {
        failureProbe.failNext();
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5)))
                .as("jobId=%s worker must reach failure gate",
                    jobId)
                .isTrue();

            gate.releaseWorker();

            JobView failed = JobAssertions.awaitState(
                http,
                jobId,
                "FAILED",
                Duration.ofSeconds(10));

            assertThat(failed.errorCode())
                .as("jobId=%s expected failure category",
                    jobId)
                .isEqualTo("WORKER_FAILED");

            assertThat(failed.resultRef())
                .as("jobId=%s should not have resultRef",
                    jobId)
                .isNull();

            assertThat(artifactCount(jobId))
                .as("jobId=%s artifact must rollback on failure",
                    jobId)
                .isZero();
        } finally {
            gate.releaseWorker();
        }
    }

    @Test
    void timeoutMessageContainsExpectedAndObservedValues()
            throws Exception {
        UUID jobId = startJobViaHttp();

        try {
            assertThat(gate.awaitWorkerEntered(
                Duration.ofSeconds(5))).isTrue();

            // Worker stays unreleased, so state remains
            // PENDING deterministically.
            assertThatThrownBy(() ->
                JobAssertions.awaitState(
                    http,
                    jobId,
                    "SUCCEEDED",
                    Duration.ofMillis(650)))
                .isInstanceOf(AssertionError.class)
                .hasMessageContaining(
                    "expected=state SUCCEEDED")
                .hasMessageContaining(
                    "lastObservedState=PENDING")
                .hasMessageContaining(
                    "source=GET /report-jobs/{jobId}")
                .hasMessageContaining(
                    jobId.toString());

            // Complete for real so the job doesn't hold
            // a worker thread past the test.
            gate.releaseWorker();

            JobAssertions.awaitState(
                http,
                jobId,
                "SUCCEEDED",
                Duration.ofSeconds(10));
        } finally {
            gate.releaseWorker();
        }
    }

    @AfterEach
    void cleanupAfterTerminalState() {
        gate.releaseWorker();

        for (UUID jobId : ownedJobIds) {
            // Clean up only once the job is terminal.
            // Never delete fixtures while workers still write.
            await()
                .alias("jobId=" + jobId +
                       " terminal before fixture cleanup")
                .atMost(Duration.ofSeconds(12))
                .pollInterval(Duration.ofMillis(150))
                .until(() -> {
                    ResponseEntity<JobView> r =
                        http.getForEntity(
                            "/report-jobs/" + jobId,
                            JobView.class);
                    if (r.getBody() == null) {
                        return false;
                    }

                    String state = r.getBody().state();
                    return "SUCCEEDED".equals(state)
                        || "FAILED".equals(state);
                });

            jdbc.update("""
                DELETE FROM report_artifacts
                WHERE job_id = ?
                """, jobId);

            jdbc.update("""
                DELETE FROM report_jobs
                WHERE job_id = ?
                """, jobId);
        }

        ownedJobIds.clear();
        failureProbe.reset();
    }
}
```

### 9.3. Why the Three Tests Have Distinct Value

| Test | Condition tested | Expected observation | Message significance |
| --- | --- | --- | --- |
| `waitsForSuccessAndReportsActualJobState` | Gate holds worker, then releases | PENDING→SUCCEEDED, artifact=1 | On failure, reports `jobId`, last state, API source, DB artifact |
| `failedWorkerShowsTerminalCodeAndNoArtifact` | Failpoint before artifact INSERT | FAILED + WORKER_FAILED, artifact=0 | Separates terminal failure from timeout |
| `timeoutMessageContainsExpectedAndObservedValues` | Gate unreleased for 650 ms window | `AssertionError` with expected and last actual `PENDING` | Verifies **error message quality**, then lets worker finish |

The third test **deliberately triggers an assertion timeout inside the test**, asserts the error message, and therefore **the JUnit test itself PASSES**. It does not measure worker latency SLOs; 650 ms purely exercises the helper while blocked.

### 9.4. Never Assert Exact Poll Counts or Elapsed Times

On CI machines, a 650 ms deadline may run 3, 4, or 5 polls depending on scheduling. Tests check only that **key fields** appear and last state is `PENDING` due to the gate. Never assert `polls=5` or `elapsedMs=667`, because those numbers are not part of the contract.

### 9.5. Responsible Cleanup

Teardown explicitly releases the gate, awaits terminal job state with a deadline, and then deletes `report_artifacts` and `report_jobs` in FK order. If the worker fails to reach terminal state within the deadline, teardown **fails visibly** rather than deleting rows mid-flight. Containers belong to the test class and stop with its lifecycle.

Upgrades needed for larger suites: support parallel jobs via a gate map keyed by `jobId` rather than a single `AtomicBoolean` shared across requests; manage rejected tasks/recovery via durable queues; and handle fixture cleanup across process crashes.

### 9.6. An Important Detail About `@Transactional`

Never put `@Transactional` on the JUnit test method of an HTTP `RANDOM_PORT` test expecting it to roll back worker INSERTs. JUnit and server/worker threads use distinct threads and transactions. Fixtures must be committed/visible before requests, and DB assertions read after terminal commits.

## 10. Assertion Messages When Multiple Conditions Must Hold

### 10.1. `SUCCEEDED` Is Not Enough If No Artifact Exists

If the requirement is **"job completed and artifact committed"**, awaiting only `state=SUCCEEDED` is an incomplete oracle. You can add:

```java
await()
    .alias("jobId=" + jobId +
           " must succeed with durable artifact")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        JobView state = readStatusViaHttp(jobId);

        Integer artifactCount = jdbc.queryForObject("""
            SELECT COUNT(*) FROM report_artifacts
            WHERE job_id=?
            """, Integer.class, jobId);

        assertThat(state.state())
            .as("jobId=%s public status actual=%s",
                jobId, state.state())
            .isEqualTo("SUCCEEDED");

        assertThat(artifactCount)
            .as("jobId=%s DB committed artifact rows=%s",
                jobId, artifactCount)
            .isEqualTo(1);
    });
```

This is a **method-body fragment** using an assumed `readStatusViaHttp` helper and `JdbcTemplate`. It observes HTTP and DB together, though two reads do not form one atomic snapshot unless sharing a consistency mechanism; interpret transitions between reads per contract.

### 10.2. When to Use `assertAll` Inside Polling

Combine assertions on the same snapshot:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        JobView state = readStatusViaHttp(jobId);

        assertAll(
            "job " + jobId + " terminal snapshot",
            () -> assertEquals("SUCCEEDED", state.state()),
            () -> assertNotNull(state.resultRef()),
            () -> assertNull(state.errorCode()));
    });
```

If any check fails, `assertAll` throws `MultipleFailuresError`, which Awaitility retries inside `untilAsserted`. **Never** re-read HTTP inside each lambda, which mixes readings from different instants.

### 10.3. Should You Fail Fast on `FAILED`?

Yes, **if the state machine defines `FAILED` as terminal** and the test expects `SUCCEEDED`. Waiting 10 more seconds cannot turn `FAILED` back into `SUCCEEDED` under that contract.

However, if the system validly retries/recovers `FAILED` → `RETRYING` → `SUCCEEDED`, do not fail fast on `FAILED`. Base decisions on the **real business terminal states**, not status names alone.

### 10.4. Composite Assertion Messages Should Highlight the Primary Discrepancy

Good message:

```text
jobId=<synthetic ID>
expected: HTTP status SUCCEEDED AND committed artifactCount=1
actual:   HTTP state SUCCEEDED, DB artifactCount=0
source:   status API + PostgreSQL primary
deadline: 12s, last poll after 12.1s
possible boundary: worker terminal update and artifact transaction
```

Weak message:

```text
Condition timeout.
```

When asserting multiple conditions, report each condition's actual so a "last assert failed" doesn't hide earlier mismatches, while omitting full JSON/DB dumps that risk exposing secrets or bloating logs.

## 11. Other Failure Cases: Why Blind Retries Lose Evidence

### 11.1. `ignoreExceptions()` Is Not a Cure for Flaky Tests

Some tests write:

```java
await()
    .ignoreExceptions()
    .atMost(Duration.ofSeconds(10))
    .until(() -> riskyReadStatus(jobId).isSucceeded());
```

This hides `NullPointerException` bugs, `401 Unauthorized`, JSON parsing errors, or database misconfigurations, reducing all of them to "timeout".

Better:

- Decide **which errors are truly transient** per contract.
- If the status API can return 503 during startup, check the HTTP status and record the real status code.
- If retrying `ResourceAccessException` is allowed, bound attempts/deadlines explicitly and report the last exception category.
- Never ignore security errors or code NPEs.
- Terminal business failures must fail fast when defined by the state machine.

### 11.2. Never Wrap Every Exception in `AssertionError("Timed out")`

Catching `Exception` or `Throwable` and wrapping without preserving the cause hides infrastructure errors, JVM errors, or root assertion failures. Section 8's helper wraps **only `ConditionTimeoutException`**—the exact exception meaning the wait deadline expired—while leaving other exceptions intact for clear triage.

### 11.3. When HTTP Returns 404 During Polling

Two different contracts exist:

- **Contract A:** 202 returns only after `report_jobs` commits on primary, so GET right after 202 must return 200. Seeing 404 is a contract bug.
- **Contract B:** API reads an eventual read model where brief 404s are expected within a window. Tests may retry 404, while timeout messages report `lastHttp=404` and the deadline.

Never hardcode "always retry 404" everywhere. Define expected consistency first.

### 11.4. When Security Returns 401/403

If the status API requires authentication, `401/403` is a terminal authorization failure, **not** an intermediate state waiting for `SUCCEEDED`. Assertion messages should state HTTP status and synthetic principal/test scope without printing Bearer tokens.

### 11.5. `FAILED` Is Different from Stuck `PENDING`

- `FAILED + WORKER_FAILED`: worker attempted processing and reported a terminal error.
- `PENDING` past deadline: worker wasn't scheduled, queue saturated, or resources unready.
- `RUNNING` past deadline: worker blocked on DB lock, provider timeout, or hung.
- `SUCCEEDED` yet `artifactCount=0`: likely transaction/consistency bug.
- HTTP 500/503 on GET status: status API/read-path error; insufficient to conclude job `FAILED`.
- HTTP 404: inspect consistency/ownership contract.

Reports carrying real observed values point investigators in the **right direction** instead of prompting blind reruns.

## 12. Assertion Messages for PostgreSQL: What Was Committed?

### 12.1. Current State Differs from In-Memory Objects

A managed JPA entity or a returned `repository.save()` does not prove DB commit. For persistence integration tests, invoke Spring services through real proxies/HTTP, wait for transactions to finish, and read back on an independent connection or public GET per consistency contract.

Checking business row and outbox in the same PostgreSQL transaction:

```java
int businessRows = jdbc.queryForObject("""
    SELECT COUNT(*) FROM enrollments
    WHERE request_id = ?
    """, Integer.class, requestId);

int eventRows = jdbc.queryForObject("""
    SELECT COUNT(*) FROM outbox_events
    WHERE request_id = ?
      AND event_type = 'EnrollmentCreated'
    """, Integer.class, requestId);

assertThat(businessRows)
    .as("requestId=%s source=PostgreSQL.enrollments; " +
        "expected one committed enrollment, actual=%d",
        requestId, businessRows)
    .isEqualTo(1);

assertThat(eventRows)
    .as("requestId=%s source=PostgreSQL.outbox_events; " +
        "expected one durable event intent, actual=%d",
        requestId, eventRows)
    .isEqualTo(1);
```

Oracles must be independent: if `businessRows=0` and `eventRows=0`, asserting `businessRows == eventRows` stays green even though both mandatory rows are missing.

### 12.2. On Rollback, Report Both Tables

```java
assertThatThrownBy(() ->
    enrollmentService.createWithInjectedFailure(requestId))
    .isInstanceOf(InjectedBeforeCommit.class);

int business = countEnrollments(requestId);
int outbox = countOutboxEvents(requestId);

assertAll(
    "requestId=" + requestId + " rollback evidence",
    () -> assertEquals(0, business,
        "business row must not be committed"),
    () -> assertEquals(0, outbox,
        "outbox event intent must not be committed"));
```

This is an illustrative method body requiring the corresponding service/failpoint/migrations. Application errors **after SQL INSERT but before COMMIT** differ from network timeouts during `COMMIT`. When commit outcomes are ambiguous, never claim a row definitely rolled back just because the caller got an exception: query durable state by business key.

### 12.3. HTTP API and PostgreSQL Can Show Two Different Observations

```text
requestId=<synthetic UUID>
expected=GET enrollment 200 after synchronous create
observedHttp=404
observedPrimaryDbRows=1
sources=public HTTP read API; PostgreSQL primary
investigate=GET query/route, tenant filter, cache/replica consistency
```

The message reports **two values from two sources**, never conflating them into "database lacks the enrollment". If GET hits an eventual replica, transient 404s may be valid per contract, needing deadline polling and clear notes.

## 13. Error Messages at the HTTP Boundary

### 13.1. Responses Have Multiple Independent Properties

For synchronous POST creation, conditions might be:

```text
HTTP status = 201
Content-Type is compatible with application/json
Location identifies same resource as response body
body.courseId equals input fixture
GET Location returns public resource state
```

Assertions should say **specifically what failed**:

```java
assertThat(response.getStatusCode())
    .as("requestId=%s POST /enrollments status", requestId)
    .isEqualTo(HttpStatus.CREATED);

assertThat(response.getHeaders().getLocation())
    .as("requestId=%s Location must point to resource",
        requestId)
    .isNotNull();

assertThat(body.courseId())
    .as("requestId=%s expected courseId=%s; actual=%s",
        requestId, expectedCourseId, body.courseId())
    .isEqualTo(expectedCourseId);
```

This is an illustrative snippet inside a test with matching response/DTO/fixtures. Do not rely on raw JSON property order, exact random UUIDs, or millisecond timestamps unless contracted.

### 13.2. `202 Accepted` Is Not Job Completion

If the API returns 202 + `jobId`, we only know the command was accepted; proving the report finished requires polling terminal state and the artifact/read API. Clear message:

```text
jobId=<synthetic UUID>
expected=SUCCEEDED with resultRef within 15s
lastObserved=RUNNING, resultRef=null
source=GET /report-jobs/{jobId}
```

Never write `assert status 202 AND job SUCCEEDED immediately` when the API publishes asynchronous processing.

### 13.3. When the Response Is an Error

If the API uses Problem Details:

```json
{
  "status": 409,
  "code": "COURSE_FULL",
  "title": "Conflict"
}
```

When the contract defines `code=COURSE_FULL`, assert HTTP 409 and code. Never match full stack traces, raw SQL constraint names, or dynamic error sentences that might embed PII. HTTP 400/401/403 tests should also include negative side-effect assertions when the test scope covers "invalid/unauthorized requests write no data".

## 14. WireMock: Actuals Are the Real HTTP Requests Received by the Stub

### 14.1. Transport Attempts Differ from Logical Business Effects

When `RestClient` calls WireMock on a dynamic port, tests can inspect endpoints, headers, JSON, and retry counts. If policy is 503 on attempt 1 and 201 on attempt 2:

```java
var calls = provider.findAll(
    postRequestedFor(urlEqualTo("/v1/holds")));

assertThat(calls)
    .as("requestId=%s source=WireMock /v1/holds; " +
        "expected 2 transport attempts, actual=%d",
        requestId, calls.size())
    .hasSize(2);

for (var call : calls) {
    assertThat(call.getHeader("Idempotency-Key"))
        .as("requestId=%s expected stable key across retries",
            requestId)
        .isEqualTo(requestId.toString());
}
```

"actual=0 matched requests" helps spot misconfigured base URLs/dynamic ports; "actual=3" points to layered retry amplification. Calling `provider.resetAll()` between tests keeps earlier request journals from polluting results.

### 14.2. Verify Semantic JSON Instead of Raw Bodies

```java
provider.verify(2, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader("Idempotency-Key",
        equalTo(requestId.toString()))
    .withRequestBody(
        matchingJsonPath("$.courseId",
            equalTo(courseId.toString()))));
```

Messages should explain "expected POST /v1/holds for courseId C, actual matched 0" plus safe unmatched request info when helpful—avoiding dumping Authorization headers or sensitive payloads into CI.

### 14.3. Timeout After POST: Do Not Claim Zero Side Effects

```text
requestId=<synthetic UUID>
expected=client read timeout per policy
actualException=ResourceAccessException
providerJournalMatchedRequests=1
remoteBusinessEffect=UNKNOWN
```

WireMock seeing a request does not prove the production provider committed a reservation. To test "effect committed before response was lost", use a stateful fake/sandbox with a ledger and query by idempotency key. Messages must cite **`actual source=provider ledger`** when that observation actually exists.

## 15. Kafka: Save the Last Matching Event Instead of Polling Until Timeout

### 15.1. Three Boundaries to Separate

```mermaid
flowchart LR
    A["Application TX"] --> O[("PostgreSQL outbox")]
    O --> R["Relay"]
    R --> K["Kafka topic"]
    K --> C["Consumer"]
    C --> P[("Projection DB")]
```

- **Outbox row:** durable event-emission intent; does not prove broker received it.
- **Kafka record:** broker has record; does not prove consumer applied it.
- **Consumer projection/inbox:** downstream effect committed if consumer transaction succeeded.

Messages should name the **source** and **specific condition**: `eventId`, key, `eventType`, `courseId`, and deadline.

### 15.2. Bounded Kafka Poll

```java
long startedNanos = System.nanoTime();
long timeoutNanos = Duration.ofSeconds(15).toNanos();

AtomicInteger observedTotal = new AtomicInteger();
AtomicReference<String> lastMatchingType =
    new AtomicReference<>("<none>");

ConsumerRecord<String, String> found = null;

while (System.nanoTime() - startedNanos < timeoutNanos
        && found == null) {

    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(200));

    for (ConsumerRecord<String, String> record : records) {
        observedTotal.incrementAndGet();

        JsonNode event = mapper.readTree(record.value());
        if (enrollmentId.toString().equals(
                event.path("enrollmentId").asText())) {

            lastMatchingType.set(
                event.path("eventType").asText());

            if ("EnrollmentCreated".equals(
                    event.path("eventType").asText())) {
                found = record;
                break;
            }
        }
    }
}

assertThat(found)
    .as("enrollmentId=%s expected Kafka " +
        "EnrollmentCreated within 15s; " +
        "actual matching event type=%s, " +
        "total records polled=%d",
        enrollmentId,
        lastMatchingType.get(),
        observedTotal.get())
    .isNotNull();
```

This belongs in a test with Kafka Testcontainers, subscribed/assigned consumer, `ObjectMapper`, and required imports. Do not swallow JSON parsing errors and keep waiting as if no event existed. Never equate 40 polled records with 40 producer attempts; records can come from other keys or retries.

### 15.3. Wrong Event Type Should Fail Fast When Evidence Is Certain

If an event matches `eventId` yet has `eventType=EnrollmentCancelled` instead of `EnrollmentCreated`, fail immediately reporting the actual type/record locator rather than waiting for the right event to show up by luck and mask the bug. When matching only by `enrollmentId` in workflows with multiple valid event types, filter by exact event ID or sequence to avoid false failures.

### 15.4. Consumer Redelivery Must Assert One Business Effect

After Kafka redelivery of the same `eventId`, a message might report:

```text
eventId=<synthetic UUID>
expected=one processed_events marker and one entitlement effect
actualProcessedRows=1
actualEntitlementRows=2
source=consumer PostgreSQL
meaning=inbox marker alone does not prove business idempotency
```

Physical Kafka record count can exceed 1 under at-least-once delivery, yet one logical event must not produce multiple business effects when idempotency is contracted.

## 16. Concurrent Assertions: Expected Is an Invariant, Not Thread Order

Suppose two requests with different `Idempotency-Key`s compete for one seat:

```java
assertThat(List.of(statusA, statusB))
    .as("courseId=%s, capacity=1; " +
        "actual outcomes A=%s, B=%s",
        courseId, statusA, statusB)
    .containsExactlyInAnyOrder(
        HttpStatus.CREATED,
        HttpStatus.CONFLICT);

assertThat(remaining)
    .as("courseId=%s expected remaining=0 after commits",
        courseId)
    .isZero();

assertThat(reservationCount)
    .as("courseId=%s expected one committed reservation",
        courseId)
    .isEqualTo(1);
```

Never assume A always wins. If a latch gate expects 2 arrivals and only 1 arrives after 6 seconds, report `source=HTTP test gate, expectedArrivals=2, actualArrivals=1`. That indicates server thread starvation or harness deadlock, **not necessarily a DB deadlock**.

For PostgreSQL serialization failures/`40P01` deadlocks, report SQLSTATE, transaction attempt, and post-rollback/retry DB invariants. Never catch any `Exception` and declare races handled.

## 17. Which Layer Does Each Deadline Belong To?

| Deadline | Boundary | What the message should record |
| --- | --- | --- |
| HTTP connect timeout | Network setup | client endpoint/category, connect budget |
| HTTP read timeout | Waiting for response | read timeout, did the request reach the provider? |
| Kafka poll deadline | Broker/test consumer | expected event key/type, last matching record |
| Hikari acquisition timeout | Connection pool | active/pending connections, wait budget |
| PostgreSQL lock timeout | Transaction | row/resource key, SQLSTATE, lock policy |
| Retry operation deadline | Entire attempt chain | total attempts, last exception/category |
| Awaitility deadline | Test observer | expected condition, last actual, polls, elapsed |
| Business cutoff/TTL | Business clock | cutoff Instant, now-from-Clock, timezone |

`await().atMost(10s)` is a **test observation deadline**, not a business p95/p99 claim. When measuring elapsed time, use `System.nanoTime()`; to measure from `POST submission` to completion, start the clock **before POST**, not right before Awaitility.

Never use `Thread.sleep` hoping "the job is probably done". Deadline polling stops early upon convergence and preserves last actuals on failure. Read state via GET/SELECT—never poll by re-POSTing side-effecting commands.

## 18. CI Reports: Diagnostic Enough Without Leaking Data

Example report:

```text
test=ReportJobAssertionEvidenceIT.waitsForSuccess
jobId=<synthetic UUID>
source=GET /report-jobs/{jobId}
expected=state SUCCEEDED within PT10S
actual=state RUNNING
lastHttp=200
safeErrorCode=<none>
pollAttempts=49
elapsedMs=10050
dbArtifactAssertion=NOT_EVALUATED
environment=PostgreSQL Testcontainers
result=FAIL
```

If `dbArtifactAssertion` never ran because the test timed out earlier, report `NOT_EVALUATED` rather than PASS. If a separate DB observation ran, print `primaryDb.state` and read timestamp so readers don't mistake it for HTTP output.

**Never put in messages/logs:** Bearer/JWTs, session cookies, database passwords, API secrets, raw payment data, learner emails/phones, or unredacted response bodies. Synthetic UUIDs work well for trace/log correlation per policy; avoid using per-request UUIDs as high-cardinality metric tags.

## 19. Troubleshooting Table for Poor-Quality Failure Messages

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Only shows "Condition timed out" | `until` returns boolean without saving state | Snapshot + `untilAsserted`/last observed |
| Actual in message differs from asserted value | Calling GET a second time for logging | Save one snapshot per poll |
| Terminal `FAILED` reported as 30s timeout | Terminal states unclassified | Fail fast on `FAILED` per state machine |
| Awaitility masks 401/403/NullPointer | Overly broad `ignoreExceptions()` | Retry only permitted transient errors |
| HTTP 202 yet test expects `SUCCEEDED` immediately | Confusing accepted with completion | Poll GET status within deadline |
| GET 404 despite DB row existing | Read replica/cache/routing bug | Report HTTP and primary DB as two sources |
| Wrong-schema Kafka event reported as "no event" | Bad filter/parse swallowing errors | Fail mismatch with actual event fields |
| WireMock verifies 0 | Client points to wrong base URL | Log safe endpoint and request journal |
| Last observed null despite response | Body deserialization/null handling | Record HTTP status and body presence |
| Fails under JUnit parallel execution | Shared gates/failpoints/fixtures | Isolate by test ID/context |
| Gate times out waiting for 2 arrivals | Executor/HTTP pool starvation | Record actual arrivals/pool config |
| Postgres row count randomly wrong | Counting whole table or shared fixtures | Query by `requestId`/tenant |
| Cleanup deletes rows while worker runs | Didn't await terminal state | Release latches, wait for futures/terminal |
| Message hides original error | Catching `Throwable` as "timeout" | Wrap only exact timeout, keep cause |
| CI log contains tokens/PII | Dumping raw headers/bodies | Safe structured fields, redaction |
| Test compares two outputs sharing the same bug | Non-independent oracle | Derive expected from fixture/biz rules |

## 20. Reusable Message Templates by Assertion Type

### 20.1. Synchronous HTTP Contract

```text
Subject: POST /enrollments requestId=K
Source: HTTP response
Expected: 201 Created, Location points to enrollment E
Actual: 200 OK, Location=<missing>
Meaning: response contract mismatch
Not proven: database transaction committed / downstream consumed
```

A good message is **never** just `Expected 201 but was 200`; include the endpoint and command identity. Still, if the test does not cover the DB boundary, do not query the DB solely to pad the message.

### 20.2. PostgreSQL Atomicity

```text
Subject: requestId=K / enrollment=E
Source: PostgreSQL primary
Expected: businessRows=1 AND outboxRows=1 after COMMIT
Actual: businessRows=1, outboxRows=0
Meaning: business/outbox atomicity or write path inconsistent
```

Never expose personal enrollment data in CI. For rollback tests, expect both counts == 0 after the transaction finishes.

### 20.3. Asynchronous State Transition

```text
Subject: jobId=J
Source: GET /report-jobs/J
Expected: state SUCCEEDED in 10s
Actual: HTTP 200, state RUNNING
Timing: deadline 10s, elapsed 10.1s, 47 polls
Next investigation: worker lease, DB lock, queue, safe error code
```

If actual already reached terminal `FAILED`, do not report only timeout: include failure code and state. Where Kafka/consumers sit downstream, add only observations you actually read.

### 20.4. Kafka Event Contract

```text
Subject: enrollmentId=E, eventId=V
Source: Kafka topic enrollment.events.v1
Expected: EnrollmentCreated key=E within 15s
Actual: matched event type=EnrollmentCancelled, eventId=V
Timing: observed after 3.1s
Meaning: wrong event type, not missing event
```

Never assume this event's Kafka offset equals a fixed number if other producers share the topic. Kafka topic/partition/offset is a **physical log position**, not an idempotency key.

### 20.5. Outbound HTTP Retry

```text
Subject: requestId=K
Source: WireMock request journal
Expected: 2 HTTP POST /v1/holds attempts; same Idempotency-Key
Actual: 3 matched requests; attempt 3 uses a different key
Meaning: retry amplification / unstable idempotency identity
```

Attempt count differs from logical effects: to claim the provider created one hold, inspect a stateful fake/provider sandbox per the idempotency contract.

### 20.6. Concurrency Invariant

```text
Subject: courseId=C
Source: HTTP responses + committed PostgreSQL
Expected: statuses {201,409}; remaining=0; enrollmentRows=1
Actual: statuses {201,201}; remaining=0; enrollmentRows=2
Meaning: overbooking/lost-update risk
```

Do not assume request A always wins, and do not call this a performance test. Two requests synchronized at the right boundary with post-commit DB oracles suffice to catch this race class.

### 20.7. Messages Must Never Claim What Was Not Observed

Helpful template when a test stops midway:

```text
expected=SUCCEEDED with artifactCount=1
actualHttpState=RUNNING
artifactCount=NOT_EVALUATED
consumerState=NOT_IN_SCOPE
timeBudget=10s
```

Distinguish `UNKNOWN`, `NOT_EVALUATED`, and `NOT_IN_SCOPE`:

- `UNKNOWN`: activity occurred, yet outcome remains undetermined after the failure window.
- `NOT_EVALUATED`: assertion/observation did not run because the test failed earlier.
- `NOT_IN_SCOPE`: boundary intentionally outside the test.
- `NULL`: an explicit null read from the response/schema.
- `MISSING`: response lacked the field per parser/contract.

These are **distinct states**; using precise terms keeps CI reports unambiguous.

## 21. Assertion Message Design Matrix by Integration Scenario

| Case | Awaited/expected condition | Actuals to preserve | Boundary | Never infer |
| --- | --- | --- | --- | --- |
| M01 | 201 + Location after POST | HTTP code, Location, body ID | HTTP | Kafka done |
| M02 | GET returns new resource | HTTP code, resource ID/status | Public read API | DB primary unavailable |
| M03 | Business + outbox commit together | Both committed row counts | PostgreSQL | Broker ack |
| M04 | Rollback before COMMIT | Both row counts == 0 | PostgreSQL | Network commit failure |
| M05 | Job PENDING→SUCCEEDED | Last HTTP status/state/`resultRef`, polls | Status API | p95 latency |
| M06 | Job terminal FAILED | Actual FAILED, `errorCode` | Status API | DB timeout |
| M07 | Worker blocked at gate | Entered/released, deadline | Test gate | DB deadlock |
| M08 | No artifact on FAILED | Count=0 after terminal | PostgreSQL | No future out-of-scope async work |
| M09 | Provider 503 then 201 | Matched attempts, keys/body | WireMock | Production provider committed |
| M10 | Provider response timeout | Exception, provider journal, ledger if any | HTTP provider | Remote definitely rolled back |
| M11 | Kafka event arrives | Topic/key/eventId/type, poll count | Kafka broker | Consumer applied |
| M12 | Kafka wrong event type | Expected/actual type/schema | Kafka record | No record existed |
| M13 | Consumer dedup | Inbox count, business effect count | Consumer DB | Only one physical Kafka record |
| M14 | Concurrent capacity=1 | Unordered 201/409, remaining/count | HTTP + DB | A always wins |
| M15 | Unique constraint duplicate key | SQLSTATE, API response, DB count | PostgreSQL + HTTP | API replay works if only DB row unique |
| M16 | Read replica lag | Actual GET 404/old state, primary value | API + primary | Transaction rolled back |
| M17 | OAuth 401/403 | Status/error code, no side effect | Security boundary | Transient 503 |
| M18 | Hikari pool timeout | Acquisition timeout, active/pending | JDBC pool | DB itself deadlocked |
| M19 | Awaitility deadline | Last snapshot, elapsed, polls | Observer | Production SLO failed |
| M20 | Post-async cleanup | Terminal state, futures done, IDs | Test resources | No workers running if unawaited |

Good failure messages fit **one case and one defined oracle**, without dumping every column from this table into every exception.

## 22. Hands-On Exercise: Upgrading a Flaky Test's Failure Message

### 22.1. Prompt

Given an old test:

```java
@Test
void reportIsReady() throws Exception {
    UUID id = createReportJob();
    Thread.sleep(3000);

    assertTrue(getStatus(id).equals("SUCCEEDED"));
}
```

CI occasionally fails with:

```text
org.opentest4j.AssertionFailedError:
expected: <true>
but was: <false>
```

Improve it so failures reveal:

1. Which job and endpoint were called.
2. Expected terminal state and deadline.
3. Last actual state and HTTP status.
4. Whether the job hit terminal `FAILED` or remained `PENDING`/`RUNNING`.
5. Actual elapsed wait time and poll count.
6. Whether the DB artifact committed, if contracted.
7. Any distinct security/network error.
8. Zero tokens or PII in the message.
9. Teardown releases all test gates and awaits worker terminal state.
10. No treating Awaitility deadlines as latency SLOs.

### 22.2. Solution Guide

- Remove `Thread.sleep`.
- Obtain synthetic `jobId` via POST 202 and verify `Location`.
- Use Awaitility `alias/atMost/pollInterval/untilAsserted`.
- On each poll, read one `JobView` over HTTP and store an immutable `JobObservation`.
- Assert `expectedState` against that exact snapshot; hold the last actual in `AtomicReference`.
- When `FAILED` is terminal, fail fast with safe `errorCode` rather than waiting for deadline.
- On `ConditionTimeoutException`, wrap in `AssertionError` reporting expected/actual/elapsed/polls/source while keeping the cause.
- After terminal state, query `report_artifacts` by `jobId` for durable effects when in scope.
- Use controlled gates/failpoints when testing timeout/`FAILED` messages so failures are reproducible.
- Clean up after workers finish, never deleting DB fixtures mid-write.

### 22.3. Concise Reference Solution

```java
AtomicReference<String> last =
    new AtomicReference<>("<not-observed>");

AtomicInteger polls = new AtomicInteger();
long started = System.nanoTime();

try {
    await()
        .alias("job " + jobId + " reaches SUCCEEDED")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            JobView view = getJobViaHttp(jobId);
            String actual = view.state();

            last.set(actual);
            polls.incrementAndGet();

            assertThat(actual)
                .as("jobId=%s source=GET /report-jobs; " +
                    "expected SUCCEEDED, actual=%s",
                    jobId, actual)
                .isEqualTo("SUCCEEDED");
        });
} catch (ConditionTimeoutException e) {
    throw new AssertionError(
        "jobId=" + jobId +
        " expected=SUCCEEDED within 10s" +
        " actual=" + last.get() +
        " polls=" + polls.get() +
        " elapsedMs=" +
        TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started) +
        " source=GET /report-jobs/{jobId}",
        e);
}
```

This is a **minimal version for learning message design**; for production-grade suites, use section 8's full helper capturing HTTP status/`errorCode`, null bodies, fail-fast terminal states, network/security classification, and proper teardown.

### 22.4. Variations

**Variant A — Stuck Worker:** Test holds the gate unreleased for ~650 ms. Expect `AssertionError` containing `expected=SUCCEEDED` and `lastObservedState=PENDING`, then release the worker and finish cleanly.

**Variant B — Worker Fails:** Failpoint fires before artifact insert; expect status `FAILED`, `WORKER_FAILED`, artifact count 0. If the test awaited `SUCCEEDED`, the message should report **terminal `FAILED`** instead of timeout.

**Variant C — Status HTTP API Returns 401:** Never retry as `PENDING`; assertions must report `actualHttp=401` and the HTTP boundary source without printing Bearer tokens.

**Variant D — Wrong Kafka Event:** Producer emits `EnrollmentCancelled` instead of `EnrollmentCreated` for the same `eventId`. Message must report expected/actual type, not "Kafka event never arrived".

**Variant E — Two Requests Competing for One Seat:** Expect `{201,409}`, one enrollment, remaining 0. If actual is `{201,201}` and two rows, the message highlights a violated **overbooking invariant**.

### 22.5. Completion Criteria

The exercise succeeds when any failure clearly answers at least:

- **What had to hold?**
- **What value was actually observed?**
- **At which boundary was it observed?**
- **Which test-owned resource was involved?**
- **How long did it wait, under what deadline?**
- **Is the fault a business outcome, infrastructure error, or test-harness issue?**
- **What evidence remains unverified?**

## 23. Self-Check Questions

1. Why is "expected true, actual false" insufficient to diagnose an async job?
2. What minimal fields should an assertion message contain?
3. When should elapsed/poll attempts be included vs. just expected/actual?
4. Why avoid calling `GET` a second time to construct an error message?
5. How do AssertJ's `as(...)` and `withFailMessage(...)` differ?
6. Why should `assertAll` operate on a single snapshot?
7. Inside `untilAsserted`, why snapshot last actual instead of returning a boolean predicate?
8. How does `ConditionTimeoutException` differ from terminal `FAILED`?
9. When can you fail fast on `FAILED`, and when shouldn't you?
10. Why can `ignoreExceptions()` cause tests to pass falsely or time out for the wrong reason?
11. What should happen when status `GET` returns 401?
12. What does `POST` returning 202 mean, and what does it not yet prove?
13. Should asserting `artifactCount == 1` happen before the worker reaches terminal state?
14. Why does `@Transactional` on a JUnit test not roll back a server worker transaction?
15. How do managed entity, flush, and commit differ?
16. Why does both business row and outbox row equaling 0 not prove atomic success?
17. Does a WireMock request count equal logical reservations?
18. When a Kafka poll sees the wrong event type, should it report timeout or mismatch?
19. Does a Kafka record prove the consumer applied the business effect?
20. Why does "no event seen in 100ms" not prove "never published"?
21. Does testing two concurrent HTTP requests prove 200 RPS performance?
22. When should SQLSTATE appear in a CI report?
23. Why distinguish `NOT_EVALUATED` from `NOT_IN_SCOPE`?
24. Why are synthetic UUIDs good for log correlation yet poor as metric labels?
25. How can you tell a DB deadlock apart from server/test-gate thread starvation?
26. When should you assert exact attempt counts vs. one logical business effect?
27. Does Awaitility `atMost(10s)` prove p99 latency is under 10 seconds?
28. If a helper catches `Throwable` and reports timeout, what information is lost?
29. Why do tests with clear messages still need independent fixture oracles?
30. Which boundaries would be marked `NOT_IN_SCOPE` when testing only public job status API and PostgreSQL?

## 24. Checklist for Diagnostic Assertion Messages in CI

### 24.1. Defining the Awaited Condition

- [ ] Expected condition expressed as clear state/business invariants, never just `true`.
- [ ] Subject carries synthetic `jobId`/`requestId`/`eventId`/`resourceId` for traceability.
- [ ] Observation boundary explicitly named: HTTP, primary DB, Kafka, WireMock, or consumer.
- [ ] Now/eventually/always semantics matched to the contract.
- [ ] Timeouts/deadlines are finite and justified.
- [ ] Terminal failure states classified rather than disguised as timeouts.
- [ ] Test observation deadlines never described as performance SLOs.

### 24.2. Snapshots and Expected/Actual

- [ ] The exact same snapshot drives both assertions and messages on every poll.
- [ ] Last observed status/body/error code preserved across polling tests.
- [ ] Messages state expected and **real actual values**, never copying expected into actual.
- [ ] Null response bodies render `<no-body>` instead of throwing `NullPointerException`.
- [ ] HTTP 401/403/404/500 classified per consistency/security contracts.
- [ ] Elapsed time measured via monotonic clock; poll counts never hardcoded.
- [ ] For multi-condition assertions, actuals carry their exact source/timestamp.
- [ ] Exact poll counts/elapsed milliseconds never asserted in CI due to scheduling jitter.

### 24.3. Transactions and Events

- [ ] DB queried after commit/rollback when asserting durability.
- [ ] ORM first-level cache never treated as commit evidence.
- [ ] Business + outbox asserted against contract-expected counts, not mere equality with each other.
- [ ] Outbox rows never equated with Kafka broker acknowledgements.
- [ ] Kafka event type/key/payload/schema checked against independent fixtures.
- [ ] Consumer inbox markers and business effects verified in the right transaction scope.
- [ ] WireMock attempts treated as transport observations, not provider effects without a ledger.
- [ ] Retries with the same idempotency key tested to prevent double effects.
- [ ] Timeouts after `POST` keep ambiguous outcomes distinct from "definitely failed".

### 24.4. Isolation, Teardown, and Safety

- [ ] No `Thread.sleep` waiting on workers, DB locks, or Kafka consumers.
- [ ] Barriers/failpoints released/reset in `finally` or teardown.
- [ ] Workers/futures reach terminal state before cleaning fixtures they might still touch.
- [ ] Parallel tests never share mutable gates or job IDs.
- [ ] PostgreSQL/Kafka/Testcontainers lifecycles isolated and migrations completed.
- [ ] Never delete other CI runners' DBs/topics; clean up only owned resources.
- [ ] Never swallow `NullPointerException`/security errors to poll until deadline.
- [ ] Timeout root causes preserved as `cause` when wrapping `AssertionError`.
- [ ] Messages omit secrets, auth tokens, cookies, raw sensitive payloads, and PII.
- [ ] Safe `requestId`/`correlationId` used for traces/logs, never high-cardinality metric tags.
- [ ] Reports honestly mark `NOT_EVALUATED`/`NOT_IN_SCOPE` for uncollected observations.
- [ ] Passing tests limit claims strictly to the boundaries actually verified.

## 25. Key Takeaways

A quality assertion message does more than announce **"test failed"**: it tells readers **what condition was awaited**, **which resource**, **at which boundary**, **the last actual value observed**, and **how long it waited**. For synchronous tests, use AssertJ/JUnit to attach business identity and independent oracles to expected/actual outputs. For asynchronous tests, use bounded Awaitility, single snapshots per poll, fail-fast on unexpected terminal states, and preserved timeout causes. Across PostgreSQL, Kafka, and HTTP providers, never blend evidence types: **commit**, **broker delivery**, and **consumer effect** are distinct milestones. When every message is accurate, secret-free, and tied to isolated Testcontainers fixtures and correlation IDs, integration suites become easy to diagnose, far less flaky, and genuinely trustworthy in CI.
