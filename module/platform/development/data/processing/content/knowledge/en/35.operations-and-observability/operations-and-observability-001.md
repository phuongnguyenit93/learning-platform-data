# Job, Run, Partition, and Stage Identifiers

## 1. Why Does Pipeline Observability Need a Unified Identifier System?

In the **DATA_PROCESSING** module, a pipeline can read sources, normalize, filter, transform, join, group, aggregate, and write to sinks. With Java Collections and the Stream API, steps often run inside a single process; with batch, streaming, or distributed processing, the same job can be scheduled multiple times, split into multiple partitions, have some tasks retried, and encounter late data.

When a revenue total is off or a pipeline slows down, the operator's first question is rarely "where is the error log?" but rather:

- **Which job** is processing the data?
- **Which execution run** produced this result?
- **Which stage** corrupted the data, became a bottleneck, or raised an error?
- **Which partition** and which attempt actually processed the record?
- Which source event did a failed record come from, which window did it belong to, and was it replayed?

If logs only record `Processing failed`, operators cannot trace the root cause across millions of events. If every metric attaches a random ID, the monitoring system can be overwhelmed by too many time series. The solution is to **design identifiers with clear scope, lifecycle, parent-child relationships, and usage rules**.

This lesson belongs to the **Operations and Observability** section: it focuses on how to define and link IDs to inspect, operate, and trace DATA_PROCESSING pipelines. IDs are the foundation for logs, metrics, traces, error handling, and reruns; adding IDs **does not by itself guarantee** correctness, deduplication, or exactly-once semantics.

### Learning Objectives

After this lesson, learners can:

1. Distinguish `job_id`, `run_id`, `run_attempt`, `stage_id`, `partition_id`, and `task_attempt`.
2. Design identifiers for source events, business windows, output records, and lineage trails.
3. Put properly scoped IDs into structured logs, metrics, and distributed traces.
4. Analyze retries, restarts, replays, backfills, and partition count changes without confusing reprocessed events with new events.
5. Write Java 17 code to propagate identifier context across filtering, transformation, and aggregation steps.
6. Build inspection rules to investigate bottlenecks, data errors, and result discrepancies.

## 2. Identifier Structure of a Pipeline

For example, a periodic system that aggregates daily payments has a stable job name `daily-paid-revenue`. Business date `2026-11-28` can be processed across multiple runs due to test runs, backfills, or reruns after failures.

```text
Job: daily-paid-revenue
|
+-- Run: 1d2f...-a81c              (business_date = 2026-11-28)
|   |
|   +-- Stage: read-orders
|   |   +-- Partition: 0, attempt 1
|   |   +-- Partition: 1, attempt 1
|   |
|   +-- Stage: normalize-orders
|   |   +-- Partition: 0, attempt 1
|   |   +-- Partition: 1, attempt 1 -> attempt 2 (retry)
|   |
|   +-- Stage: aggregate-by-day
|   |   +-- Partition: 0, attempt 1
|   |
|   +-- Stage: write-report
|       +-- Partition: 0, attempt 1
|
+-- Run: 9b40...-57d2              (same business_date; backfill)
    +-- Corresponding stages/partitions/task attempts
```

The structure above means:

- **Job** identifies a logical job across multiple runs.
- **Run** identifies a specific execution of a job.
- **Stage** identifies a processing step in the job plan.
- **Partition** identifies a slice of data/work belonging to a stage, under the current partitioning scheme.
- **Attempt** identifies a retry of the same run or task.
- **Business date** identifies the **data interval to be computed**, not an execution ID.

For long-running streaming, a "run" may correspond to a continuous execution session from start to stop or a session managed by the orchestrator. Depending on the engine, a restart may create a new run or a new attempt within the old run. The ID contract should **explicitly state the organization's interpretation**, rather than assuming every framework follows the same rules.

## 3. ID Dictionary and Uniqueness Scope

