# Using Completion and Freshness Signals Instead of Process Checks Alone

A worker can stay running, its health endpoint can still respond, and its container can still be scraped successfully while background work has been stuck for hours. A live process does not prove that a batch finished, a checkpoint committed, or output data was updated. Conversely, a job can legitimately finish with zero records because the source had no new data; alerting solely on zero record counts produces false alarms.

For background jobs and data pipelines, key signals must reflect **meaningful progress**, **the latest successful completion**, and **the freshness of data consumed by users or downstream systems**. Process liveness remains useful for detecting vanished workers, yet it must be paired with completion signals, watermarks, checkpoints, backlogs, and freshness to tell whether work is genuinely advancing.

## Learning objectives

After this lesson, learners can:

- Distinguish process liveness, heartbeats, progress, completion, and data freshness.
- Choose suitable completion signals for batch jobs, scheduled tasks, and streaming pipelines.
- Design metrics for successful runs, checkpoints, watermarks, lag, and data age.
- Distinguish a valid empty-input run from a stuck job or missing upstream input.
- Set freshness budgets and alert thresholds based on schedules, data SLAs, and response times.
- Write PromQL queries and triage flows to catch alive-yet-stalled jobs.
- Test success, failure, slowness, empty-data, and recovery scenarios.

## 1. Why checking process liveness is not enough

Common signals answer different questions:

| Signal | What it proves | What it does not prove |
|---|---|---|
| Process/container running | Process has not exited or runtime still sees it | Job finished processing data or is making progress |
| HTTP health endpoint responds | Component can serve health-check requests | Worker threads, consumers, or pipelines are not deadlocked |
| Prometheus `up == 1` | Scrape target answered successfully | Business logic and output data are fresh |
| Process heartbeat | Component still emits periodic signals | A new record or checkpoint was processed |
| Progress heartbeat | A unit of work or checkpoint just advanced | The entire batch finished and committed |
| Completion signal | A run ended per defined contract | Output data arrived in the right place with sufficient quality, unless commit/output was checked |
| Data freshness/watermark | Data is current up to a defined timestamp | Every record is valid or zero data was lost |

For example, the `daily-reconciliation` process stays alive and `up` equals 1, yet a database lock prevents it from writing the next checkpoint. A green health check only confirms the process responds; it misses that reconciliation is stalled. Tracking `job_last_success_timestamp_seconds` or `job_last_progress_timestamp_seconds` lets the system catch stale completions or stalled progress.

## 2. Defining completion contracts per job type

Before creating alerts, define what "successful completion" means. An exit code of 0 may not be enough if the job writes data asynchronously, publishes messages, or commits checkpoints after main processing ends.

A completion contract should state:

- **Run identity:** which `job`, `run_id`, partition, or batch window is being processed.
- **Start/end:** start and end timestamps of the run.
- **Success condition:** which steps must succeed to mark a run complete.
- **Commit boundary:** which output, transaction, offset, or checkpoint was durably committed.
- **Expected scope:** partitions, tenants, shards, or data time range to process.
- **Output evidence:** record counts, checksums, manifests, publish status, or quality check outcomes.
- **Empty-run semantics:** when no input exists, which state represents valid completion.
- **Failure semantics:** retries, partial failures, timeouts, and states needing intervention.

For example, in an hourly order aggregation batch, the job is marked successful only after the hourly window's output partition is written and committed, the manifest is updated, and then `job_last_success_timestamp_seconds` is emitted. Updating the timestamp before committing output can make freshness alerts look green while data is not actually ready.

### 2.1. Separating run states

A simple state model:

```text
SCHEDULED
   |
   v
RUNNING -----> FAILED / TIMED_OUT
   |
   v
OUTPUT_COMMITTED
   |--------------------|
   v                    v
COMPLETED_SUCCESS   COMPLETED_EMPTY
                     (no input, valid)
```

