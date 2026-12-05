# Graceful Stop Before Deadline in Spring Batch

> **Chapter:** Scheduling  
> **Goal:** Design a mechanism to **request an early stop before the operational window closes**, preserving committed chunks and checkpoints for restart; distinguish `STOPPING` from `STOPPED`; handle tasklets, multi-threaded steps, parallel flows, partitioning, remote workers, and side effects outside transactions. Examples use **Spring Batch 5.2.x**, Java 17, Spring JDBC, and a control service designed for large-data job schedules.

## 1. The Problem: Stopping at the Deadline Is Usually Too Late

Suppose an ETL system is granted an operational window from 01:00 to **06:00**. At 06:00, the server must yield resources to online transaction workloads and must not generate heavy write load. The job still has 10 million records left, running across 12 partitions with p99 chunk duration at 40 seconds.

If the scheduler waits until **06:00** sharp to call `JobOperator.stop(...)`, many workers may still be:

- executing `ItemWriter.write(...)` inside a current chunk;
- waiting on a database lock or HTTP response;
- processing requests already dispatched to remote workers;
- awaiting replies/ACKs over the broker;
- updating checkpoints or `StepExecution` status;
- holding connections/transactions until threads return to a framework checkpoint.

As a result, the job **does not stop at 06:00**, even though `stop(...)` returned `true`. That call is a **cooperative stop request**, not an instantaneous process kill.

**Solution:** Split the window into two milestones:

1. **Soft-stop threshold** — when to issue the stop signal so workers have time to finish or roll back at a safe boundary.
2. **Hard operational deadline** — the final cutoff by which the organization must verify work has stopped and resources are freed.

Schedule the stop request early enough with a **drain budget**, combining `JobOperator` + metadata polling and an escalation runbook if work has still not halted.

## 2. What Does Graceful Stop Truly Mean?

In Spring Batch, graceful stop should be understood as:

- **No new chunks or work units started** once the stop signal is observed at a valid checkpoint.
- **In-flight transactions conclude safely** per step semantics: committing or rolling back as appropriate.
- **Persist `StepExecution`, `ExecutionContext`, and checkpoints** along the framework lifecycle where possible.
- **Do not delete or overwrite previously committed outputs** merely to pretend the job stopped cleanly.
- **Prevent duplicate business effects** when workers restart or messages are redelivered.
- **Observe and verify `STOPPED`**, rather than treating an accepted stop request as stopped.

Graceful stop **does not** roll back the entire job to pre-run state. For a chunk-oriented job that already committed thousands of chunks, those committed chunks remain applied.

### Three Easily Confused Types of "Stop"

| Type | Mechanism | Expected Outcome |
| --- | --- | --- |
| **Cooperative runtime stop** | `JobOperator.stop(jobExecutionId)` | Job is asked to stop; framework halts at safe point, final status may become `STOPPED` |
| **Flow stop** | Flow control via `stopAndRestart(...)` | Job stops intentionally at a flow transition boundary; not an external mid-chunk signal |
| **Process termination** | Orchestrator `SIGTERM`/`SIGKILL`, JVM exit | Process ends; metadata/checkpoints may not flush, requiring recovery |

`JobOperator.abandon(...)` is **not a graceful stop either**. It marks an execution non-restartable along normal paths; misusing it can break recovery.

## 3. Two Stop Milestones and the Drain Budget

```mermaid
flowchart LR
    RUN["Window open: run chunks/partitions"] --> SOFT["Soft stop threshold<br/>send stop signal"]
    SOFT --> DRAIN["STOPPING<br/>drain in-flight work, checkpoints"]
    DRAIN --> DONE["STOPPED verified"]
    DRAIN --> DEADLINE{"Hard deadline reached?"}
    DEADLINE -->|No| DRAIN
    DEADLINE -->|Yes, still running| ESC["Escalation: alert, isolate load,<br/>runbook, never assume stopped"]
    DONE --> RESTART["Next window:<br/>evaluate restart of same JobInstance"]
```

Let:

- `T_hard`: the final cutoff after which no side-effecting work may continue.
- `B_drain`: buffer time reserved to react to stop and drain in-flight work.
- `T_stop`: the timestamp to issue the stop signal.

\[
T_{\mathrm{stop}} = T_{\mathrm{hard}} - B_{\mathrm{drain}}
\]

One way to estimate the drain budget:

\[
B_{\mathrm{drain}} \ge
T_{\mathrm{chunk,p99}}
+T_{\mathrm{remote/reply,p99}}
+T_{\mathrm{checkpoint,p99}}
+T_{\mathrm{schedule/poll}}
+T_{\mathrm{safety}}
\]

This is a **planning formula**, not a hard guarantee: hung networks, JVM pauses, or unbounded DB locks can stretch stopping arbitrarily.

### Planning Example

```text
Hard deadline                06:00:00
P99 chunk duration           45 seconds
Remote reply/ACK             35 seconds
Checkpoint/metadata update   20 seconds
Polling/scheduler delay      20 seconds
Safety margin                4 minutes
------------------------------------
Drain budget                 6 minutes
Soft-stop threshold          05:54:00
```

These numbers are **illustrative assumptions**, not Spring Batch benchmarks. If real p99 chunk duration is 7 minutes while the drain budget is 6 minutes, shorten chunk duration, add bounded I/O cancellation, or trigger soft-stop earlier.

## 4. `JobOperator.stop` in Spring Batch 5.2

API:

```java
boolean stop(long executionId)
        throws NoSuchJobExecutionException,
               JobExecutionNotRunningException;
```

`executionId` is the **`JobExecution` ID**, not `JobInstance` ID, `StepExecution` ID, or job name.

Characteristics documented in the Spring Batch 5.2 Javadoc:

- `true` only confirms **the stop signal was successfully sent**.
- Does **not** guarantee the job has stopped or that all threads/workers have finished.
- You must **poll `JobExecution` status** to learn the outcome.
- If the execution does not exist or is not running, the API throws the corresponding exception.
- The signal only takes effect while the app/workers can observe it along a valid lifecycle path.

Example:

```java
import org.springframework.batch.core.launch.JobOperator;

boolean accepted = jobOperator.stop(9001L);
if (accepted) {
    // Right: record STOP_REQUESTED.
    // Wrong: emit JOB_STOPPED immediately here.
}
```

A control service can return HTTP **202 Accepted** for a stop request; dashboards then continue polling until `STOPPED`. Never return "200 OK, job stopped" solely from `accepted == true`.

## 5. `BatchStatus`: `STARTED` → `STOPPING` → `STOPPED`

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> STARTED
    STARTED --> STOPPING: stop request
    STOPPING --> STOPPED: framework reaches stop point
    STARTED --> COMPLETED: work finishes naturally
    STARTED --> FAILED: unrecoverable error
    STOPPING --> FAILED: error during drain
    STOPPED --> [*]: restartable if valid
    COMPLETED --> [*]: do not restart same instance
    FAILED --> [*]: investigate + restart if valid