| Field | What does it identify? | Uniqueness scope / lifecycle | Example |
|---|---|---|---|
| `environment` | Execution environment | Per system/cluster | `prod` |
| `job_id` | Stable logical job | Unique within an appropriate namespace | `daily-paid-revenue` |
| `run_id` | One execution of a job | Unique across runs within system scope | UUID |
| `run_attempt` | Retry at the run level | Within the same `run_id` per orchestration convention | `1`, `2` |
| `pipeline_version` | Version of code/processing rule configuration | Per release or artifact | `git:4e9a0d2` |
| `stage_id` | Step in the DAG/execution plan | Stable within the pipeline/version definition | `normalize` |
| `partition_id` | One slice of work of a stage | Only meaningful within run + stage + partition scheme | `3` |
| `partition_epoch` | Version of the partitioning scheme during resharding | Per orchestrator | `2` |
| `task_attempt` | Processing attempt for a task/partition | Within run + stage + partition + epoch | `2` |
| `task_execution_id` | One physical execution of a task | Unique to distinguish worker/retry | UUID |
| `source_event_id` | Logical source event | Per source identifier contract | `evt-000128` |
| `source_partition`, `source_offset` | Position in the source log | Per source topic/stream and partition | `orders/2/804` |
| `logical_date` or `window_id` | Business data interval | Per schedule/window with clearly defined timezone | `2026-11-28` |
| `trace_id`, `span_id` | Observed flow and segment in distributed tracing | Per trace/span, usually generated during observation | Tracer-generated ID |

**Not every ID needs to appear in every record.** A sequential Java program may only need `job_id`, `run_id`, `stage_id`, and `source_event_id`; partition/task IDs can be `0` or not applicable. With distributed workers, missing partition and attempt make investigating load skew or retry failures very difficult.

### 3.1. Distinguishing Stable Identity from Execution Identity

For example, `daily-paid-revenue` is a **logical job**. When upgrading code from `v1` to `v2`, you normally keep `job_id` unchanged and record `pipeline_version` separately. If you rename the job on every deployment, dashboards and operational history become hard to correlate.

`run_id` changes when a new run is created. The same business date can have multiple `run_id`s:

| `job_id` | `logical_date` | `run_id` | `run_attempt` | Reason |
|---|---|---|---:|---|
| daily-paid-revenue | 2026-11-28 | run-A | 1 | Daily schedule |
| daily-paid-revenue | 2026-11-28 | run-A | 2 | Retry within the same run per convention |
| daily-paid-revenue | 2026-11-28 | run-B | 1 | Backfill to fix report |

If the scheduler always creates a new run on retry, also record `parent_run_id`, `retry_of_run_id`, or `execution_group_id` to preserve the relationship. **Do not force external tools to conform to an imaginary ID model**; build a clear mapping layer from scheduler IDs to internal conventions.

### 3.2. Composite Identifier Keys Must Include Scope

`partition_id=3` by itself does not identify a task. A task needs to distinguish at least:

```text
(environment, job_id, run_id, run_attempt,
 stage_id, partition_epoch, partition_id, task_attempt)
```

If the scheduler generates a globally unique `task_execution_id`, you can use it as a direct lookup key while the fields above define context. UUID-format IDs reduce collision risk, but relationships must still be stored and validated: **a random UUID does not tell you which job a task belongs to**.

You should separate **logical ID** from **physical location**. Worker `worker-7`, hostname, or container ID can change after restarts or autoscaling. They are useful deployment information for diagnostics, and should not be used as the stable identity of a data slice.

## 4. Rules for Generating and Propagating IDs

### 4.1. Generate IDs at Appropriate Boundaries

- `job_id`: assigned when defining the job, kept stable within a namespace.
- `run_id`: assigned once when the scheduled run is initialized; written to run metadata before starting task distribution.
- `run_attempt`: incremented when rerunning a session per orchestration policy, rather than creating a new run inside individual methods.
- `stage_id`: named after a meaningful step such as `read-orders`, `normalize`, `join-catalog`, `aggregate-revenue`, `write-report`.
- `partition_id`: assigned by the work-splitting plan; interpreted together with `stage_id` and `partition_epoch`.
- `task_attempt`: incremented when retrying the same task; an attempt needs a success/failure status.
- `source_event_id`: taken from the source contract or a stable event identifier; do not replace it with a new UUID each time the same event is reread.

If UUID-format IDs are needed, Java 17 provides `UUID.randomUUID()`. For time-sortable IDs such as ULID/supported UUID versions, choose a library/standard with a real, tested implementation—do not build strings manually by concatenating timestamps and unsynchronized counters.

### 4.2. Propagate Context Through Explicit APIs