`COMPLETED_EMPTY` is valid only when the job checked the input source, confirmed zero data needed processing, and committed that window's state. It differs from `NO_INPUT_CHECKED`, `INPUT_UNAVAILABLE`, or `RUN_STALLED`. Never lump all zero-record outcomes into success without verifying whether the data source is actually working.

## 3. Signals to emit

No single metric fits every job type. A minimum signal set can include:

| Metric/signal | Type | Meaning and usage |
|---|---|---|
| `job_last_attempt_timestamp_seconds` | Gauge timestamp | When the latest attempt started or was recorded |
| `job_last_success_timestamp_seconds` | Gauge timestamp | Latest successful run after commit |
| `job_last_progress_timestamp_seconds` | Gauge timestamp | Most recent meaningful progress, such as checkpoint advancement |
| `job_run_duration_seconds` | Histogram (or separate gauge for running job) | Duration distribution of completed runs; a separate gauge can track current run duration |
| `job_runs_total{result=...}` | Counter | Run counts by outcome (`success`, `failed`, or `empty`) |
| `job_records_processed_total` | Counter | Records processed; interpret alongside inputs and windows |
| `job_checkpoint_timestamp_seconds` | Gauge timestamp | Data/checkpoint timestamp committed so far |
| `pipeline_output_watermark_timestamp_seconds` | Gauge timestamp | Event-time or business-time safely completed at output |
| `pipeline_input_lag_seconds` | Gauge | Input lag relative to expected time or source watermark |
| `consumer_group_lag_messages` | Gauge | Messages waiting for consumer processing |
| `job_expected_next_run_timestamp_seconds` | Gauge timestamp | When the next run is expected |

These metric names are illustrative conventions, not built-in metrics provided by every exporter. Use consistent names and labels, document units clearly, and update timestamps only at the true business boundaries.

Do not place high-cardinality `run_id`, request IDs, or record IDs in Prometheus labels unless carefully justified. Use bounded labels such as `job`, `environment`, `pipeline`, `partition_group`, and `team`; keep per-run details in logs, traces, or metadata stores.

## 4. Distinguishing process heartbeats from progress heartbeats

A heartbeat may prove only that an event loop or process is still alive. If the main processing thread hangs while a separate health thread keeps emitting heartbeats, dashboards stay green while backlogs stop shrinking.

Distinguish among:

- **Process heartbeat:** updated periodically while the process runs.
- **Worker heartbeat:** updated while the worker thread/consumer continues looping.
- **Progress heartbeat:** updated after completing a meaningful unit of work, such as committing a partition or processing a batch.
- **Completion timestamp:** updated once the entire run satisfies its completion contract.

For long-running jobs, progress heartbeats separate "actively working" from "stalled." Never update progress from an empty loop or a "still alive" log line. Update it only after real work completes: offsets commit, partitions finish, batches write, or checkpoints save.

If a job handles a single long-running task, define stage-appropriate progress. For instance, a large export job can update checkpoints per file or chunk rather than requiring a new record every second.

## 5. Data freshness and freshness budgets

Data freshness is the gap between when data is expected to be consumable and when it is actually ready. Never confuse metric scrape time with business data processing time.

A simple measurement:

\[
\text{Data age} = \text{Current time} - \text{Last successful data timestamp}
\]

For example, a pipeline refreshes a summary table every 15 minutes. If the latest output watermark is 10:00 and the current time is 10:28, data age is 28 minutes. If the data contract requires freshness under 20 minutes, the pipeline has exceeded its budget even though workers remain running.

A **freshness budget** should account for:

- Job frequency or source update schedule.
- Normal runtime and load variance.
- Ingestion, queuing, and downstream processing delays.
- Allowed window for late-arriving data.
- Retry time before declaring failure.
- Time operations teams need to respond.
- SLOs/SLIs of dependent consumers or data products.

Never apply a single data-age threshold across every pipeline. Internal analytics dashboards may tolerate an hour of delay; fraud detection or real-time inventory may require minutes or less.