```

This diagram shows **common flows** and does not depict every internal transition or job-flow variant.

| Status | Operational Meaning | Action |
| --- | --- | --- |
| `STARTING` | `JobExecution` created, starting up | Monitor; classify if stop arrives very early |
| `STARTED` | Job considered actively executing | Can send stop if within stop window |
| `STOPPING` | Stop request recorded, in-flight work remains | Poll; measure drain duration, do not start duplicate job |
| `STOPPED` | Framework finished controlled stop | Verify checkpoints, outputs, and restart eligibility |
| `COMPLETED` | Work finished workflow | Run quality gate and output reconciliation |
| `FAILED` | Execution failed | Investigate error, transaction outcome, and restart |
| `ABANDONED` | Marked non-restartable via normal lifecycle | Never use as a substitute for stop |
| `UNKNOWN` | Unreliable status | Reconciliation / manual recovery |

When a stop request races with natural job completion, the final status may differ from what the caller expected at stop time. **Always read final metadata** rather than inferring from an old status or the boolean return value.

### Stop May Have to Wait for Business Methods to Return

Spring Batch cannot safely force an immediate stop while custom `Tasklet.execute` is inside user code or while a writer is blocked on JDBC/HTTP. The framework reacts properly once execution returns to an appropriate control point; see [Advanced Metadata Usage — Stopping a Job](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html).

## 6. Safe Points in a Chunk-Oriented Step

A chunk step typically executes:

```text
BEGIN chunk transaction
    read up to commit interval
    process each item
    write chunk
    update metadata/checkpoint accordingly
COMMIT chunk transaction

Framework returns to control point:
    if stop requested → stop, update status
    if not → proceed to next chunk
```

This is a **conceptual model**, not a guarantee of exact check points across all implementations. Spring Batch includes buffering and fault tolerance; transactions can roll back and replay on errors.

### What Happens If Stop Arrives During Write?

```mermaid
sequenceDiagram
    participant S as Scheduler/Operator
    participant R as JobRepository
    participant W as Chunk worker
    participant DB as Business DB
    W->>DB: BEGIN TX
    W->>DB: write chunk
    S->>R: JobOperator.stop(executionId)
    R-->>S: stop accepted
    Note over W: Chunk may still be executing
    W->>DB: COMMIT or ROLLBACK per actual outcome
    W->>R: Framework observes stop signal/checkpoint
    W->>R: STOPPED once lifecycle completes
    S->>R: Poll JobExecution status
    R-->>S: STOPPED
