# Tracking Running, Completed, Failed, and Cancelled States

## 1. Why Does a Pipeline Need Explicit Operational States?

In the **DATA_PROCESSING** module, a pipeline reads data, **normalizes, filters, transforms, joins, groups, and aggregates** using Java Collections and the Stream API. When deployed as batch, continuous event streams, or distributed jobs, the system must not only know **whether the result is right or wrong**, but also answer:

- Has the job been accepted and is **waiting to run**, or is it actually using CPU/I/O?
- Should a record that passed `filter` but has not yet passed `join` be considered completed?
- Did a task fail because of corrupt data, source I/O errors, or an overloaded executor?
- When a user sends a **cancel** request, has the program actually stopped, or has it only acknowledged the request?
- If the aggregated result is computed in memory but not yet written/committed to the sink, should it be considered successful?
- After a worker loses connectivity or a process dies, who determines whether the job is still running or stuck?

With only an `isRunning` flag, you cannot distinguish a job that has not started, failed, was cancelled, or finished. Conversely, a dashboard showing only a "succeeded" count without recording failures or cancel requests can create the illusion of a healthy system while data is being lost.

**Goal:** define meaningful states, manage state transitions properly, emit events/metrics for observability, and recover on failure. This is the foundation for **operations, data quality reconciliation, load shedding/throttling, and result verification**.

## 2. State Definitions and Completion Milestones

A common model for **one execution** (*run*) of a pipeline:

| State | Meaning | Is it terminal? |
| --- | --- | --- |
| `QUEUED` | Request accepted, processing not started; may be waiting for an executor or orchestrator | No |
| `RUNNING` | Worker has begun executing the assigned stage | No |
| `CANCEL_REQUESTED` | Cancellation request received, but full stop is not yet confirmed | No |
| `COMPLETED` | Met the **defined success criteria** for the run | Yes |
| `FAILED` | Run could not complete per contract and is marked failed | Yes |
| `CANCELLED` | Run is no longer processing and cancellation is confirmed per contract | Yes |

**Terminal states** are `COMPLETED`, `FAILED`, and `CANCELLED`. For a closed run, only **one** of these three outcomes is recorded.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker picks up job
    QUEUED --> CANCELLED: cancelled before running
    QUEUED --> FAILED: scheduling rejected / orchestration error
    RUNNING --> COMPLETED: result meets commit condition
    RUNNING --> FAILED: unrecoverable error
    RUNNING --> CANCEL_REQUESTED: cancel requested
    CANCEL_REQUESTED --> CANCELLED: worker stopped and confirmed
    CANCEL_REQUESTED --> FAILED: cancel could not complete / error confirmed
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

The diagram is an **illustrative state contract**, not a mandatory enum in Java or every framework. A system may add `VALIDATING`, `RETRY_WAIT`, `COMMITTING`, or `TIMED_OUT`; it must define whether those states are terminal and how they transition.

### Define "COMPLETED" at the Right Boundary

For example, a daily revenue aggregation batch consists of:

1. Successfully reading 10,000 rows.
2. Normalizing/filtering/grouping and computing results in RAM.
3. Writing results to the database.
4. Database confirming commit.
5. Recording the run as succeeded along with the output data version.

If the business contract requires the report to be **committed**, completing step 2 is **not enough** to call it `COMPLETED`. It is only `RESULT_READY` or "computed, awaiting publication." Success state must be tied to the **actual deliverable output**.

Conversely, for a Java function whose only job is returning `Map<String,Long>`, `COMPLETED` may be when the Future successfully returns the map. The two problems use different completion milestones, so metrics must explicitly state their scope.

## 3. State Transitions Must Have an Owner and Rules

No arbitrary thread should be allowed to call `state = COMPLETED` casually. Each state transition needs a **condition**, an **actor or component executing it**, a **timestamp**, and **supporting evidence**.

| State transition | Suggested condition | Responsible component |
| --- | --- | --- |
| Receive job → `QUEUED` | Request validated, job and identifier key recorded | Scheduler/API |
| `QUEUED → RUNNING` | Worker acquires valid ownership/lease | Scheduler/worker |
| `RUNNING → COMPLETED` | All required steps and output commit succeeded | Worker + commit layer |
| `RUNNING → FAILED` | Unrecoverable error per run policy | Worker/scheduler |
| `RUNNING → CANCEL_REQUESTED` | Valid cancel request, run not yet terminal | API/scheduler |
| `CANCEL_REQUESTED → CANCELLED` | No remaining work affects output, cleaned up per contract | Worker/scheduler |
| `QUEUED → CANCELLED` | Job removed from execution eligibility before running | Scheduler |