## 6. Event time, processing time, and watermarks

Data pipelines usually involve at least two timestamps:

- **Event time:** when the event occurred at the source.
- **Processing time:** when the pipeline received or processed the event.

An event can occur at 09:00 and reach the pipeline at 09:20. Looking only at latest processing time makes data appear fresh, even though event-time lags by 20 minutes. Conversely, old event-time data can be legitimately replayed during a backfill.

A **watermark** represents the event-time point up to which the pipeline believes processing is sufficiently complete per its lateness rules. A watermark is not necessarily the highest timestamp seen; a very recent event cannot advance the watermark if earlier events are still missing.

When designing freshness alerts, identify what the timestamp metric represents:

- when the last record was ingested;
- when the last record was processed;
- committed checkpoints/offsets;
- or completed event-time watermark.

These meanings are not interchangeable. If a consumer SLO states "reports must be complete up to 10:00," the completed watermark is typically more appropriate than the timestamp of the last received record.

## 7. Alerting on late or incomplete scheduled jobs

For scheduled jobs, the core signals are the latest successful completion and the next expected run. Consider an hourly reconciliation job needing up to 15 minutes to complete:

```promql
time() - job_last_success_timestamp_seconds{job="orders-reconciliation", environment="production"} > 4500
```

This detects when the latest success is older than 4,500 seconds (75 minutes). The example threshold combines a one-hour cadence and 15 minutes of grace. Production rules should set thresholds from schedules, normal runtimes, retry policies, and data SLAs.

Example alert rule:

```yaml
groups:
  - name: background-job-freshness
    rules:
      - alert: OrdersReconciliationSuccessStale
        expr: |
          time() - job_last_success_timestamp_seconds{
            job="orders-reconciliation",
            environment="production"
          } > 4500
        for: 5m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Orders reconciliation has not completed successfully on time"
          description: "Last successful committed run is older than 75 minutes. Check scheduler, run status, input availability and output commit."
```

If metrics are emitted per shard or partition, never take `max` across all shards and accidentally hide a stuck shard. Preserve required partition labels or compare against expected partition inventory. If only a single job-level timestamp exists, ensure it updates only after all mandatory parts complete.

### 7.1. Detecting missing completion metrics

If a job must always have a last-success metric, detect when the metric disappears:

```promql
absent(job_last_success_timestamp_seconds{
  job="orders-reconciliation",
  environment="production"
})
```

`absent()` catches when zero series match the selector. If a job has many shards, this query fires only when all series vanish; detecting one missing shard while others remain requires expected inventory and explicit comparison. Also distinguish uninitialized metrics from exporter/scrape failures.

## 8. Alerting when a pipeline runs yet watermarks stall

For streaming or continuous pipelines, last successful run often does not apply because there is no discrete run ending. Instead, track watermarks, checkpoints, consumer lag, and progress timestamps.

Example freshness alert:

```promql
time() - pipeline_output_watermark_timestamp_seconds{
  pipeline="events-enrichment",
  environment="production"
} > 900
```

This detects an output watermark older than 15 minutes. It is meaningful when the pipeline is expected to continuously advance its watermark; if the source goes quiet or the pipeline follows active windows, incorporate operating schedules and source heartbeats to avoid false alerts.

Example detecting incoming input without processing progress:

```promql
(
  increase(pipeline_input_records_total{pipeline="events-enrichment"}[15m]) > 0
)
and on (pipeline, environment)
(
  increase(pipeline_output_records_total{pipeline="events-enrichment"}[15m]) == 0
)
```

This condition is an example assuming both counters share `pipeline` and `environment` labels. It catches rising inputs alongside zero output growth over 15 minutes. If the pipeline legitimately filters out records, track evaluated-record counts or completion state rather than assuming zero outputs alone proves a stall.

For consumers, monitor lag and lag-drain rates:

```promql
consumer_group_lag_messages{group="billing-enricher"} > 10000
```