Passing immutable context objects through stages makes code easier to test and reduces the risk of forgetting IDs. In asynchronous processing, do not rely solely on global variables or `ThreadLocal`: the same event may resume on a different thread, and thread pools reuse threads across jobs.

Example structure:

```text
RunContext(jobId, runId, runAttempt, pipelineVersion, logicalDate)
     |
     +-- TaskContext(stageId, partitionEpoch, partitionId, taskAttempt)
           |
           +-- RecordContext(sourceEventId, sourcePosition)
```

When moving from `normalize` to `aggregate`, keep `run_id` but change `stage_id`, and `partition_id` may also change because data is shuffled/repartitioned. When retrying a task, keep `run_id`/`stage_id`/logical partition and change `task_attempt`. When a backfill creates a new run, keep the business date but change `run_id`.

## 5. Partition Identifiers: Do Not Confuse Source Partitions with Compute Partitions

In a distributed pipeline, the following can exist simultaneously:

1. **Source partition:** Kafka/topic partition, input file shard, or input bucket; usually accompanied by offset, file path, and record position.
2. **Compute partition:** work slice assigned by the engine to a task in a specific stage; after `groupBy` or join, data may be repartitioned.
3. **Sink partition:** output storage segment, such as `business_date=2026-11-28` or a table bucket/partition.

These IDs are **not necessarily equal**.

Example:

```text
Source:
  topic=orders, source_partition=2, offset=804, event_id=evt-128

Stage normalize:
  partition_epoch=1, compute_partition=3, task_attempt=1

Stage aggregate-by-customer:
  repartition by customer_id
  partition_epoch=2, compute_partition=11, task_attempt=2

Sink:
  table=revenue_daily, business_date=2026-11-28
```

If an operator only asks "partition 2 failed", the question remains ambiguous: is it the source topic partition, compute partition, or table partition? Use full names `source_partition`, `compute_partition`, `sink_partition`.

### 5.1. Resharding, Autoscaling, and Retries

When increasing partitions from 8 to 16, the same key can move to a different partition. Do not use `(stage_id, partition_id)` as a **permanent** identifier of a customer or event. You need metadata about the plan version, hash rule, partitioning key, and time of change. Reconciliation should rely on source IDs/business keys, not on the assumption that partitions never change.

If task `aggregate/partition=11` fails and reruns on a new worker, logs may show two attempts for the same logical partition. This is normal operational behavior when the system supports retries. To know which attempt was committed, you need status/commit tokens or sink confirmation; **task completion time alone does not prove data was committed**.

## 6. Stage Identifiers: Logical Stages and Physical Steps

A **logical stage** corresponds to a business purpose: `read`, `normalize`, `filter`, `join`, `aggregate`, `write`. A logical stage can be implemented by the engine as multiple physical steps or fused across multiple operations.

| Concept | Definition | What is it used for? |
|---|---|---|
| `stage_id` | Meaningful, versioned processing step name | Dashboards, error lookup, per-step statistics |
| `operator_id` | Physical operator identifier in the engine, if available | Analyzing CPU, shuffle, backpressure |
| `task_execution_id` | Execution of a task on a worker | Diagnosing retries and worker failures |
| `stage_version` | Contract/logic version of the step | Comparing results across deployments |

For example, changing `join-catalog` from an in-memory join to a database lookup can keep the same `stage_id` if its business responsibility does not change, while recording a different `pipeline_version` and `operator_id`. Conversely, if a `normalize` step is split into two separate steps, update the stage diagram and observability history mapping.

**Do not turn stage IDs into Java method names.** Refactoring methods does not necessarily change the meaning of a stage; stage IDs should reflect steps useful for tracing and reconciliation.

## 7. Structured Logs: Making Execution Chains and Retries Readable

### 7.1. Minimum Fields in Logs

A log line for a completed task can be formatted as JSON:

```json
{
  "timestamp": "2026-11-29T02:15:18Z",
  "level": "INFO",
  "event": "stage_task_completed",
  "environment": "prod",
  "job_id": "daily-paid-revenue",
  "run_id": "1d2f7c62-9f48-4c93-a13e-7a7e676f4c10",
  "run_attempt": 1,
  "pipeline_version": "git:4e9a0d2",
  "logical_date": "2026-11-28",
  "stage_id": "normalize",
  "partition_epoch": 1,
  "partition_id": 3,
  "task_attempt": 2,
  "input_records": 12000,
  "output_records": 11850,
  "invalid_records": 150,
  "duration_ms": 820,
  "status": "SUCCEEDED"
}
```