Three operational principles:

1. **Terminal is the final state of a given run:** do not change `FAILED` to `COMPLETED` after a retry without an explicit attempt model. If rerunning everything, create a new `attemptId` or a new run per policy.
2. **Atomic state transitions:** use synchronization locks, Compare-And-Set, or transactions on the metadata store to prevent cancelling and completing simultaneously.
3. **Result invariant:** `COMPLETED` is only marked when output satisfies the contract; an exception occurring after partial writes must be reconciled rather than silently marking success.

Across multiple workers, use a **version or fencing token**: a worker holding a stale lease must not be allowed to overwrite a newer state or commit results for an attempt that has already been superseded. System clocks can drift between machines; ownership decisions should rely on a consistent storage/lease mechanism, not merely comparing timestamps from two machines.

## 4. Distinguishing State, Progress, Health, and Outcome

The following four types of information should be observed separately:

| Information group | Answers | Examples |
| --- | --- | --- |
| **State/status** | Which phase is the run in, and what outcome did it end with? | `RUNNING`, `FAILED` |
| **Progress** | How many units have been processed compared to the plan? | 8,500/10,000 records, 17/20 partitions |
| **Health/liveness** | Is the worker still alive and making progress? | Heartbeat, last progress timestamp, lag |
| **Outcome/artifact** | Is the output valid and published yet? | 6 regional reports, checksum, commit ID |

A worker in state `RUNNING` is not necessarily **making progress**: it may be blocked on I/O, deadlocked, or waiting on a stuck partition. Continued heartbeats also do not prove forward processing progress.

Example:

```text
jobId: batch-2026-11-29
state: RUNNING
inputSeen: 8500
validRecords: 8420
rejectedRecords: 80
expectedRecords: 10000       (if source has a known count)
activePartitions: 2
lastProgressAt: 10:14:20Z
lastHeartbeatAt: 10:14:28Z
resultsCommitted: 0
```

**Do not assume percentage progress is always known in advance.** In streaming, sources can be unbounded. Even in batch reading multiple files, expected row count may be unknown or changing if the source is not frozen. In such cases, report processed record counts, watermarks/offsets, or finalized partitions rather than displaying an unfounded "87%".

## 5. Java 11 Example: Tracking Runs on ExecutorService

The following example uses **Java 11+ and plain JDK** to illustrate:

- A job is recorded as `QUEUED` and transitions to `RUNNING` when the worker starts.
- A successful run produces `COMPLETED` and aggregated revenue by region.
- A malformed CSV row produces `FAILED` with a sanitized error code.
- A job cancelled **before starting** transitions to `CANCELLED`.
- A cancel request while running transitions through `CANCEL_REQUESTED`, and the worker only confirms `CANCELLED` after exiting the processing loop.