High lag can be normal during a burst if processing is catching up. Pair lag with lag age, input rate, processing rate, and data deadlines to assess real risk.

## 9. Distinguishing valid zero input from a broken pipeline

Zero new output is not always an error. The source might have emitted no events, a holiday schedule may apply, a batch window may not have arrived, or the pipeline may have finished a valid empty window. Alternatively, inputs may be lost, source connectors broken, or consumers stuck.

| Observation | Possible interpretation | Next check |
|---|---|---|
| Process alive, input rate 0, source heartbeat fresh | Legitimately no new data | Source schedule, expected activity, and source status |
| Process alive, input rate rising, output/checkpoints flat | Job may be stuck or downstream failing | Worker progress, retries, exceptions, DB/write latency, and checkpoint commits |
| Process alive, input rate 0, source heartbeat stale | Source or connector may be down | Source health, ingestion lag, and upstream connectivity |
| Run ends with zero records and `COMPLETED_EMPTY` state | Likely valid empty run | Verify source window was fully checked and manifest/checkpoint committed |
| Last success fresh yet output watermark stale | Run may have succeeded technically without updating target data | Output commit, partitions, watermark logic, and downstream publish |
| Scrape `up=0` or metric missing | Observability/telemetry problem | Exporter, service discovery, scrape config, and datasource |

Design metrics to distinguish `no_input`, `completed_empty`, `input_unavailable`, `processing_stalled`, and `completed_success`. Never use `records_processed == 0` as the sole paging condition.

## 10. Alerting on run duration and stalled progress

A job may run longer than usual while still making steady progress. Track run duration alongside progress timestamps to separate slow execution from complete stalls.