This result allows asking the exact question: "Why did `normalize` partition 3 of run X need attempt 2?", and then finding the `stage_task_failed` log in attempt 1. At the same time, it clearly shows the rejected record rate is `150 / 12,000 = 1.25%`.

Logging principles:

- Use **the same field names and data types** across stages; `partition_id` should consistently be a number or a string per one contract.
- Name events by state such as `started`, `completed`, `failed`, `retried`, `checkpoint_committed`; keep both `error_code` and a concise message on failure.
- Record `start_time`, `end_time`, and `duration_ms` with clear semantics. Use a monotonic clock such as `System.nanoTime()` to measure elapsed time within the JVM; use `Instant` to record timestamps.
- Do not dump full user payloads, tokens, secrets, or sensitive information into logs. For failed records, prefer `source_event_id`, `source_position`, error category, and a reference sufficient to look up in an access-controlled data store.
- Avoid writing one log per record under high load unless necessary; use batch/task/window-level logs, intentional sampling, and appropriate dead-letter records.
- Specify the log schema/version if operations teams need long-term query compatibility.

### 7.2. Additional Logs on Errors

An error log example may contain:

```json
{
  "event": "stage_task_failed",
  "job_id": "daily-paid-revenue",
  "run_id": "1d2f7c62-9f48-4c93-a13e-7a7e676f4c10",
  "stage_id": "normalize",
  "partition_epoch": 1,
  "partition_id": 3,
  "task_attempt": 1,
  "source_event_id": "evt-128",
  "source_stream": "orders",
  "source_partition": 2,
  "source_offset": 804,
  "error_code": "INVALID_UNIT",
  "retryable": false
}
```

A data-error record such as `INVALID_UNIT` usually needs handling under the data quality contract, possibly routing to quarantine. If the error is a dependent service timeout, `retryable` can be true according to published policy. **Do not rely on retrying an entire partition to "fix" schema-invalid data** if the result is simply reprocessing the same record endlessly.

## 8. Metrics: Labeling for Observability Without Cardinality Explosion

Logs and traces can carry specific IDs; **metrics should not attach every ID as a label**.

| Metric | Suitable labels (examples) | Labels that often cause cardinality explosion |
|---|---|---|
| `pipeline_events_total` | `job_id`, `stage_id`, `result` | `event_id`, `run_id` |
| `stage_duration_seconds` | `job_id`, `stage_id`, `result` | `task_execution_id` |
| `pipeline_queue_depth` | `job_id`, `stage_id` | Per-record ID |
| `pipeline_retries_total` | `job_id`, `stage_id`, `error_class` | Full exception message |
| `pipeline_lag_seconds` | `job_id`, `source_stream`, **controlled** partition group | Unbounded dynamic partitions, request ID |

In a system with many jobs, even `job_id` needs count management; labels like `run_id`, `source_event_id`, and `customer_id` grow almost unboundedly over time. A metric with 6 labels, each having thousands of values, can generate more time series than the storage/query budget allows.

Usage pattern:

- Dashboards and alerts use **aggregated metrics with low-cardinality labels**.
- When an alert fires, pivot to **logs filtered by `run_id`, `stage_id`, `partition_id`** or related traces to find the root cause.
- Querying a specific run should use the log store or run management system; do not create a new time series per run.
- If partition tracking is needed, know the partition count, churn, and cardinality budget; you can choose top hot partitions, histograms, or a separate operational status table.

Example formulas:

\[
\text{invalid\_rate} =
\frac{\text{invalid\_records}}{\text{input\_records}}
\]

\[
\text{retry\_rate} =
\frac{\text{retry\_attempts}}{\text{logical\_tasks}}
\]

Clearly state numerator/denominator: retry rate measured by **attempts** differs from the number of tasks that had at least one retry. The successful task counter also differs from the number of records committed at the sink.

## 9. Traces: Connecting Stages in Asynchronous Processing

A trace can link spans:

```text
trace_id = a234...
|
+-- span: consume(source=orders)
    +-- span: normalize(stage=normalize)
    +-- span: lookup-reference(stage=join-catalog)
    +-- span: aggregate(stage=aggregate-revenue)
    +-- span: sink-commit(stage=write-report)
```