The program has no external side effects: "commit" in the example assigns the result into the tracker object under a synchronization lock, **not a confirmed database or Kafka write**. In a real system, extend the success milestone to the contractually required publication step.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class PipelineStatusDemo {
    enum State {
        QUEUED, RUNNING, CANCEL_REQUESTED,
        COMPLETED, FAILED, CANCELLED
    }

    static boolean isTerminal(State s) {
        return s == State.COMPLETED
                || s == State.FAILED
                || s == State.CANCELLED;
    }

    static final class Snapshot {
        final String jobId;
        final State state;
        final long seen;
        final long accepted;
        final String failureCode;
        final Map<String, Long> result;

        Snapshot(String jobId, State state, long seen, long accepted,
                 String failureCode, Map<String, Long> result) {
            this.jobId = jobId;
            this.state = state;
            this.seen = seen;
            this.accepted = accepted;
            this.failureCode = failureCode;
            this.result = result;
        }

        @Override
        public String toString() {
            return "job=" + jobId + " state=" + state
                    + " seen=" + seen + " accepted=" + accepted
                    + " error=" + failureCode + " result=" + result;
        }
    }

    static final class TrackedJob implements Runnable {
        private final String jobId;
        private final List<String> rows;
        private final CountDownLatch terminated = new CountDownLatch(1);

        // Fields below are guarded by synchronized(this).
        private State state = State.QUEUED;
        private boolean cancelRequested;
        private Thread runner;
        private long seen;
        private long accepted;
        private String failureCode;
        private Map<String, Long> committed =
                Collections.emptyMap();

        TrackedJob(String jobId, List<String> rows) {
            this.jobId = jobId;
            this.rows = rows;
        }

        synchronized Snapshot snapshot() {
            return new Snapshot(jobId, state, seen, accepted,
                    failureCode, new TreeMap<>(committed));
        }

        synchronized boolean requestCancel() {
            if (isTerminal(state)) {
                return false; // Do not re-cancel a terminal run.
            }
            if (state == State.CANCEL_REQUESTED) {
                return true; // Request already recorded.
            }

            cancelRequested = true;
            if (state == State.QUEUED) {
                state = State.CANCELLED; // Processing not yet started.
                terminated.countDown();
            } else {
                state = State.CANCEL_REQUESTED;
                if (runner != null) {
                    runner.interrupt(); // Only a stop request.
                }
            }
            return true;
        }

        synchronized void markRejectedByExecutor() {
            if (state == State.QUEUED) {
                failureCode = "EXECUTOR_REJECTED";
                state = State.FAILED;
                terminated.countDown();
            }
        }

        private synchronized boolean shouldCancel() {
            return cancelRequested;
        }

        boolean awaitTerminal(long seconds) throws InterruptedException {
            return terminated.await(seconds, TimeUnit.SECONDS);
        }

        @Override
        public void run() {
            synchronized (this) {
                if (state != State.QUEUED) {
                    return; // Already cancelled or rejected before running.
                }
                state = State.RUNNING;
                runner = Thread.currentThread();
            }

            try {
                Map<String, Long> totals = new TreeMap<>();
                for (String row : rows) {
                    if (shouldCancel()
                            || Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException("Job cancellation requested");
                    }

                    synchronized (this) {
                        seen++;
                    }
                    String[] fields = row.split(",", -1);
                    if (fields.length != 2
                            || fields[0].trim().isEmpty()) {
                        throw new IllegalArgumentException("Invalid CSV");
                    }
                    String region = fields[0].trim()
                            .toUpperCase(Locale.ROOT);
                    long amount = Long.parseLong(fields[1].trim());
                    if (amount < 0) {
                        throw new IllegalArgumentException("Negative amount");
                    }
                    totals.merge(region, amount, Math::addExact);
                    synchronized (this) {
                        accepted++;
                    }
                }

                synchronized (this) {
                    if (cancelRequested) {
                        state = State.CANCELLED;
                    } else {
                        // Deliver result only when all data is valid.
                        committed = Collections.unmodifiableMap(
                                new TreeMap<>(totals));
                        state = State.COMPLETED;
                    }
                }
            } catch (InterruptedException ex) {
                synchronized (this) {
                    state = State.CANCELLED;
                }
                Thread.currentThread().interrupt();
            } catch (RuntimeException ex) {
                synchronized (this) {
                    if (cancelRequested) {
                        state = State.CANCELLED;
                    } else {
                        failureCode = "INVALID_DATA_OR_OVERFLOW";
                        state = State.FAILED;
                    }
                }
            } finally {
                synchronized (this) {
                    runner = null;
                }
                terminated.countDown();
            }
        }
    }

    static void schedule(ExecutorService executor, TrackedJob job) {
        try {
            executor.execute(job);
        } catch (RejectedExecutionException ex) {
            job.markRejectedByExecutor();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        TrackedJob ok = new TrackedJob("job-ok",
                Arrays.asList("HN,120", "HCM,80", "hn,30"));
        TrackedJob bad = new TrackedJob("job-bad",
                Arrays.asList("DN,40", "BROKEN"));
        TrackedJob stopped = new TrackedJob("job-cancelled",
                Arrays.asList("HN,999"));

        // Cancel before worker has a chance to run: predictable outcome.
        stopped.requestCancel();

        try {
            schedule(executor, ok);
            schedule(executor, bad);
            schedule(executor, stopped);

            if (!ok.awaitTerminal(5)
                    || !bad.awaitTerminal(5)
                    || !stopped.awaitTerminal(5)) {
                throw new IllegalStateException("Job not terminal");
            }
            System.out.println(ok.snapshot());
            System.out.println(bad.snapshot());
            System.out.println(stopped.snapshot());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Expected final states (output order follows `println` call order):

```text
job=job-ok state=COMPLETED seen=3 accepted=3 error=null result={HCM=80, HN=150}
job=job-bad state=FAILED seen=2 accepted=1 error=INVALID_DATA_OR_OVERFLOW result={}
job=job-cancelled state=CANCELLED seen=0 accepted=0 error=null result={}
```

### Details to Understand

1. Creating a `TrackedJob` only puts it in `QUEUED`. The worker transitions to `RUNNING` **inside `run()`**, not when `execute` is called.
2. `snapshot()` uses the same lock as updates to avoid reading half-updated state and counters. The `seen` counter represents records the worker started processing; `accepted` represents accepted records.
3. Aggregation is stored only in a local variable. On error or cancellation, `committed` remains an empty map. This avoids **publishing partial results in the example**, though it does not solve transactions with external sinks.
4. `requestCancel()` on a job still in `QUEUED` transitions directly to `CANCELLED`. The Runnable may remain in the executor queue, but when executed it exits immediately without processing records.
5. When `RUNNING`, a cancel request records `CANCEL_REQUESTED` and calls `interrupt()`. The worker checks the flag at each record boundary and confirms stoppage. A non-interruptible I/O call may not stop promptly; in real systems, timeouts/client-close mechanisms are also needed.
6. `markRejectedByExecutor()` ensures jobs that cannot be submitted to the executor are not left indefinitely in `QUEUED`. For systems with admission retries, state and reason must reflect actual policy.
7. This is an **in-RAM tracker**, not surviving restarts. When a process is terminated unexpectedly, encounters a severe `Error`, or has tasks drained from the queue on shutdown, state may not update as expected; a durable state store and reconciliation mechanism are needed in production.

The example prioritizes illustrating **state transitions**; synchronizing per record can hurt throughput. In real services, progress is typically collected via thread-safe counters and snapshotted periodically, or checkpointed by batch/partition to avoid lock contention.

## 6. Combining with CompletableFuture: Future Completion Is Not Necessarily Business Completion

`CompletableFuture` has basic completion states: completed normally, completed exceptionally, or cancelled. You can use `isDone()`, `isCompletedExceptionally()`, and `isCancelled()` to **observe the Future**, but this is not a complete model of a **multi-stage pipeline**.

```java
CompletableFuture<Map<String, Long>> future =
        CompletableFuture.supplyAsync(
                () -> loadAndAggregate(source),
                cpuExecutor
        );

future.whenComplete((result, error) -> {
    if (error == null) {
        // Computation finished; sink may not have committed yet.
        recordStageOutcome("aggregate", "success");
    } else {
        recordStageOutcome("aggregate", "error");
    }
});
```

Functions `loadAndAggregate`, `recordStageOutcome`, and variables `source` and `cpuExecutor` are hypothetical components to illustrate the API, not a standalone runnable program. If the next step needs to **write results asynchronously**, chain them into a stage:

```java
CompletableFuture<CommitReceipt> completePipeline =
        loadFuture
                .thenApplyAsync(this::aggregate, cpuExecutor)
                .thenCompose(result -> sink.writeAsync(result));
```

Here `loadFuture` and `sink` are already-initialized components in the application; `sink.writeAsync(...)` must return a Future that only completes upon reaching the defined **write/ack** boundary. Then success of `completePipeline` carries stronger meaning than success of aggregation alone.

### What Must Not Be Inferred from a Future

- `future.isDone() == true` only means the Future finished in some way, **not synonymous with success**.
- `future.isCompletedExceptionally()` can be true for cancellation as well; also check `isCancelled()` when classifying.
- `join()` and `get()` can block the calling thread until a result is ready. Place them at appropriate orchestration boundaries, not blocking CPU workers on I/O unfavorably.
- `orTimeout(...)` completes the Future exceptionally upon timeout, but **does not guarantee the background I/O task has stopped**.
- `CompletableFuture.cancel(true)` marks the Future cancelled per the Future contract; in `CompletableFuture`'s implementation, the `mayInterruptIfRunning` flag **does not interrupt the running task**. Do not take Future reporting cancelled as proof that source/sink operations have ceased.

Therefore, if an application needs to clearly display `CANCEL_REQUESTED` and `CANCELLED`, implement an explicit cooperative orchestration/cancellation model; do not simply copy `CompletableFuture` flags onto the dashboard.

## 7. Cancellation, Timeouts, and Partial Termination

### Cancellation Is a Process, Not a Single Call

A safe cancel request can go through these steps:

1. Authorize cancel permission, verify the run is not yet terminal; record the request with `requestId`.
2. Atomically transition `RUNNING → CANCEL_REQUESTED`.
3. Stop fetching new input or assigning partitions; signal workers to cancel via flag, interrupt, cancellation token, or corresponding API.
4. Wait for workers to reach safe points, release I/O resources, and close open transactions.
5. Decide how to handle **already-committed output**: keep, mark partial, or execute rollback/compensating actions per contract.
6. Confirm `CANCELLED` when stop conditions are met; if confirmation cannot be obtained, continue alerting or transition to another state per policy.

**A result already committed by the database cannot be "cancelled" by interrupting a Java thread.** If a job produced a partial report before cancellation, clearly record which results exist and which cleanup ran. Never silently record `CANCELLED` and assume data automatically reverted.

### Timeout Does Not Equal Successful Cancellation

| Scenario | Observable fact | State/metric that should be reflected |
| --- | --- | --- |
| `Future.get(5, SECONDS)` times out | Calling thread stops waiting; background work may still be running | Timeout of **the wait**, does not automatically mark job cancelled |
| HTTP client timeout | One request failed/timed out; external server may have executed side effects | I/O stage error/timeout, requires reconciling sink state |
| `CompletableFuture.orTimeout` | Future completes exceptionally | Does not assert underlying task was interrupted |
| User sends cancel | Cancellation request exists | `CANCEL_REQUESTED` until outcome is verified |
| Worker actually stops, output handled per contract | Cancellation workflow finished | `CANCELLED` |

You may expose `TIMED_OUT` as a separate terminal state if desired, but you must define clearly: does it only mean **deadline exceeded** or **cleanly stopped**? Otherwise, use `FAILED` with `failureCode=DEADLINE_EXCEEDED` and separate the stop/cleanup process where appropriate.

## 8. Retries: Distinguishing a Job from Attempts

Retries often skew metrics if only a single state is tracked.

Example:

```text
jobId = revenue-day-2026-11-29
attempt-1: RUNNING -> FAILED       (DB timeout)
attempt-2: QUEUED -> RUNNING -> COMPLETED
final job: COMPLETED               (per workflow retry policy)
```

Do not overwrite `attempt-1`'s record from `FAILED` to `COMPLETED`: doing so erases failure history and makes the failure rate chart appear lower than reality.

A data model:

| Entity | Key | State, meaning |
| --- | --- | --- |
| **Logical job** | `jobId` | Business goal; may be retried across multiple attempts |
| **Run** | `runId` | An orchestrated execution session; convention may separate or merge with job |
| **Attempt** | `(runId, attemptNo)` | An actual execution attempt, with its own timestamps, worker, error, and state |
| **Stage/partition attempt** | `(runId, stageId, partitionId, attemptNo)` | Individual slice of work in a distributed system |

With a retry model, define the overall policy:

- When an attempt fails but retries remain permitted, the logical job can be `RETRY_WAIT` or `RUNNING` by design, **not necessarily `FAILED`**.
- Only when retries are exhausted and the contract can no longer be met does the logical job become `FAILED`.
- If an attempt wrote partial output, retries must use transactions, upserts, idempotency keys, or reconciliation to avoid double counting.
- If a job has already succeeded, an intentional recompute request must create a **new run with a distinct identity**, rather than silently rewriting the old run's history.

## 9. State Metrics: Gauges, Counters, Histograms

A well-instrumented observability setup usually combines:

| Metric type | Example | Purpose |
| --- | --- | --- |
| **Gauge** | `jobs_in_state{state="RUNNING"}` | Number of jobs currently in each state |
| **Counter** | `job_transitions_total{to="COMPLETED"}` | Confirmed state transitions over time |
| **Counter** | `job_attempts_total{outcome="FAILED"}` | Track failed attempts, including retried ones |
| **Counter** | `records_handled_total` | Number of records processed per contract |
| **Counter** | `records_rejected_total{reason="INVALID_SCHEMA"}` | Failed records grouped by category |
| **Histogram** | `job_duration_seconds` | Duration of each run, from which percentiles are derived |
| **Histogram** | `stage_duration_seconds{stage="join"}` | Duration per stage |
| **Gauge** | `last_progress_age_seconds` | Elapsed time since the latest progress |
| **Gauge** | `queue_depth`, `consumer_lag` | Detect queued/backlogged work |

The names above are **design suggestions**, not metrics built into the JDK. Define exact increment/decrement semantics, state labels, and per-service aggregation levels.

### Invariants for Verifying State Metrics

If every job has exactly one state in a consistent snapshot:

\[
\text{all jobs} =
\text{QUEUED} + \text{RUNNING} +
\text{CANCEL\_REQUESTED} +
\text{COMPLETED} + \text{FAILED} + \text{CANCELLED}
\]

If counts are pulled across multiple database shards or snapshots taken at different times, temporary discrepancies may appear; do not treat the formula above as an instantaneous guarantee without a consistent snapshot.

A terminal run is counted only once:

\[
\text{terminal runs} =
\text{completed runs} +
\text{failed runs} +
\text{cancelled runs}
\]

**Do not mix attempt counts with logical job counts.** A job retried 3 times may have 2 failed attempts and 1 succeeded attempt, yet ultimately has only **one succeeded job**.

### Caveats with Counters on Restarts and Retries

- In-memory counters reset on process restart; dashboards must handle resets properly when computing `rate`.
- If duplicate state events are emitted on retry, event-consuming counters can increment twice unless deduplicated by `transitionId` or state key.
- Event-driven `+1/-1` state gauges can drift if an event is dropped; periodically reconcile against the durable job store.
- Do not put `jobId`, `orderId`, or email as **labels on metric series**, because high cardinality blows up metrics and risks exposing data. Use appropriately access-controlled logs/tracing to inspect individual runs.

## 10. Structured Logs, Tracing, and Audit Trails

Metrics tell you **how many** jobs failed; logs and traces help answer **which job, where, and why**.

A state transition event should contain fields such as:

```json
{
  "eventType": "pipeline.state_changed",
  "runId": "batch-2026-11-29-03",
  "attemptId": "attempt-2",
  "transitionId": "transition-000184",
  "previousState": "RUNNING",
  "newState": "FAILED",
  "stage": "aggregate-by-region",
  "timestamp": "2026-11-29T10:05:00Z",
  "failureCode": "INVALID_INPUT",
  "inputRecordsSeen": 470,
  "inputRecordsAccepted": 469,
  "outputCommitId": null,
  "traceId": "trace-reference-example"
}
```

This is **illustrative data**, not a real event. `runId` and `traceId` must be managed according to security and correlation contracts; do not copy raw payloads, access tokens, emails, addresses, or sensitive customer data into logs.

Useful practices:

1. Every transition has a **timestamp**, `from/to`, `runId`, `attemptId`, `stage`, and a **standardized error code**; store deeper technical error details in an appropriately restricted location.
2. Traces show spans `read-source`, `normalize`, `filter`, `join`, `aggregate`, `publish`, with success/failure markers for each stage.
3. Use correlation IDs to follow a job across API, scheduler, worker, and sink; do not assume all stages run on the same thread or JVM.
4. Set retention policies, log read permissions, PII protection, and label/attribute limits. An alert sent to on-call teams should not contain raw failing record payloads.
5. If strict auditing is required, store state transition history in an append-only log or version-controlled store; updating only the current state row cannot fully replace an audit trail.

**Note:** a trace ending "successfully" at the aggregation step does not prove the sink committed. For end-to-end observability, continue the trace through the publication span and define the success milestone explicitly.

## 11. Batch, Streaming, and Distributed Systems Observe State Differently

### Finite Batch

Batch has a relatively clear endpoint, e.g., processing 100 CSV files. You can measure:

- Total files received, running, completed, failed, or cancelled.
- Source record counts, valid/rejected counts, post-join counts, and group totals.
- Per-stage duration and end-to-end duration.
- Number of partitions/files committed; failed files requiring retry or quarantine.

However, "processed 100/100 files" **does not equal `COMPLETED`** if results have not yet been published. You may add `COMMITTING` or `VERIFYING` if the job includes an output verification step.

### Continuous Streaming

A streaming application **can run indefinitely** and remain `RUNNING` for months. Do not judge it "not successful" merely because it never reaches `COMPLETED`. Track instead:

- **Application health**: liveness, restart count, task failures, last checkpoint.
- **Data progress**: consumer lag, offsets/watermarks, event throughput over time, last progress timestamp.
- **Window state**: open, holding late events, finalized, published, or corrected.
- **Output status**: intermediate updates and final outputs confirmed by the sink.
- **Resources**: state size, queue depth, backpressure, memory, I/O.

A `CANCEL_REQUESTED` for a streaming job must clarify whether to **stop consuming while saving a checkpoint** or **discard all state**. These two actions differ in recoverability and require corresponding permissions/approvals.

### Distributed Processing

The driver/scheduler can hold **logical job** state while each executor holds **task/partition attempt** state. A task failing and retrying **does not necessarily fail the overall job**. You can observe:

- Counts of `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, and `CANCELLED` tasks/partitions in each stage.
- Retry counts, hot partitions, shuffle duration, hung tasks, and stragglers.
- Progress by **unique committed partitions**, not summing record counts across retried attempts.
- Leases, fencing tokens, worker heartbeats, and checkpoint data for recovery.

If a job has 10 partitions and one partition retries 3 times, do not report "12/10 partitions completed" by summing attempts. Track **10 logical partitions** separately from attempt counts, and only increment completed partitions when a valid result has been accepted for that partition.

## 12. Detecting Stuck Jobs, Dead Workers, and Orphaned States

A common operational issue: the state store records `RUNNING` while the worker died before recording `FAILED`. The in-RAM model in section 5 cannot resolve this on its own.

A coordinator can persist:

```text
runId
state
attemptNo
ownerWorkerId
leaseVersion
leaseExpiresAt
lastHeartbeatAt
lastProgressAt
recordsHandled
lastCommittedOffsetOrBatch
outputCommitId
failureCode
updatedAt
```

Periodic reconciliation workflow:

1. Find `RUNNING` or `CANCEL_REQUESTED` jobs whose lease expired or whose lack of progress exceeds a threshold.
2. Check worker, source, and sink status where possible; distinguish legitimate slow I/O from a dead worker.
3. Use a conditional update on `runId + attemptNo + leaseVersion` to claim coordination authority and prevent the old worker from overwriting.
4. Per policy, create a **new attempt**, mark failed, or place in **verifying** state—do not automatically conclude every silent job is dead.
5. Reconcile output/checkpoints before retrying to prevent duplicate writes or data loss.
6. Audit the decision event and alert if state cannot be clarified.

**Heartbeat is not progress.** A worker can keep sending heartbeats while deadlocked on a lock. Therefore monitor `lastHeartbeatAt`, `lastProgressAt`, job age, queue wait time, and I/O ack wait duration together.

### Actionable Alerts

| Observed condition | Possible causes | Initial action |
| --- | --- | --- |
| Job `QUEUED` too long | Executor/queue full, scheduler not dispatching | Check queue depth, rejections, workers |
| `RUNNING` with unchanged progress | Blocking I/O, deadlock, hot partition, data skew | Inspect traces, thread dumps/relevant metrics, check lease |
| Rising `FAILED` rate | Bad data, DB/API outage, schema drift | Group by `failureCode` and stage |
| Prolonged `CANCEL_REQUESTED` | Uncooperative worker, I/O timeout not reached | Check cancellation hooks, deadlines, and cleanup |
| `COMPLETED` yet output invisible | Misdefined completion milestone or sink/index lag | Check commit receipt, sink visibility |
| Attempts rising rapidly without terminal job | Retry loop, rate limit, missing backoff | Cap retries, apply backpressure, dead-letter |
| State gauge disagrees with job registry | Lost/duplicate state events, snapshot skew | Reconcile and cross-check transition IDs |

Alert thresholds must be tied to SLAs and expected job durations. A multi-terabyte batch aggregation may legitimately run for hours, whereas a 5-minute reporting job stalled for 20 minutes is abnormal.

## 13. Testing State Transitions and Verifying Correctness

### 13.1. Scenario Matrix

| Case | Expected state | What to verify |
| --- | --- | --- |
| Valid job, sink commit succeeded | `COMPLETED` | Correct result, real commit ID if required by contract |
| Malformed data, cannot continue | `FAILED` | Error code, processed count, invalid results not published |
| Cancelled while queued | `CANCELLED` | No data processed; no success reported |
| Cancelled while running | `CANCEL_REQUESTED → CANCELLED` if stoppable | Worker checks flag, cleans up, partial output verified |
| Cancelled after completion | Remains `COMPLETED` | API rejects/does not alter terminal state |
| Worker hits I/O timeout | Per retry/failed policy | Do not conflate wait timeout with cancellation |
| Executor rejects submission | `FAILED` or `RETRY_WAIT` per contract | Job not left stuck in `QUEUED` |
| Attempt 1 fails, attempt 2 succeeds | Logical job succeeds, attempt 1 stays failed | Retry history preserved |
| Worker dies mid-write | Verifying then retry/fail per policy | Idempotency, checkpoint, no false success |
| Concurrent cancel requests | Only one terminal outcome | Atomic and idempotent state transitions |

### 13.2. Test Invariants

For a given run:

1. **No invalid jumps:** a run cannot have both `COMPLETED` and `FAILED` as final states.
2. **Stable terminal states:** once terminal, late cancel requests or callbacks cannot alter the old run's outcome.
3. **No double counting:** `createdRuns = activeRuns + terminalRuns` on a consistent snapshot; terminal outcome counts do not overlap.
4. **Progress never silently regresses:** accepted record count can rise within an attempt; on retry, have explicit reset rules or use a new attempt rather than mixing counters improperly.
5. **Correct business result:** when `COMPLETED`, group totals equal the sum of finalized valid records, under assumptions of no duplicates and no overflow.
6. **Observable cancellation:** if `requestCancel` returns accepted, the system must not ignore it without appropriate state/audit feedback.
7. **Accurate success milestone:** when durable output is required, `COMPLETED` must be tied to the commit outcome, not just submitting the write call.

To test races between **cancel** and **complete**, use `CountDownLatch` or deterministic execution scheduling in tests to pause the worker at a known point, send cancel from another thread, and then resume. Do not rely on `Thread.sleep(100)` as the sole way to create races: tests easily become flaky across fast/slow machines.

### 13.3. Fault Injection and Recovery Tests

- Interrupt worker between reading and `groupingBy`: run must not be published as completed with missing data.
- Make sink return timeout after writing: reconcile rather than blindly retrying and writing twice.
- Fail a partition and rerun it: completed logical partition count must not exceed total partitions.
- Slow down checkpoints or delay source data: do not consider a streaming job failed solely because progress waits for watermark per policy.
- Send multiple concurrent cancel commands: only one terminal outcome occurs.
- Restart scheduler while metadata store records `RUNNING`: reconciliation must detect the ownerless attempt and handle it per lease policy.

Per STEP 4, the examples and test plans here serve as learning material; specialized/integration QA will be performed during the corresponding evaluation phase.

## 14. Pre-Operation Pipeline Checklist

1. **Finite state model:** `QUEUED`, `RUNNING`, cancel requested, three terminal outcomes, and transition rules.
2. **Clear `COMPLETED` milestone:** computation done, output written, or committed and verified? Pick one contract.
3. **Do not equate progress with status:** track completed records/partitions/windows and heartbeats separately.
4. **Ownership and atomic transitions:** prevent races among workers, scheduler, cancellations, and retries.
5. **Cooperative timeouts/cancellations:** distinguish cancel request, cancelled Future, stopped worker, and side-effect cleanup.
6. **Separate job/run/attempt/stage:** preserve failure history, retries, and partition attempts for accurate metrics.
7. **Metrics, logs, traces, audits:** state counts, durations, error codes, lag, queues, checkpoints, and commit receipts.
8. **Reconciliation:** handle orphaned `RUNNING` jobs when workers or schedulers die; do not trust in-RAM flags as durable.
9. **Output reconciliation:** verify `count`, totals, rejected count, committed output, and idempotency on retry.
10. **Failure testing:** executor rejection, data errors, slow I/O, timeouts, mid-run cancellation, restarts, partial commits, and slow distributed tasks.

**Takeaway:** a `RUNNING` status does not prove a pipeline is making progress; `COMPLETED` is only meaningful when it satisfies the right **success boundary**; `FAILED` must preserve its cause; and `CANCEL_REQUESTED` is **not** `CANCELLED`. Tracking state, progress, errors, cancel requests, and published outcomes as distinct dimensions is essential for operating DATA_PROCESSING pipelines verifiably.