Example duration histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(job_run_duration_seconds_bucket{job="daily-warehouse-load"}[7d])
  )
)
```

This example assumes instrumentation exports Prometheus-style histograms. For a job running once per day, a `[7d]` window holds few samples; consider run counts, cadence, and aggregation carefully. Never treat quantiles from tiny sample sizes as rock-solid baselines.

Detecting stale progress while backlog remains:

```promql
(
  time() - job_last_progress_timestamp_seconds{
    job="inventory-rebuild",
    environment="production"
  } > 600
)
and on (job, environment)
(
  job_pending_items{job="inventory-rebuild", environment="production"} > 0
)
```

This catches a progress timestamp older than 10 minutes while pending items remain. If a job has valid processing steps lasting over 10 minutes without intermediate checkpoints, pick an appropriate timeout or instrument stage-level progress. Never emit fake progress updates just to silence alerts.

## 11. Freshness SLOs and downstream impact

Data freshness is often part of a consumer service contract. SLIs can be defined as:

- Fraction of data windows published before deadline.
- Percentage of time watermarks stay within freshness targets.
- Fraction of batches completed and committed on schedule.
- Fraction of partitions with checkpoints within lag bounds.
- Time from event time to data readiness for consumers.

For example, an operational dashboard requires data no older than 30 minutes 99% of the time each month. SLIs should measure real data age from watermarks or committed output timestamps, not when exporters scrape metrics. Alerts can fire when freshness budgets burn fast or forecasts indicate breaching target before the next refresh.

Identify which consumers are impacted. A delayed staging table may warrant a ticket; fraud detection or billing data driving transaction decisions may need early paging. When a pipeline feeds multiple consumers, prioritize by each consumer's criticality and deadline.

## 12. Tiered alert design

| Condition | Suggested response | Why |
|---|---|---|
| Process/target unscrapeable | Telemetry or worker-unavailable alert | Lost observability or vanished worker |
| Job not yet scheduled or still inside normal runtime | Do not page | Completion contract not yet breached |
| Last success approaching freshness budget | Warning/ticket to owner | Time remains to inspect scheduler, inputs, and capacity |
| Last success overdue or watermark past freshness SLO | Page per consumer criticality | Data is already staler than committed |
| Inputs present while progress/checkpoints flat and backlog age rising | Page or incident | Evidence of stalled pipeline with imminent impact |
| Run failed yet retry recovered before deadline | Monitor or warning | Did not necessarily breach SLO |
| Multiple partitions stalled or critical consumer lacks data | Incident | Wide impact or multi-team coordination needed |

Severities must follow organizational matrices and consumer SLOs. Alerts should show remaining freshness budget, last success time, current watermark, and first action.

## 13. Triage workflow for background jobs and data pipelines

When a freshness or completion alert fires:

1. **Identify the contract:** is the job scheduled or continuous; what are its cadence, deadline, and freshness budget?
2. **Inspect run status:** last attempt, last success, run ID, duration, outcome, and start time.
3. **Check progress:** are progress heartbeats, checkpoints, offset commits, partitions, and watermarks advancing?
4. **Check input sources:** source heartbeats, input rate, ingestion lag, and whether the window holds valid input.
5. **Check backlogs:** queue depth, lag messages, lag age, enqueue/dequeue rates, and retries.
6. **Check outputs:** were output partitions/manifests committed, and did record counts or quality checks pass?
7. **Isolate scope:** one shard/partition or the whole pipeline; one source or many; one consumer or many?
8. **Check dependency errors:** databases, object storage, brokers, schema registries, credentials, quotas, and networking.
9. **Choose action:** retry, replay, backfill, scale capacity, or fail over strictly per runbook and approved criteria.
10. **Confirm recovery:** completion timestamp, watermark, checkpoint, freshness, and downstream consumers all return to target.

If data is delayed while a backfill is actively running, keep the incident/ticket open until watermarks catch up and consumers confirm usable data. Never close simply because a process restarted.

## 14. Actions requiring tight control

Some background-job actions can duplicate data or corrupt checkpoints if mishandled:

- **Retry:** verify operations are idempotent or protected by deduplication keys; understand possible side effects.
- **Replay/backfill:** specify time range, partitions, output overwrite/append behavior, and duplicate prevention.
- **Reset offsets/checkpoints:** require approval and record before/after values; never reset merely to zero out lag.
- **Increase concurrency:** check downstream capacity, rate limits, and lock contention before adding workers.
- **Skip/mark complete:** use only with a business decision and proof that data needs no processing.
- **Purge queues or outputs:** never use as a triage step; risks data loss and breaks reconciliation.

Runbooks must specify prerequisites, required permissions, blast radius, rollback steps, and post-action verification criteria. If responders lack permissions or do not understand impact, escalate to the data/job owner.

## 15. Testing completion and freshness signals

Testing must cover both valid and failing states:

| Scenario | Expected signals | Alert result |
|---|---|---|
| Job runs on schedule, output commits cleanly | Last success and checkpoint update post-commit | Does not fire or resolves |
| Job succeeds with valid zero inputs | `COMPLETED_EMPTY`, manifest/checkpoint committed | Does not page solely on zero record count |
| Process alive while worker stalled | Fresh process heartbeat, stale progress timestamp, backlog remains | Stalled/stale-progress alert fires |
| Scheduler misses launching job | Stale last success or overdue expected run | Missed/late-run alert fires |
| Job runs yet output commit fails | New attempt recorded, success timestamp unchanged | Failure/stale-completion alert fires |
| Input connector stops | Stale source heartbeat, zero input rate | Source freshness/telemetry alert fires |
| Inputs rise while outputs stall | Input counter climbs, output/checkpoint flat | Processing-stalled alert fires |
| Valid late-arriving events | Fresh processing time, lagging event-time/watermark | Follows lateness policy without false alarm |
| Backfill in flight | Run progress and watermarks advance per plan | Track progress without treating as hung |
| Data returns on time | Watermark and output freshness catch up | Alert resolves once stability condition holds |

Test scenarios where one partition stalls while others keep advancing. Verify aggregations do not hide broken shards. Use staging or test data; never intentionally reset offsets or corrupt production to create test scenarios.

## 16. Common mistakes

- **Checking only process or `up`:** workers stay alive without making progress. Track progress and completion timestamps.
- **Updating last success before commit:** alerts stay green even when output is not durable. Update post-commit boundary.
- **Treating zero records as an error:** valid empty batches trigger false positives. Record `COMPLETED_EMPTY` explicitly and check the input window.
- **Treating zero records as success in every case:** source connectors may have died. Cross-check source heartbeats and expected activity.
- **Using scrape timestamps as data freshness:** exporters look fresh while business data is stale. Track data timestamps/watermarks.
- **Using last-record timestamp instead of watermark:** one new event can mask missing earlier gaps. Understand watermark and lateness semantics.
- **Taking max watermark across all partitions:** one stuck partition is masked by others. Preserve expected partition dimensions.
- **Alerting solely on run duration:** large jobs can legitimately run longer. Correlate progress, backlog, and per-job-type baselines.
- **Infinite retries:** repeated errors generate load and hide root causes. Enforce retry budgets, backoff, and escalation.
- **Closing alerts on process restart:** restarts do not prove data caught up. Confirm checkpoints, outputs, and freshness.

## 17. Pre-production job/data alerting checklist

- [ ] Completion contracts and commit boundaries are defined.
- [ ] `last_success` updates only after output/checkpoint commit.
- [ ] Progress heartbeats or checkpoints exist for long-running jobs.
- [ ] Source heartbeats/input signals distinguish zero data from lost sources.
- [ ] Watermark or output freshness metrics reflect business semantics.
- [ ] Schedules, expected next runs, and grace periods are explicit for scheduled jobs.
- [ ] Lag/backlog and age metrics exist for continuous pipelines.
- [ ] Valid empty-completion states are clearly defined.
- [ ] Scrape timestamps or process liveness never substitute for data freshness.
- [ ] Alerts never take a global max that masks stuck partitions/shards.
- [ ] Freshness budgets reflect consumer SLAs/SLOs and response times.
- [ ] Runbooks cover retry/replay/backfill branches and idempotency/checkpoint safeguards.
- [ ] Tested hung jobs, failed jobs, empty batches, lost sources, stalled watermarks, and recovery.

### Practice exercise

A `daily-sales-summary` pipeline runs hourly. The worker process stays alive and Prometheus `up` equals 1. The latest run started 40 minutes ago, yet `job_last_success_timestamp_seconds` is 95 minutes old. Input counters grew over the last 20 minutes; output counters remained flat. The output watermark is stuck at 08:00 even though it is now 09:35. The job is allowed to finish an empty batch if the source confirms zero events, yet source heartbeats are currently fresh.

Answer:

1. Why is `up=1` insufficient to conclude the pipeline is healthy?
2. Which signals indicate the pipeline has inputs yet is not advancing?
3. Which components should be checked before retrying or restarting the worker?
4. Which signals must update after remediation to prove data is ready?

**Suggested answer:** `up=1` confirms only that the target can be scraped. Stale last success, rising input counters paired with flat output counters, and a stalled watermark indicate the pipeline is likely stuck or failing to commit. Inspect run state/ID, progress timestamp, checkpoints/offsets, worker errors, retries, downstream storage, schemas, and partitions before retrying. Confirm output commits, checkpoints advance, watermarks catch up to the freshness target, and consumers can read the data. When inputs are absent, a fresh source heartbeat and committed `COMPLETED_EMPTY` state are expected; here, rising inputs rule out an empty batch.

## Conclusion

Process liveness is only one liveness check. Background-job alerting must track post-commit successful completions, real progress, checkpoints, watermarks, input/output lag, and the age of data used by consumers. Define empty runs explicitly to avoid false alerts on valid zero-data periods, while catching alive processes that make no pipeline progress. Pair freshness budgets with SLOs, test each state, and verify output readiness before closing incidents.