```

- A chunk committed before the stop signal is never automatically undone.
- An in-flight chunk may commit or roll back depending on transaction conditions; never promise "all writes at stop time are rolled back".
- A final chunk waiting on an external API can take seconds or minutes if timeouts are missing.
- `ItemStream` checkpoints for restart must correspond to **committed data**.
- If a reader is a non-thread-safe shared mutable singleton, graceful stop will not fix checkpoint races.
- If a writer uses `REQUIRES_NEW` or external HTTP side effects outside the chunk TX, rolling back the chunk does not guarantee output rollback.

**Good design:** Chunks small enough that tail chunk duration is measured and bounded, idempotent writers, transaction managers bound to the right datasource, and sufficient stop budget for the step to reach a safe point.

## 7. Tuning Chunk Size for Stop Responsiveness

Choosing a chunk size balances competing trade-offs:

| Chunk Size | Benefit | Risk for Graceful Stop |
| --- | --- | --- |
| 20–50 items | Typically reaches control point fast | Higher transaction/commit overhead |
| 100–500 items | Balanced for many workloads | Must measure p99 writer latency |
| 2,000+ items | Lower overhead if writer bulk-writes efficiently | Chunk can hold TX/locks long, making timely stop harder |
| Dynamic chunk policy | Adapts to workload | Must test checkpoints/correctness under policy shifts |

This is not a universal chunk-size recommendation. Item count alone does not predict duration because item sizes and processing costs vary. With large files or heterogeneous APIs, a 20-item chunk can still block for 10 minutes.

### What Should You Measure?

- `chunk_duration_seconds` p50/p95/p99.
- `read/process/write` latencies.
- DB lock waits and pending connection waits.
- Active chunk count at the soft-stop threshold.
- `stop_requested_at → stopped_at`.
- Timeout/rollback/retry counts.
- In-flight remote request/reply latency.
- `JobRepository` metadata update latency.

**Never multiply average chunk duration by worker count.** When draining, duration is usually dictated by **the slowest in-flight chunk** and non-cancellable requests.

## 8. Polling Status via `JobExplorer` Instead of Parsing Summary Strings

`JobOperator.getSummary(executionId)` is handy for CLIs, but returns a descriptive string. Machine-readable APIs should use `JobExplorer`:

```java
package com.example.batch.scheduling;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class BatchExecutionStatusReader {

    private final JobExplorer jobExplorer;

    public BatchExecutionStatusReader(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public record Snapshot(
            long jobExecutionId,
            long jobInstanceId,
            String jobName,
            BatchStatus status,
            String exitCode) {}

    public Snapshot get(long id) {
        JobExecution e = jobExplorer.getJobExecution(id);
        if (e == null) {
            throw new IllegalArgumentException(
                    "Unknown JobExecution ID: " + id);
        }
        return new Snapshot(
                e.getId(),
                e.getJobInstance().getId(),
                e.getJobInstance().getJobName(),
                e.getStatus(),
                e.getExitStatus().getExitCode());
    }
}
```

This is a **metadata snapshot** and does not prove every remote worker has actually stopped. In brokered/distributed setups, add worker heartbeats/leases, in-flight counters, output transaction confirmation, and correlation.

### Polling Interval

If you need to stop before 06:00, polling `JobExplorer` every 5–15 seconds during `STOPPING` is typical depending on SLOs and DB capacity. Do not put every dashboard instance in a 100 ms loop against JDBC `JobRepository` across thousands of partitions.

## 9. `DeadlineStopService`: Issuing Stop Once at the Soft Threshold

Java 17 example focused on **decision making**, without blocking schedulers via `Thread.sleep`.

```java
package com.example.batch.scheduling;

import java.time.Clock;
import java.time.Instant;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.batch.core.launch.JobExecutionNotRunningException;
import org.springframework.stereotype.Service;

@Service
public class DeadlineStopService {

    private final JobExplorer explorer;
    private final JobOperator operator;
    private final Clock clock;

    public enum Decision {
        TOO_EARLY, REQUESTED, REQUEST_NOT_ACCEPTED,
        ALREADY_STOPPING, TERMINAL, NOT_STARTED,
        UNKNOWN_EXECUTION, CONCURRENT_STATE_CHANGE
    }

    public DeadlineStopService(
            JobExplorer explorer, JobOperator operator, Clock clock) {
        this.explorer = explorer;
        this.operator = operator;
        this.clock = clock;
    }

    public Decision requestStopIfDue(
            long executionId, Instant softStopAt) throws Exception {

        if (clock.instant().isBefore(softStopAt)) {
            return Decision.TOO_EARLY;
        }

        JobExecution execution =
                explorer.getJobExecution(executionId);
        if (execution == null) {
            return Decision.UNKNOWN_EXECUTION;
        }

        BatchStatus status = execution.getStatus();
        if (status == BatchStatus.STOPPING) {
            return Decision.ALREADY_STOPPING;
        }
        if (status == BatchStatus.STOPPED
                || status == BatchStatus.COMPLETED
                || status == BatchStatus.FAILED
                || status == BatchStatus.ABANDONED
                || status == BatchStatus.UNKNOWN) {
            return Decision.TERMINAL;
        }
        if (status != BatchStatus.STARTED) {
            return Decision.NOT_STARTED;
        }

        try {
            boolean accepted = operator.stop(executionId);
            return accepted
                    ? Decision.REQUESTED
                    : Decision.REQUEST_NOT_ACCEPTED;
        } catch (JobExecutionNotRunningException ex) {
            // May race with job finishing naturally.
            // Caller should re-read status.
            return Decision.CONCURRENT_STATE_CHANGE;
        }
    }
}
```

Assumptions and limitations:

1. Requires an explicit `Clock` bean, e.g., `Clock.systemUTC()`. Use `Instant` for comparisons to avoid local timezone bugs.
2. `softStopAt` must come from a **durable job control record** or reliable schedule rule—**never recomputed arbitrarily on every poll**.
3. The code intentionally calls `stop` only when status is `STARTED`; for `STARTING`, define an explicit policy (wait and recheck, or gate launch near the threshold).
4. If two schedulers send stop concurrently, one caller may receive a stopped status or race exception. Never treat that as a reason to start a new execution.
5. `Decision.REQUESTED` only means the signal was accepted. There is **no** `Decision.STOPPED` in this method; call `JobExplorer` again to confirm stop completion.
6. DB/metadata errors propagate to the orchestration layer for alerting/bounded retries. Never swallow exceptions and return `TOO_EARLY` or `TERMINAL`.
7. Operational deadlines must **not** be hardcoded inside `StepExecution`; the control service must know which schedule period/manifest the execution belongs to.

## 10. Integrating the Scheduler with a Durable Control Table

Do not store job stop schedules in an in-memory `HashMap`, because an application restart wipes every stop deadline.

Illustrative control table:

```sql
CREATE TABLE batch_runtime_window (
    window_id VARCHAR(120) PRIMARY KEY,
    job_execution_id BIGINT NOT NULL UNIQUE,
    soft_stop_at TIMESTAMPTZ NOT NULL,
    hard_deadline_at TIMESTAMPTZ NOT NULL,
    stop_requested_at TIMESTAMPTZ,
    stopped_observed_at TIMESTAMPTZ,
    control_status VARCHAR(24) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (soft_stop_at < hard_deadline_at)
);
```

Workflow:

```text
Job launch:
    create JobExecution + control window record via appropriate transaction/protocol
    persist softStopAt and hardDeadlineAt

Periodic control loop:
    read open control windows
    if now >= softStopAt:
        send stop via JobOperator if needed
        persist stopRequestedAt/audit
    if status STOPPING:
        poll JobExplorer, check workers/in-flight work
    if STOPPED:
        persist stoppedObservedAt and close window
    if now >= hardDeadlineAt without proof of stop:
        alert/escalate, never forge STOPPED
```

**Launch-time risk:** `JobExecution` might be created while the control record fails to save if the two writes are not atomic. Maintain a reconciliation scan to find executions missing control windows or control rows pointing to nonexistent executions.

With multiple control pods, use leader election, leases, or atomic row claims on the control table—**never** `SELECT pending → UPDATE pending` without atomic conditions. To keep `JobRepository` and control records accurate, test races among stop requests, natural completion, and job restarts.

### When the Scheduler Is Down Past the Soft-Stop Threshold

If the control service is down from 05:50 to 05:58, upon recovery it must scan windows **already past `soft_stop_at`**, issue stop immediately if the job is still running, and flag delay risk. Never wait until 05:54 the next day.

## 11. Timestamps: Business Timezone vs. Server Clock

If the business requires "job stops before 06:00 Vietnam time", store `hardDeadlineAt` as an `Instant`/`TIMESTAMPTZ` converted from the business timezone.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate processingDate = LocalDate.of(2026, 11, 26);

ZonedDateTime localDeadline =
        ZonedDateTime.of(processingDate,
                LocalTime.of(6, 0), zone);
Instant hardDeadlineAt = localDeadline.toInstant();

Instant softStopAt = hardDeadlineAt.minusSeconds(6 * 60);
```

- Never use `LocalDateTime.now()` across JVMs with differing default timezones.
- In DST-observing regions, a local time can be skipped or occur twice; scheduler rules must handle `ZoneRules` accordingly.
- Host clocks can drift; use NTP, clock drift monitoring, and structured time logging. Across multiple pods, read thresholds from the shared control record.
- `softStopAt` should not be computed dynamically as "job start time + 5 hours" if the real SLA is anchored to **a fixed daily window**.
- Avoid stuffing constantly changing control fields into `JobParameters`; keep identifying/non-identifying semantics crisp. Store a window ID and look up the control record instead.

## 12. `StoppableTasklet`: Cooperating with Stop Requests Inside Long Code

For custom tasklets with long loops, Spring Batch 5.2 provides `StoppableTasklet`. Per the [StoppableTasklet 5.2 Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/tasklet/StoppableTasklet.html), `JobOperator.stop(...)` **attempts** to invoke `StoppableTasklet.stop()` while the tasklet is running; `stop()` is called **on a different thread** from `Tasklet.execute(...)`. Thread safety and memory visibility are therefore mandatory.

Implementation pattern:

```java
package com.example.batch.scheduling;

import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.batch.core.StepContribution;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.batch.core.step.tasklet.StoppableTasklet;
import org.springframework.batch.repeat.RepeatStatus;

public final class CooperativeImportTasklet
        implements StoppableTasklet {

    private final AtomicBoolean stopRequested =
            new AtomicBoolean(false);

    private final BoundedWorkUnitService work;

    public CooperativeImportTasklet(BoundedWorkUnitService work) {
        this.work = work;
    }

    @Override
    public void stop() {
        // Called by the framework from another thread when stop is signaled.
        stopRequested.set(true);
    }

    @Override
    public RepeatStatus execute(
            StepContribution contribution,
            ChunkContext context) throws Exception {

        if (stopRequested.get()) {
            contribution.getStepExecution().setTerminateOnly();
            return RepeatStatus.FINISHED;
        }

        // Each execute call must perform one bounded unit of work.
        // TaskletStep manages transactions per step configuration.
        boolean processed = work.processOneUnit();

        if (stopRequested.get()) {
            contribution.getStepExecution().setTerminateOnly();
            return RepeatStatus.FINISHED;
        }

        return processed
                ? RepeatStatus.CONTINUABLE
                : RepeatStatus.FINISHED;
    }

    public interface BoundedWorkUnitService {
        // true if one unit was processed; false if input is exhausted.
        boolean processOneUnit() throws Exception;
    }
}
```

**Points to verify when using this pattern:**

1. `AtomicBoolean` guarantees `stop()` from another thread is visible to `execute()`. A plain un-synchronized `boolean` risks memory-visibility bugs.
2. `setTerminateOnly()` signals the step environment to halt; your code must not manually `setStatus(COMPLETED)` or `setStatus(STOPPED)`.
3. Each `processOneUnit()` call must be **bounded**. If it blocks for 30 minutes, `AtomicBoolean` cannot save the deadline.
4. Configure `TaskletStep`, transaction manager, and Step/Job beans properly for your version; this skeleton does not include durable checkpoints or readers.
5. `StoppableTasklet` does not kill external processes or cancel blocking JDBC/HTTP calls. Configure timeouts and cancellation independently.
6. If `stopRequested` lives on a singleton bean shared across `JobExecution`s, the next run could see `true`. Use proper scope/per-execution state or controlled resets—never share mutable flags across jobs.
7. Returning `RepeatStatus.FINISHED` **without** signaling termination can make the tasklet look naturally completed; this pattern calls `setTerminateOnly()` to explicitly communicate interruption.
8. Never call `StoppableTasklet.stop()` directly from arbitrary threads assuming it equals `JobOperator.stop`—the framework still needs to update metadata and lifecycle state.

## 13. Scheduled Control Loop: Never Block Scheduler Threads Waiting

An application can use Spring scheduling to inspect open windows. The scheduler **issues requests and records observations**; it does not sit in a `while` loop calling `Thread.sleep` until every worker stops.

Application skeleton:

```java
package com.example.batch.scheduling;

import java.time.Clock;
import java.time.Instant;
import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DeadlineWindowMonitor {

    private static final Logger log =
            LoggerFactory.getLogger(DeadlineWindowMonitor.class);

    private final Clock clock;
    private final WindowStore windows;
    private final DeadlineStopService stopper;
    private final BatchExecutionStatusReader reader;

    public DeadlineWindowMonitor(
            Clock clock, WindowStore windows,
            DeadlineStopService stopper,
            BatchExecutionStatusReader reader) {
        this.clock = clock;
        this.windows = windows;
        this.stopper = stopper;
        this.reader = reader;
    }

    @Scheduled(fixedDelay = 15_000L)
    public void inspect() {
        Instant now = clock.instant();

        for (Window window : windows.findOpenWindows()) {
            try {
                var snapshot = reader.get(window.jobExecutionId());

                if (snapshot.status()
                        == org.springframework.batch.core.BatchStatus.STOPPED) {
                    windows.recordStopped(
                            window.windowId(), now);
                    continue;
                }

                if (!now.isBefore(window.hardDeadlineAt())
                        && snapshot.status()
                            != org.springframework.batch.core.BatchStatus.COMPLETED) {
                    windows.alertDeadlineRisk(
                            window.windowId(), snapshot.status().name());
                    // Escalate; NEVER force status=STOPPED.
                }

                var decision = stopper.requestStopIfDue(
                        window.jobExecutionId(), window.softStopAt());
                windows.recordDecision(
                        window.windowId(), decision.name(), now);

            } catch (Exception ex) {
                // One failing record must not hide all other windows.
                log.error("Deadline control failed for window={}",
                        window.windowId(), ex);
                windows.alertControlFailure(
                        window.windowId(), ex.getClass().getSimpleName());
            }
        }
    }

    public record Window(
            String windowId,
            long jobExecutionId,
            Instant softStopAt,
            Instant hardDeadlineAt) {}

    public interface WindowStore {
        List<Window> findOpenWindows();
        void recordDecision(String id, String decision, Instant observedAt);
        void recordStopped(String id, Instant observedAt);
        void alertDeadlineRisk(String id, String observedStatus);
        void alertControlFailure(String id, String exceptionType);
    }
}
```

**This is a wiring illustration, not a production-ready controller:**

- `WindowStore` is an illustrative interface requiring a persistent implementation with **atomic updates/leases** when multiple control pods run.
- Add `@EnableScheduling` if scheduling is not enabled yet; `Clock` must be a valid bean.
- Status tracking must also close or escalate `FAILED`/`ABANDONED`/`UNKNOWN` executions instead of scanning them forever. Real control workflows must handle those terminal states.
- Do not fire a fresh alert every 15 seconds for the same incident; implement deduplication/cooldowns.
- Every API call can race with a worker completing; re-read status on any `CONCURRENT_STATE_CHANGE`.
- Target the `JobExecution` ID of **the exact active run**, never accidentally stopping a same-named job for another `businessDate`.
- Systems with thousands of windows need paging/locking/batching; `findOpenWindows()` must never perform an unbounded full-table scan.
- Calling `stop()` successfully followed by a failure in `recordDecision` can re-issue stop requests. The controller must be **idempotent** under that failure.

An administrative endpoint can also invoke `DeadlineStopService`, provided it audits reason, requester, window ID, `JobExecution` ID, and final observed outcome.

## 14. Network, JDBC, and External Processes: Timeouts Must Be Bounded

Spring Batch cannot observe a stop signal while code remains blocked inside:

- HTTP clients waiting on responses without timeouts;
- JDBC queries waiting indefinitely on locks or connections;
- subprocesses ignoring `SIGTERM` or blocking on stdio pipes;
- hung NFS/object-storage reads;
- queue consumers waiting long periods without checking stop flags.

### Timeouts Across Layers

| Layer | Configuration or Safeguard | Effect |
| --- | --- | --- |
| HTTP connect | Connection timeout | Prevents infinite hang during TCP/TLS handshake |
| HTTP request/read | Request timeout and cancellation protocol | Limits how long a worker stays blocked on a call |
| JDBC pool | Connection acquisition timeout | Prevents waiting forever for a pooled connection |
| JDBC query | `Statement.setQueryTimeout` / driver setting / DB statement timeout | Bounds query runtime; inspect transaction state afterward |
| DB lock | Database lock timeout | Avoids holding transactions waiting on locks too long |
| Transaction | Timeout supported by `PlatformTransactionManager` | Caps transaction duration; **does not guarantee immediate I/O interrupt** |
| Queue consumer | Receive timeout / poll interval | Gives opportunities to check stop/drain state |
| External command | Process timeout, graceful termination, kill policy after escalation | Prevents hanging forever on a child process |

**A timeout is not proof that side effects did not occur.** An HTTP payment POST may have committed on the server while only the response was lost. On stop/restart, require stable idempotency keys, status lookups, and reconciliation. Never cancel and immediately resend a POST with a new ID.

### Java `HttpClient` Example

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

// Illustrative fragment for a read-only GET.
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(java.net.URI.create(
                "https://rates.example.invalid/snapshots/2026-11-25"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

`rates.example.invalid` is a placeholder, not a real network call. The 2/3-second timeouts are illustrative. With multiple workers and stop SLAs, tune request timeouts, `retryLimit`, backoff, circuit breakers, and overall deadlines together.

### Avoid Holding Chunk Transactions Open During Backoff Sleeps

If a processor waits on slow HTTP calls while a chunk transaction is already open, DB connections and locks stay pinned. Sleeping for backoff inside that transaction extends resource holding even further. Review real transaction boundaries and consider:

- Performing GET enrichment against snapshots/caches before the write phase.
- Moving external side effects into an outbox.
- Bounded retries with jittered backoff and deadlines.
- Lowering concurrent workers when downstream is overloaded.

## 15. Graceful Stop in a Multi-Threaded Step

With a `TaskExecutor`, multiple chunks of **one `StepExecution`** run concurrently. A `JobExecution`-level stop request does not make all worker threads vanish immediately.

```mermaid
flowchart LR
    OP["JobOperator.stop(executionId)"] --> META[("JobRepository STOPPING")]
    META --> EX["TaskExecutor / multi-threaded Step"]
    EX --> A["Thread A: chunk COMMITTED"]
    EX --> B["Thread B: JDBC write running"]
    EX --> C["Thread C: HTTP lookup"]
    EX --> D["Thread D: queued task not started"]
    B --> FIN["Reaches safe point"]
    C --> FIN
    D --> FIN
    FIN --> STOPPED["Framework writes STOPPED<br/>after lifecycle ends"]
```

Items to verify:

1. **In-flight chunks:** Currently active chunks may commit or roll back before stopping. Never expect all of them to roll back.
2. **Pending tasks:** Executor queues may hold unstarted tasks; verify that no new tasks are accepted after soft-stop.
3. **Reader thread safety:** A step-scoped reader is not automatically per-thread in a multi-threaded step; checkpoints must remain valid under out-of-order execution.
4. **Writer thread safety:** Never use unsynchronized shared mutable buffers.
5. **Shared `StepExecution`:** Multiple chunks may update counters/context; rely on Batch infrastructure and proper extension points rather than mutating metadata from background threads.
6. **Stop latency:** Usually bounded by the tail latency of the slowest chunk or blocked I/O call.
7. **Pool sizing:** A DB pool smaller than worker concurrency slows stopping due to connection waits; monitor pending connections.

If you need independent range checkpoints and cleaner per-worker stopping, consider **partitioning** instead of scaling threads on a single step with shared reader/context.

## 16. Parallel Steps and Partitioning: One Job, Many Independent Transactions

### Parallel Flows

A job uses `split()` to run multiple steps concurrently. Each step/flow has its own transactions and state. When stop is requested:

- Flow A may already be `COMPLETED`.
- Flow B may be committing a chunk.
- Flow C may be retrying a database deadlock.
- The job aggregates final status along flow lifecycles—not by rolling back already-finished flows.

**Never** manually set `JobExecution.status=STOPPED` from a listener in Flow A while other flows are still running.

### Local Partitioning

The manager splits data into partitions. Each worker partition owns **its own `StepExecution` and `ExecutionContext`**.

```text
fileManager
    fileWorker:partition0000 → COMPLETED
    fileWorker:partition0001 → STARTED
    fileWorker:partition0002 → STARTED
    fileWorker:partition0003 → COMPLETED
```

When stop is requested, the manager/handler monitors workers and aggregates outcomes. Already-committed partitions are not undone simply because another partition has not reached its checkpoint yet.

- Partition names and file ranges must remain stable across restarts.
- Never change `gridSize` and reassign old checkpoints onto different data ranges.
- A worker may need to stop mid-file; `FlatFileItemReader`, `ItemStream`, and `ExecutionContext` must persist exact offsets.
- Writers must be idempotent because workers may replay some items after stop/restart.
- `DefaultStepExecutionAggregator` aggregates worker counters onto the manager; dashboards must not sum both manager and workers to double-count throughput.

### Remote Partitioning

The manager dispatches partition executions to other JVMs. `JobOperator.stop(...)` on the manager **does not kill remote processes** and does not replace heartbeats, leases, or worker cancellation.

If a remote worker misses the stop signal, it can keep writing outputs past the soft-stop. Implement a worker **drain/stop** protocol, partition ownership, fencing, and telemetry confirming zero in-flight business effects remain.

## 17. Remote Chunking: Stop Must Account for Queues, Replies, and ACKs

In remote chunking, the manager reads/splits chunks, sends `ChunkRequest`s, and waits for `ChunkResponse`s from workers over messaging.

```mermaid
sequenceDiagram
    participant C as Deadline Controller
    participant M as Chunk Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Business DB
    C->>M: STOP requested
    M->>Q: ChunkRequests may already be sent
    Q->>W: Deliver in-flight request
    W->>DB: Write business data
    DB-->>W: COMMIT
    Note over W,Q: Reply/ACK may be delayed or lost
    W-->>Q: Reply/ACK per transport contract
    Q-->>M: Correlated ChunkResponse
    M->>M: Observe status, checkpoint
```

This is a conceptual diagram; exact ACK/reply ordering depends on JMS/AMQP adapters, transactions, and listener containers.

**Distributed graceful stop requires at least:**

1. Stop reading/dispatching **new work** at the soft threshold via real manager/dispatcher controls.
2. Track/observe `inFlightChunkRequests`, queue depth, and outstanding replies.
3. Wait for or cleanly finish requests dispatched prior to stop.
4. Never ACK early before business commits and reply contracts are satisfied.
5. Maintain idempotent writers so broker redelivery never causes duplicates.
6. Bound timeouts and route poison messages to DLQs/quarantine.
7. Never declare the job operationally `STOPPED` just because manager status changed if old workers can still produce side effects.

A Spring Batch step's `retryLimit` does **not** cap broker redeliveries; to bound total drain time, account for middleware retry/redelivery policies too.

### Worker Committed, Reply Lost

After stop or restart, the broker may redeliver the same chunk. Unique business keys, processed-event ledgers, and reconciliation must prevent duplicate writes. Never use `JobExecution` ID as a business idempotency key, since restarts assign a new execution ID.

## 18. `SIGTERM`, Kubernetes `terminationGracePeriod`, and Graceful Stop

When Kubernetes or a VM asks a process to stop, the desired sequence is:

```text
Orchestrator requests stop/drain
→ Service stops accepting new work
→ Batch controller calls JobOperator.stop(...)
→ Framework reaches safe point, persists checkpoints, STOPPED
→ Service completes shutdown cleanly
→ If termination grace period expires, orchestrator may force kill
```

This is an **active workflow you must build**, not something that happens automatically just by setting a termination grace period.

### Do Not Rely on Shutdown Hooks to Stop and Wait Forever

JVM shutdown hooks have uncertain time and I/O reliability, especially under `kill -9`, OOM, host power loss, or connection pools already shutting down.

Better approach:

- Use an **external control plane** to request stop **before** rollouts or maintenance.
- Flip readiness to stop accepting new launches.
- Reserve drain time derived from p99 chunk and remote call durations.
- Issue stop and poll `STOPPING → STOPPED`.
- Terminate processes proactively only after verified stop.
- If the hard deadline passes, escalate via runbook rather than corrupting data by forcing metadata.

**`terminationGracePeriodSeconds`** must exceed expected drain latency if the app needs a chance to checkpoint. Still, an unbounded timeout or hung process is never guaranteed to finish; plan for sudden node loss as well.

### Does `JobRepository` Always Know When a Worker Died?

No. If a JVM is killed before metadata updates flush, `JobRepository` can still show `STARTED` after the process is gone. **Never call `stop()` repeatedly assuming it will flip to `STOPPED`.** Confirm the real process is dead, verify no workers remain in flight, reconcile side effects, and run version-appropriate recovery per operational policy.

## 19. Flow `stopAndRestart` vs. Runtime `JobOperator.stop`

Spring Batch 5.2 also provides `stopAndRestart(nextStep)` on the job flow builder:

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;

// Illustrates a DESIGNED stop point inside a job flow.
@Bean
Job twoWindowJob(
        JobRepository repository,
        Step prepareSnapshot,
        Step publishSnapshot) {

    return new JobBuilder("twoWindowJob", repository)
            .start(prepareSnapshot).on("COMPLETED")
                .stopAndRestart(publishSnapshot)
            .end()
            .build();
}
```

Meaning:

- When `prepareSnapshot` finishes with the matching `ExitStatus`, the job **stops along the defined flow transition**.
- Upon restarting the `JobInstance`, execution resumes at `publishSnapshot` per contract.
- Useful when work has **fixed stage boundaries**, e.g., ingesting raw data tonight and publishing tomorrow morning.
- It **does not** stop mid-chunk inside `prepareSnapshot` on a clock deadline.
- It does not require an external `JobOperator.stop` to pause at that flow boundary.

**Distinction:** `JobOperator.stop(executionId)` is a runtime command for an active `JobExecution`; `stopAndRestart` is a flow-control rule **between step transitions**. To stop before a hard deadline inside a long step, you need runtime stop/drain and bounded work units.

## 20. Restarting After Graceful Stop: Never Blindly Re-Run from Scratch

Once `JobExecution` transitions to `STOPPED`:

```java
long stoppedExecutionId = 9001L;

// Only after verifying workers stopped and checkpoints are valid.
long restartedExecutionId =
        jobOperator.restart(stoppedExecutionId);
```

Normally, Spring Batch creates a **new `JobExecution` on the same `JobInstance`** (same identifying `JobParameters`) on a valid restart:

```text
JobInstance = dailyImport(businessDate, immutableManifest)
    JobExecution 9001 → STARTED → STOPPING → STOPPED
    JobExecution 9002 → STARTED → COMPLETED
```

Preconditions to verify before restarting:

1. Job definition is still registered in `JobRegistry` and compatible with metadata.
2. Readers, snapshots, and manifests are **immutable**, with deterministic resource ordering.
3. `ExecutionContext`/checkpoints were persisted accurately for committed work.
4. Old workers are stopped and no unfenced in-flight messages remain.
5. Writers are idempotent against replayed chunks.
6. Any uncertain payment/email/API side effects are reconciled before replaying.
7. Job/steps are restartable per flow, not `COMPLETED` or `ABANDONED` in a way that blocks restart.
8. The next processing window receives a new deadline, **never** a fresh `JobInstance` via a random `run.id`.

### Committed Output Without a Persisted Checkpoint

If business outputs reside in a separate database from `JobRepository`, the process can crash after committing business rows but before flushing the metadata checkpoint. Restart can then re-read the same inputs. That is why writers require unique business keys and reconciliation rather than trusting `writeCount` or `STOPPED` status alone.

### Never Use `REQUIRES_NEW` to "Protect Checkpoints"

A writer opening `REQUIRES_NEW` per item can commit output outside the chunk transaction, causing restarts to replay already-committed items. Keep transaction boundaries clean; use outboxes and idempotency keys for non-DB side effects.

## 21. Deadline-Aware Scheduling Must Gate New Launches

Beyond stopping running jobs, the system must **reject new launches** when insufficient time remains to run or stop safely before the hard deadline.

Example:

```text
Business window       01:00 → 06:00
Observed p95 run time  2h 10m
Expected drain budget  6m

At 05:40 a new launch request arrives:
  Cannot assume completion before 06:00.
  Reject/defer or follow next-window catch-up policy.
```

An admission-control check might be:

\[
T_{\mathrm{now}} + T_{\mathrm{minimum\_useful\_work}}
  + B_{\mathrm{drain}} \le T_{\mathrm{hard}}
\]

However, **minimum useful work** is not always full job duration; depending on architecture, a long job may be allowed to run 10 minutes and stop cleanly with a checkpoint to resume in the next window. Define upfront:

- Is a single execution allowed to span multiple operational windows?
- How many items/files must finish per window to be worthwhile?
- Must the Step/Job reach `COMPLETED` before the business deadline, or merely guarantee **zero active side effects**?
- Is scheduler overlap blocked while a `JobInstance` is `STOPPING`?
- Who tracks backlogs and catch-up for skipped windows?

Never let the control plane generate a new `JobInstance` for the same snapshot just because the prior attempt did not finish.

## 22. Observability: Did It Stop, or Was Stop Only Requested?

Operations must track **two distinct timelines**:

- `stop_requested_at → stopped_observed_at`: framework reaction/stop latency.
- `soft_stop_at → hard_deadline_at`: drain budget allocated by the schedule.

Log example:

```text
event=BATCH_STOP_REQUESTED
jobName=dailyImport jobExecutionId=9001
windowId=import-2026-11-26
softStopAt=2026-11-26T05:54:00+07:00
hardDeadlineAt=2026-11-26T06:00:00+07:00
signalAccepted=true
statusAfterRequest=STOPPING

event=BATCH_STOP_CONFIRMED
jobExecutionId=9001
status=STOPPED
stopLatencyMs=112000
unfinishedPartitions=0
workerInFlightConfirmed=0
```

These fields are **illustrative structured logging examples**; Spring Batch does not emit this exact schema natively. Values like `unfinishedPartitions=0` must come from real worker/orchestrator state rather than inferring from `JobRepository` when remote workers have not acknowledged.

### Useful Metrics

| Suggested Metric | Meaning |
| --- | --- |
| `batch_stop_request_total` | Stop signals sent/received |
| `batch_stop_request_failure_total` | DB/control API errors or invalid stop requests |
| `batch_stop_latency_seconds` | Elapsed time from request to `STOPPED` |
| `batch_deadline_miss_total` | Hard deadline passed without confirmed stop |
| `batch_stopping_active` | Executions currently in `STOPPING` |
| `batch_inflight_chunks` | Active chunks in local workers |
| `batch_remote_inflight_requests` | Remote chunks awaiting final replies |
| `batch_checkpoint_age_seconds` | Age of last persisted checkpoint |
| `batch_transaction_rollback_total` | Rollbacks from errors or stop recovery |
| `batch_worker_stop_ack_total` | Worker stop/drain ACKs if supported by protocol |
| `batch_job_restart_total` | Restarts after stop/failure |
| `business_reconciliation_mismatch_total` | Source/output discrepancies after recovery |

Never put `jobExecutionId`, `stepExecutionId`, or `eventId` into high-cardinality Prometheus labels. Keep those in logs/traces; keep metric labels low-cardinality such as `jobName`, `stepName`, `status`, `workerRole`, and `outcome`.

### Alerts More Useful Than `stopLatency` Alone

- Past `softStopAt`, job is still `STARTED` with no stop request recorded.
- `STOPPING` exceeds the drain budget.
- Past `hardDeadlineAt` while workers are still writing outputs.
- Remote in-flight reply count stops dropping or queues keep admitting chunks.
- Job reached `STOPPED`, yet checkpoint/output reconciliation fails.
- Process died, metadata is stale `STARTED`, and restarts are rejected.
- Multiple control pods emit duplicate stop requests without auditing/deduplication.

## 23. Runbook When a Job Fails to Stop on Time

| Scenario | Inspection Step | Safe Action |
| --- | --- | --- |
| `stop()` returned true, status still `STARTED` | DB metadata, worker health, `JobOperator` wiring | Poll + alert; verify framework is still processing |
| `STOPPING` exceeds drain budget | Chunk duration, JDBC/HTTP timeouts, active workers | Block new work intake; investigate blocker |
| Worker stuck on HTTP | Request timeout, request type, side-effect state | Cancel per API contract; reconcile POST outcomes |
| Prolonged DB lock wait | Lock holder, query timeout, pool saturation | Investigate/reduce contention; never edit metadata directly |
| Remote partition ignores stop | Worker heartbeat, broker delivery/leases | Drain/fence or isolate worker per runbook |
| Broker keeps redelivering chunks | ACK policy, retry/backoff, DLQ | Enforce idempotency and transport controls |
| Job `COMPLETED` right at stop time | Stop raced with natural completion | Read terminal status; never force `STOPPED` |
| Job `FAILED` during `STOPPING` | Exception, rollback, or exhausted retries | Reconcile and evaluate restart |
| Process killed, status stays `STARTED` | Live process state, `JobRepository`, side effects | Controlled recovery; never guess metadata |
| Deadline passed while DB is committing | Business TX state, connection owner | Escalate per SLO; avoid blind kills creating unknown outcomes |
| Duplicate `JobExecution` at next window | Identifying params / overlap | Never mint `run.id`; choose restart or defer |
| Missing data after `STOPPED` | Reader checkpoints, pending remote chunks, skips | Quality gate / recovery before publishing |

### Recommended Procedure

1. **Identify the exact `JobExecution` ID**, business window, job/step/partition, and soft/hard timestamps.
2. Inspect `JobExplorer`, logs/metrics, and control table: was stop requested, accepted, and what is the current status?
3. Identify which workers/chunks are running and which transactions or external I/O calls are blocking.
4. Verify stop signals reach the right `JobOperator`/`JobRepository`/schema.
5. Halt launching or dispatching new work at scheduler and dispatcher layers.
6. Wait for checkpoints/transactions to settle within bounds, tracking real telemetry.
7. If overdue, escalate to on-call; weighing process kill, fencing, or temporary window extension requires **evaluating correctness vs. availability**.
8. After any kill/crash, confirm no old owner survives, inspect stale metadata, and check committed business effects.
9. Recover per version/ownership policy; never arbitrarily edit `BATCH_JOB_EXECUTION.STATUS`/`VERSION` or `BATCH_STEP_EXECUTION` with ad-hoc SQL.
10. Restart the exact `JobInstance` only when snapshots/checkpoints are valid, writers are idempotent, and business reconciliation passes.
11. Update runbooks with root causes of stop latency and plans to reduce p99 chunk/HTTP/DB waits.

**Never treat a hard deadline as a valid excuse to bypass idempotency or force `JobRepository` to `COMPLETED`.**

## 24. Common Design Mistakes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Calling `stop` only at 06:00 | Zero drain budget | Issue stop early based on p99 + safety margin |
| Treating stop accepted as stopped | False SLO reporting; workers still running | Poll `STOPPED` + track in-flight workers |
| `Thread.stop()` or immediate kill | Inconsistent checkpoints/transactions | Cooperative stop and procedural escalation |
| Custom tasklet running one 40-minute loop | Rare safe points | Split into bounded work units with `StoppableTasklet` |
| Unsynchronized/non-volatile boolean flag | Stop signal invisible across threads | Use `AtomicBoolean` or thread-safe signaling |
| Singleton tasklet retaining stop flag across runs | Next run halts immediately / false stops | Proper scope or lifecycle reset |
| Assuming `@StepScope` means per-thread | Shared reader not thread-safe | Partitioning or thread-safe reader |
| 30-minute worker GET timeout | Unbounded stop latency | Request timeouts and cancellation |
| Retrying timed-out POST with a new ID | Duplicate external side effects | Stable idempotency key / reconciliation |
| Assuming `STOPPED` rolls back entire job | Misunderstanding committed chunks | Checkpoints and business reconciliation |
| Controller minting new `run.id` after stop | Creates new `JobInstance` reprocessing from start | `restart(stoppedExecutionId)` when eligible |
| Parsing `getSummary` like a JSON schema | Brittle across upgrades | `JobExplorer` + typed DTOs |
| Assuming stopping manager stops remote workers | Workers still hold in-flight requests | Drain protocol, leases/fencing, ACKs |
| Every scheduler pod calling stop concurrently | Races, noisy logs and alerts | Leader / atomic control decisions |
| Skipping errors to hit deadline | Missing data yet `COMPLETED` | Quality gates / lifecycle-driven stop |
| Calling `abandon()` while job is alive | Blocks normal restart path | Abandon only via verified runbook |
| Editing metadata to "stop immediately" | Optimistic lock / restart corruption | No manual hacks; versioned recovery |
| Using `rollbackCount` as stop latency | Fails to measure in-flight drain | Instrument stop request and `STOPPED` timestamps |

## 25. Hands-On Labs and Fault Injection

**Lab A — Verify async `stop()`.** Build a chunk step with a deliberately slow writer. Call `JobOperator.stop(id)` mid-run; record when `true` returns vs. when `JobExplorer` observes `STOPPED`, and compare latency.

**Lab B — Two-milestone planning.** Given hard deadline 06:00, p99 chunk 30 s, p99 remote reply 40 s, p99 checkpoint 20 s, polling 15 s, and 3-minute safety margin, compute `T_stop` and explain why tail-risk margin is mandatory.

**Lab C — Tuning chunk size.** Compare `chunk(50)`, `chunk(200)`, and `chunk(1000)` under identical source/bandwidth; measure throughput, p99 chunk duration, and stop latency. Choose based on SLO rather than peak speed alone.

**Lab D — `StoppableTasklet`.** Implement a tasklet iterating 1,000 bounded work units with an `AtomicBoolean` flag. Signal stop mid-loop; confirm the worker sees the flag, calls `setTerminateOnly`, and starts no new units past the safe point.

**Lab E — Singleton stop flag bug.** Intentionally retain `true` on a singleton tasklet across executions; observe the second run stopping unexpectedly. Switch to proper scope/lifecycle and test restart.

**Lab F — HTTP timeout.** Mock an HTTP GET with a 30-second response delay; observe `STOPPING`. Add bounded request timeouts and measure stop latency; never blindly apply GET retry settings to payment POSTs.

**Lab G — Commit near stop.** Issue stop while the writer is committing a chunk. Inspect transaction outcome, `writeCount`, `commitCount`, actual output, and checkpoint. Never assume every item in the chunk rolled back.

**Lab H — Multi-threaded step.** Use a 4-thread pool where one chunk stalls on the DB. Issue stop; measure latency of the slowest chunk, pending executor tasks, and reader thread safety.

**Lab I — Local partitioning.** Four partitions: two `COMPLETED`, two running. Issue stop, inspect each `StepExecution`'s status/counters, then restart the same `JobInstance` against an immutable manifest.

**Lab J — Remote partitioning.** Manager sends stop yet one worker keeps running due to a missing cancel protocol. Design worker leases/drain/fencing and prove stale workers produce zero extra effects.

**Lab K — Remote chunking lost reply.** Worker commits to DB and loses the reply/ACK. Stop/restart the manager and let the broker redeliver. Idempotent writers and manager reconciliation must yield exact-once business output.

**Lab L — Scheduler downtime.** Shut down the control service right before `T_stop` and restart it afterward. It must detect **missed soft-stops**, issue stop immediately, and alert hard-deadline risk without waiting for the next cron cycle.

**Lab M — Multiple control pods.** Two pods both discover a `JobExecution` needing stop. Run the race and confirm `JobExecutionNotRunningException` is treated as a state transition rather than triggering a restart.

**Lab N — Restart in next window.** Job reaches `STOPPED` at 05:57; at 01:00 the next day call `restart(stoppedExecutionId)`. Confirm `JobInstance` ID stays unchanged, `JobExecution` ID is new, source snapshot is unchanged, and outputs have no duplicates.

**Lab O — Crash before checkpoint.** Kill a worker after business commit but before metadata update in a test environment. Reconcile via business event keys and restart idempotently.

**Lab P — Grace period.** Simulate orchestrator shutdown where `SIGTERM` grace period is shorter than p99 chunk duration. Observe stale `STARTED` metadata; move stop **earlier than deployment termination** and adjust drain budgets.

**Lab Q — `stopAndRestart`.** Build a flow with `prepare` and `publish` using `stopAndRestart(publish)`. Compare stopping at a flow boundary vs. `JobOperator.stop` mid-step.

**Lab R — SLA alerting.** Build a dashboard tracking `stop_requested_at`, `stopped_observed_at`, outstanding workers, and deadline misses. Alert when `STOPPING` exceeds budget.

**Lab S — On-call runbook.** Given a job left `STARTED` after `kill -9` with 80% of business outputs committed, write the step-by-step sequence for checking evidence, ownership, metadata, checkpoints, idempotency, and restart approval.

**Lab T — Quality gate.** Job becomes `STOPPED` with some partitions still incomplete. Ensure downstream publishing does not treat output as "ready" merely because 06:00 arrived; publish only when the job completes and business reconciliation passes.

### Production Acceptance Checklist

- [ ] Soft-stop threshold placed **before** hard deadline with drain budget grounded in real tail latency.
- [ ] `JobOperator.stop` called with the exact **`JobExecution` ID**, never `JobInstance`/`StepExecution` IDs.
- [ ] Boolean `true` never treated as confirmation that the job is `STOPPED`.
- [ ] `JobExplorer` polling and durable control-window persistence implemented.
- [ ] New jobs launched only when permitted by processing window/admission policies.
- [ ] Chunks/tasklets use bounded work units and I/O timeouts.
- [ ] `StoppableTasklet.stop()` uses thread-safe flags with zero stale state across executions.
- [ ] Readers/processors/writers are safe across stop and restart without checkpoint drift.
- [ ] Multi-threaded steps, parallel flows, and partitions observed at proper granularity.
- [ ] Remote workers/brokers implement dedicated drain, ACK/reply handling, and idempotency/reconciliation.
- [ ] `kill`/`SIGTERM` never used as the default substitute for cooperative stop.
- [ ] Stopped jobs never automatically mark business outputs ready to publish.
- [ ] Tested hard deadline misses, crashes, stale `STARTED`, and split-brain workers.
- [ ] Metrics track stop latency, in-flight work, checkpoint age, and quality gates.
- [ ] Metadata never manually edited to fake a `STOPPED` status.

## 26. Official References

- [Spring Batch 5.2 — Advanced Meta-Data Usage / Stopping a Job](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html)
- [Spring Batch 5.2.6 — JobOperator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html)
- [Spring Batch 5.2.6 — StoppableTasklet Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/tasklet/StoppableTasklet.html)
- [Spring Batch 5.2.6 — StepExecution Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html)
- [Spring Batch 5.2.6 — JobExplorer Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html)
- [Spring Batch 5.2 — Controlling Step Flow / stopAndRestart](https://docs.spring.io/spring-batch/reference/5.2/step/controlling-flow.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Step Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Java 17 — HttpClient and HttpRequest timeouts](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)

> **Version scope and verification:** Signatures for `JobOperator.stop(long)`, `JobExplorer.getJobExecution(Long)`, `StoppableTasklet.stop()`, `StepExecution.setTerminateOnly()`, and `stopAndRestart(...)` are described for **Spring Batch 5.2.x**. Spring Batch 6 introduces API changes—do not copy these examples to another version without checking its Javadoc. Java and SQL snippets are design skeletons requiring complete Job/Step wiring, control repositories, transaction managers, metadata schemas, RBAC, scheduler ownership, broker protocols, and integration tests. All durations and timeouts in this lesson are **illustrative assumptions**, not production benchmarks.

**Key Takeaway:** **Graceful stop before deadline** means proactively issuing `JobOperator.stop` **far enough ahead of the hard deadline** so chunks, tasklets, and remote workers reach safe stopping points. An accepted `stop()` **does not mean the job stopped**: poll until `STOPPED` and reconcile in-flight effects. Only restart the same `JobInstance` with immutable inputs and idempotent writers; across multiple threads, partitions, and remote messaging, also govern queue/worker ownership, timeouts, and committed business state. A strong stop mechanism does not try to "halt instantly at any cost", but instead **stops with proof, loses or duplicates zero records, and leaves enough time to recover**.