Useful span attributes: `job_id`, `run_id`, `stage_id`, `task_execution_id`, `partition_id`, `source_stream`, and data counts. `trace_id` **does not replace `run_id`**: a single run can comprise millions of events and many traces; a trace can represent a small batch, a sampled event, or a sink write.

When processing through a broker/queue, propagate trace context if the protocol supports it. The relationship between a previously emitted event and a later consumed event can be represented as parent-child or **span link**, depending on topology and batch semantics. Do not force millions of events into one giant trace just because they belong to the same run.

Traces are usually sampled to control cost; **a missing span cannot be treated as proof that an event was not processed**. Mandatory verification of counts/correctness should rely on status logs, run metadata, checksums, and data reconciliation.

## 10. Java 17: Carrying RunContext and TaskContext Through the Pipeline

The Java example below uses immutable `record`s to pass context. Input consists of 5 events (one of which is replayed), normalized and summed by customer using Java Collections. Task-level logging makes it observable **which stage**, **which partition**, and **which attempt** processed how many records.

The example runs in a single JVM and a single logical partition for clarity. Preventing duplicate writes across restarts and multiple workers must be handled at durable state/sink boundaries; an in-memory `HashSet` only filters replays **within the current invocation**.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public class PipelineIdentityDemo {
    record RunContext(
            String jobId,
            String runId,
            int runAttempt,
            String pipelineVersion,
            LocalDate logicalDate) {}

    record TaskContext(
            RunContext run,
            String stageId,
            int partitionEpoch,
            int partitionId,
            int taskAttempt) {}

    record SourceEvent(
            String eventId,
            String customerId,
            long amountCents,
            int sourcePartition,
            long sourceOffset) {}

    record StageResult(
            long input,
            long accepted,
            long duplicates,
            long totalCents,
            Map<String, Long> byCustomer) {}

    static void log(
            TaskContext context, String event,
            long input, long output, long duplicates) {
        RunContext run = context.run();
        System.out.printf(Locale.ROOT,
                "time=%s event=%s job_id=%s run_id=%s "
                + "run_attempt=%d version=%s logical_date=%s "
                + "stage_id=%s partition_epoch=%d partition_id=%d "
                + "task_attempt=%d input=%d output=%d duplicates=%d%n",
                Instant.now(), event, run.jobId(), run.runId(),
                run.runAttempt(), run.pipelineVersion(), run.logicalDate(),
                context.stageId(), context.partitionEpoch(),
                context.partitionId(), context.taskAttempt(),
                input, output, duplicates);
    }

    static StageResult process(
            List<SourceEvent> events, TaskContext task) {
        log(task, "task_started", events.size(), 0, 0);

        Set<String> seenEventIds = new HashSet<>();
        Map<String, Long> totals = new HashMap<>();
        long accepted = 0;
        long duplicateCount = 0;
        long sum = 0;

        for (SourceEvent source : events) {
            if (!seenEventIds.add(source.eventId())) {
                duplicateCount++;
                continue;
            }
            if (source.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Negative amount for event " + source.eventId());
            }
            accepted = Math.addExact(accepted, 1);
            sum = Math.addExact(sum, source.amountCents());
            totals.merge(source.customerId(),
                    source.amountCents(), Math::addExact);
        }

        StageResult result = new StageResult(
                events.size(), accepted, duplicateCount, sum,
                Map.copyOf(totals));
        log(task, "task_completed", result.input(),
                result.accepted(), result.duplicates());
        return result;
    }

    public static void main(String[] args) {
        RunContext run = new RunContext(
                "daily-paid-revenue",
                UUID.randomUUID().toString(),
                1,
                "example-v1",
                LocalDate.parse("2026-11-28"));

        // One run: same run_id, specific stage/partition/attempt.
        TaskContext aggregateTask = new TaskContext(
                run, "aggregate-by-customer", 1, 0, 1);

        List<SourceEvent> source = List.of(
                new SourceEvent("evt-1", "C1", 1000, 0, 10),
                new SourceEvent("evt-2", "C1", 500, 0, 11),
                new SourceEvent("evt-3", "C2", 700, 0, 12),
                new SourceEvent("evt-4", "C2", 300, 0, 13),
                new SourceEvent("evt-3", "C2", 700, 0, 12));

        StageResult result = process(source, aggregateTask);

        if (result.input() != 5 || result.accepted() != 4
                || result.duplicates() != 1 || result.totalCents() != 2500
                || !result.byCustomer().equals(Map.of(
                        "C1", 1500L, "C2", 1000L))) {
            throw new AssertionError("Unexpected aggregation result");
        }

        // Simulate retry of the same logical task.
        TaskContext retry = new TaskContext(
                run, "aggregate-by-customer", 1, 0, 2);
        log(retry, "task_retry_scheduled", 0, 0, 0);
        // Do not run process() again to write to sink:
        // real retries must come with a commit/idempotency policy.

        System.out.println("PASS: context and aggregation verified");
    }
}
```

### Why Does the Code Propagate Enough Context?

1. `RunContext` is created once, with a stable `job_id` and a new `run_id` for the execution. `logicalDate` is stored separately because the same date can be backfilled multiple times.
2. `TaskContext` contains `stage_id`, `partition_epoch`, `partition_id`, and `task_attempt`, making it possible to find a specific task.
3. `SourceEvent` keeps `eventId` and source position. Both occurrences of `evt-3` have the same `sourceOffset` in the example, allowing it to be recognized as a replay.
4. `HashSet` filters replays within **a single process call**, while `Math.addExact` prevents integer overflow when summing amounts.
5. `task_started`/`task_completed` logs share the same context key so they can be joined into an execution lifecycle; code can add `task_failed` inside a `catch` at the orchestration boundary.
6. `taskAttempt=2` illustrates a retry: keeping `run_id` unchanged while changing the attempt. If rerun and committed again without checks, **double writes** can occur even though logs distinguish the two attempts.

This is an identification and observability example; the code does not yet handle records missing IDs, ID collisions with differing payloads, multiple concurrent partitions, sink transactions, or state recovery. When extending it, validate source data and IDs before adding to `seenEventIds`, and add run/task states and a commit policy.

## 11. Retries, Replays, and Backfills: Which IDs Stay and Which Change?

| Scenario | IDs to keep | IDs that may change | What to verify |
|---|---|---|---|
| Task retry after timeout | Job, run, stage, logical partition, source ID | `task_attempt`, worker, `task_execution_id` | No double commit |
| Restart streaming process within same orchestration session | Job, source IDs, and business keys | Process/worker ID, possibly run/attempt depending on engine | Proper offset/state recovery |
| Create backfill run for an older date | Job, logical date, source event ID | `run_id`, version, execution timestamp | Output does not become two business records |
| Repartition after scaling | Job, run, source ID | `partition_id`, `partition_epoch`, worker | No data loss or double counting |
| Source replays the same event | `source_event_id` or stable source position | Delivery/log/trace IDs | Dedup/idempotency per contract |
| Update to a previously emitted event | Entity key/logical event ID per contract | Event version, offset, update timestamp | Accurate upsert/retraction handling |

### 11.1. Distinguishing Idempotency Keys from Run IDs

Suppose a payment event is processed in run A, then appears again in run B due to a backfill. If the sink write key is `(run_id, event_id)`, the same event is allowed to be written twice because `run_id` differs. This may be right for a **run history table**, but is usually wrong for a **current business state table**.

Design depends on the output type:

- **Run history:** key includes `run_id` to preserve each run's output for auditing.
- **Business projection:** stable key by entity/metric/business date and defined rule version, e.g., `(customer_id, business_date)`; written via atomic upsert/replace or revision control.
- **Event deduplication:** use a sufficiently strong `source_event_id` within the source namespace, or position key `(source_stream, source_partition, source_offset)` when connector semantics guarantee appropriate uniqueness.

A log position key only identifies a **write to the log**: the same business event could be re-written by the producer at a new offset. If you need to deduplicate **business events**, you must have a stable event/business ID or equivalent inference policy.

**Exactly-once does not emerge merely from having IDs.** Guarantees are required at source/state/sink boundaries: transactions, idempotent writes, checkpoints, offset commits, or appropriate compensating mechanisms. IDs help identify duplicates and reconcile; storage/processing mechanisms determine whether side effects are applied exactly once.

### 11.2. When Is `parent_run_id` Needed?

If a job is rerun to fix an error in a report, store a `parent_run_id` or `backfill_of_run_id` relationship. During investigation, you can answer:

- Which run produced the initial publication?
- Which run is the data repair run?
- Which result set is currently treated as authoritative?
- Did both use the same source and the same transform version?

If run B reads from a different snapshot or a new code version, store the snapshot ID and version. Two runs for the same date with different input data **do not necessarily produce the same result**; reconciliation must account for context.

## 12. Linking IDs with Lineage, Status, and Data Quality

An output record like `revenue_daily(customer_id=C1, business_date=2026-11-28, amount_cents=1500)` can carry:

```text
business_key = (C1, 2026-11-28)
produced_by_run_id = <run_id>
pipeline_version = <version>
source_snapshot_id = <snapshot_id>
source_offset_range = <range or manifest>
stage_id = aggregate-by-customer
committed_at = <Instant>
```

A useful run metadata table:

| Field | Purpose |
|---|---|
| `job_id`, `run_id`, `run_attempt` | Execution identity |
| `scheduled_at`, `started_at`, `finished_at` | Timeline |
| `logical_date` or `window_start/end` | Business data processed |
| `input_snapshot` or offset range | Reproducible input |
| `pipeline_version`, config hash | Effective transformation rules |
| `status` | `QUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED` |
| `input_count`, `accepted_count`, `invalid_count` | Quality checks |
| `output_count`, `checksum`/`totals` | Output reconciliation |
| `error_code`, `failure_stage` | Error investigation |
| `parent_run_id` (if any) | Linking retries/backfills/repairs |

**Lineage trails should follow key data boundaries**, not just runs. A join step can produce one record from multiple source records; an aggregate step can combine millions of events into a single row. You cannot always store a single `source_event_id` for aggregated output. Instead, use manifests/snapshots/offset ranges and mapping rules, or group-level lineage where feasible.

Input and output metrics must also respect **grain**. After a one-to-many join, `output_count > input_count` is not always an error; after a filter, `output_count < input_count` may be expected. Metadata should store **expected transformation ratios per contract**, rather than requiring equal counts at every stage.

## 13. Investigating Incidents Using IDs: Step-by-Step Example

Scenario: the dashboard reports lower-than-expected revenue for `2026-11-28`.

1. **Find job and logical date:** query metadata for `job_id=daily-paid-revenue`, `logical_date=2026-11-28`.
2. **Identify the published run:** avoid picking a test run or old backfill by mistake; inspect commit status and output version.
3. **Trace by `run_id`:** inspect `input_count`, `invalid_count`, `output_count`, `checksum`, `pipeline_version`; reconcile across stages.
4. **Locate the stage introducing discrepancy:** if `normalize` dropped many records, inspect `error_code` and source; if join duplicated or dropped records, check keys and fan-out.
5. **Isolate the partition:** inspect top partitions with errors/lag and logs for `(stage_id, partition_epoch, partition_id)`, then compare `task_attempt`s.
6. **Trace the source event:** use `source_event_id` or `source_stream/partition/offset` on the failing record; inspect payload with proper access control and schema version.
7. **Inspect retries/commits:** distinguish a succeeded-but-uncommitted attempt from an attempt that committed to the sink; investigate duplicates after replay.
8. **Choose a remediation:** fix data/rules and create a backfill run linked to the original run, preserving lineage and publishing the new result via controlled overwrite.
9. **Verify:** compare checksums/group totals, run status, error record counts, and metrics before closing the incident.

The same tracing approach applies to **latency**: starting from a queue/lag alert, find the hot `stage_id`, filter run/partition, inspect processing time, GC, state size, watermarks, retries, and sink commit duration. IDs connect logs, traces, metrics, and metadata, turning "slow pipeline" into verifiable execution points.

## 14. Common Design Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Logging only messages, missing `run_id`/`stage_id` | Cannot distinguish runs | Standardize context at run start |
| Using `business_date` as `run_id` | Cannot distinguish original run and backfill | Use separate run ID and logical date |
| Using `partition_id` standalone | Confuses compute partition with source partition | Scope with stage/run/epoch |
| Generating new `source_event_id` on every retry | Cannot detect replays | Keep source event ID stable |
| Using `run_id` in business idempotency key | Backfill easily creates duplicate data | Design business key appropriate to output |
| Using hostname as task identity | Breaks lineage after restart | Separate logical task and physical worker |
| Putting `run_id`, `event_id` in metric labels | Cardinality grows, monitoring overloaded | Put detailed IDs in logs/traces |
| Mixing `trace_id` with `run_id` | Traces become huge or miss events | Use traces for well-scoped chains/spans |
| Not storing pipeline version and input snapshot | Cannot reproduce results | Attach version, snapshot, config |
| Relying solely on task `COMPLETED` status | May not have committed to sink or may double-write | Track commit/transaction separately |
| Counting post-join output as source event count | Incorrect quality reporting | Define grain at each stage |
| Using `ThreadLocal` without passing across async | Context lost or IDs leaked between tasks | Immutable context, explicit propagation |

## 15. Practice Exercise with Solutions

### Problem Statement

An `inventory-hourly` job processes the business window from `10:00` to before `11:00` UTC. It has:

- Run `R-001`, `pipeline_version=v3`.
- Stage `read` split into source partitions `0` and `1`.
- Stage `aggregate` partitioned by product key into compute partitions `0` and `1`.
- Task `aggregate/partition=1` fails on attempt 1 and succeeds on attempt 2.
- The same source event `E-77` appears in both attempts due to retry.
- An operator creates run `R-002` to backfill that same window.

Answer the following:

1. Which fields remain unchanged when `aggregate/partition=1` moves from attempt 1 to attempt 2?
2. Does the backfill reuse `run_id=R-001`?
3. Can `(run_id, event_id)` be used to prevent double-writing current inventory?
4. Which IDs should a lag alert for compute partition 1 use to look up logs?
5. Is `source_partition=1` automatically equal to `compute_partition=1`?

### Answers and Explanations

1. **Keep** `job_id=inventory-hourly`, `run_id=R-001`, `stage_id=aggregate`, `partition_id=1` within the same `partition_epoch`; **change** `task_attempt` from 1 to 2, and `task_execution_id` and worker may change. Event `E-77` remains the same logical event.
2. **Use a new run ID** `R-002`; keep the window ID/time range. You can record `parent_run_id=R-001` and the relevant snapshot/version.
3. **Not sufficient** for a business projection: `R-002/E-77` differs from `R-001/E-77`. You need a logical event key or business key along with an appropriate commit/idempotency mechanism.
4. Search by `job_id`, `run_id`, `stage_id=aggregate`, `partition_epoch`, `compute_partition=1`; distinguish `task_attempt` and commit status. Host/worker is supplementary info.
5. **No.** Source partitions and compute partitions belong to two different partitioning schemes; key-based shuffles can change placement.

### Extension Question

If compute partitions are scaled from 2 to 8 mid-way, describe how to store `partition_epoch`, checkpoints, source offsets, and handoff state so data is neither double-counted nor lost. Scaling must preserve source event identity, while physical task identity and compute partitions may change.

## 16. Operations Identifier Implementation Checklist

- [ ] `job_id` is stable, with clear namespace and owner.
- [ ] `run_id` is unique per new run; retry/run-attempt policy is documented.
- [ ] `logical_date`/window is separated from `run_id`, storing timezone and time boundaries.
- [ ] `stage_id` is stable within the pipeline; versioned when logic changes.
- [ ] `source_partition`, `compute_partition`, and `sink_partition` are distinguished.
- [ ] `task_attempt` and `task_execution_id` identify retries, resharding, and workers.
- [ ] `source_event_id` or source position is stable enough to investigate replays.
- [ ] Structured logs use consistent field names and link run/stage/task.
- [ ] Metrics use controlled-cardinality labels; traces carry context within a reasonable scope.
- [ ] Run metadata records status, timestamps, version, snapshot, counts, and checksums.
- [ ] Sink side effects have dedicated idempotency/commit keys per contract.
- [ ] Tested investigating a simulated failure, retry, backfill, and repartition to prove end-to-end traceability.

**Takeaway:** `job_id` answers **which job**, `run_id` answers **which execution**, `stage_id` answers **which step**, `partition_id` answers **which work slice**, and `attempt` answers **which try**. Combining these IDs with **source event identifiers, business windows, versions, logs, metrics, traces, and commit status** enables DATA_PROCESSING pipelines to be observed, reconciled, and operated reliably from simple Java Stream API programs to distributed batch/streaming systems.
