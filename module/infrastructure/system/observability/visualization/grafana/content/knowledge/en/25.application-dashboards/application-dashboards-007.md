# Displaying Queues, Job Age, and Scheduled Task Outcomes

An application dashboard must tell operators whether asynchronous work is keeping up with the rate at which it is generated. Steadily rising queue depth can signal insufficient consumer capacity; rising oldest-message age shows work has waited too long; a growing dead-letter queue (DLQ) can reflect repeated processing failures. For scheduled tasks, past successful runs are not enough: you need to know the last success, next expected run, runtime duration, most recent outcome, and whether the schedule is late or missed.

Grafana can combine metrics from Prometheus-compatible backends, logs from Loki, and traces from Tempo to present these signals on a single dashboard. **Queue depth, throughput, age, in-flight work, and scheduled-job outcomes are distinct measurements**; no single panel can replace them all. A good dashboard helps on-call engineers answer quickly: is the backlog growing or shrinking, how long has the oldest item been waiting, are consumers making progress, and are scheduled jobs running on time?

This lesson belongs to the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus of this lesson is **displaying queues, job age, and scheduled task outcomes**, from telemetry definitions to panel, threshold, and alert design.

> **Principle:** Queue depth is the number of items waiting at a point in time; throughput is the rate of work entering/leaving; age is how long the oldest item has been waiting; scheduled-job freshness is the time since the last successful run. Never substitute one metric for another. A queue with low depth yet high oldest age can still hold stuck work; a job with many successful runs this month may still be overdue today.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **queue depth, backlog, consumer lag, in-flight/unacked, throughput, queue age, and processing duration**.
2. Define the metric contract required for dashboards to display queues and scheduled jobs accurately.
3. Use PromQL to display ready messages, in-flight messages, publish/ack rates, oldest-message age, and queue wait time.
4. Analyze backlog trends using enqueue/dequeue rates and estimate drain time cautiously.
5. Understand differences across queue systems such as RabbitMQ, Kafka, and cloud queues; do not equate all forms of lag.
6. Display DLQ, retries, failures, and consumer progress.
7. Track last run, last success, next expected run, lateness, and missed runs of scheduled jobs.
8. Use histograms to view p95 job duration and separate runtime from schedule lateness.
9. Design Grafana panels, tables, variables, and links for queue workers and schedulers.
10. Set alerts based on age, backlog growth, consumer progress, DLQ, and job freshness.
11. Distinguish zero, No data, scrape failure, and stale metrics.
12. Combine Prometheus, Loki, and Tempo to go from high-level signals to logs/traces of an individual execution.

## 2. Asynchronous work model

A queue typically receives work from a producer and delivers it to a consumer for processing. Work may be acked, retried, moved to a DLQ, or expired.

~~~mermaid
flowchart LR
    P["Producer<br/>enqueue/publish"] --> Q["Queue<br/>ready backlog"]
    Q --> C["Consumer<br/>in-flight"]
    C -->|ack| D["Completed"]
    C -->|retry/nack| Q
    C -->|reject / max retries| DLQ["Dead-letter queue"]
    S["Scheduler"] -->|trigger at due time| J["Scheduled job"]
    J -->|success/failure| R["Run result"]
~~~

### 2.1. Producer, queue, and consumer

- **Producer:** creates or publishes messages/jobs into the queue.
- **Queue:** holds work waiting for a consumer.
- **Consumer/worker:** pulls work and processes it.
- **Ack/complete:** confirms work completion per broker semantics.
- **Retry:** returns work to the queue or schedules a subsequent attempt.
- **DLQ:** holds work that could not be processed after retry/rejection policies.
- **Scheduler:** determines when a job is due and fires triggers.

Depending on the system, the queue may be RabbitMQ, Kafka, a cloud queue, or an internal job store. Metric names and semantics vary; names in this lesson are an **illustrative metric contract** that must be mapped to your actual backend metrics.

### 2.2. Why are multiple signals needed?

Suppose a queue has 10,000 ready messages:

- If consumers process 2,000 messages/s while producers add only 500/s, the backlog is shrinking.
- If consumers process 100/s while producers add 500/s, the backlog is growing.
- If the queue has only 20 messages yet oldest age is 45 minutes, an item may be stuck or a partition stalled.
- If ready queue is 0 while unacked is 800, consumers may be holding many unacknowledged items.
- If DLQ grows, items are being rejected or exceeding retry limits.

Therefore, the dashboard must present **count, rate, age, and outcomes** side by side.

## 3. Defining queue measurements

| Signal | Meaning | Common unit |
|---|---|---|
| **Ready depth** | Work waiting to be picked up by consumers | messages/jobs |
| **In-flight / unacked** | Work delivered but not yet acked/completed | messages/jobs |
| **Total backlog** | Ready plus other pending states per broker semantics | messages/jobs |
| **Consumer lag** | Distance between producer position and processed consumer position | offsets/records or broker-specific |
| **Enqueue/publish rate** | Rate at which work enters the queue | messages/s |
| **Ack/complete rate** | Rate at which work completes | messages/s |
| **Oldest-message age** | How long the oldest item in the queue has waited | seconds |
| **Queue wait time** | Time from enqueue until processing begins | seconds |
| **Processing duration** | Time a worker takes to process work | seconds |
| **Retry rate** | Rate at which items are retried | retries/s |
| **DLQ depth** | Number of items in the dead-letter queue | messages/jobs |
| **Failure rate** | Rate or percentage of failed executions | failures/s or % |

### 3.1. Ready depth is not total backlog

A broker may separate messages into ready, unacked, delayed, scheduled, or in-flight. Determine which states belong in backlog for operational purposes.

For example, with a two-state queue:

\[
\text{Outstanding} = \text{Ready} + \text{Unacked}
\]

This formula only holds if the broker has no additional pending states and states are not double-counted. Do not sum consumer lag with ready depth if both metrics represent the same backlog in two different ways.

### 3.2. Consumer lag is not always message count

Kafka consumer lag is typically expressed as the offset difference between log end and committed/current consumer offset. It does not necessarily equal the exact number of remaining records if offsets have gaps, compaction, or special semantics. Dashboards must clearly state units and metric sources.

### 3.3. Age vs. processing duration

- **Oldest-message age:** how long the oldest item has been waiting.
- **Queue wait time:** time an item waited before a worker started.
- **Processing duration:** how long the worker took after receiving the item.
- **End-to-end duration:** from creation to completion, which may include queue wait, processing, and downstream waits.

A worker with low processing duration but high queue wait still forces users to wait a long time.

## 4. Metric contract before building the dashboard

Before writing queries, verify which metrics are exported, which labels are stable, and what timestamps mean.

### 4.1. Reference queue metric set

The following names are standardized application examples; actual broker exporters may use different names.

| Illustrative metric | Type | Meaning |
|---|---|---|
| **app_queue_messages_ready** | Gauge | Current ready messages |
| **app_queue_messages_inflight** | Gauge | Messages delivered but not yet completed |
| **app_queue_messages_published_total** | Counter | Total published messages |
| **app_queue_messages_acked_total** | Counter | Total acked messages |
| **app_queue_messages_retried_total** | Counter | Total retry attempts |
| **app_queue_messages_failed_total** | Counter | Total failures |
| **app_queue_oldest_message_timestamp_seconds** | Gauge | Unix timestamp of oldest message |
| **app_queue_oldest_message_age_seconds** | Gauge | Precomputed age from exporter |
| **app_queue_wait_duration_seconds_bucket** | Histogram | Distribution of wait time |
| **app_queue_processing_duration_seconds_bucket** | Histogram | Distribution of processing duration |
| **app_queue_dead_letter_messages** | Gauge | Number of messages in DLQ |
| **app_queue_consumers_active** | Gauge | Number of active consumers/workers |

### 4.2. Reference scheduled job metric set

| Illustrative metric | Type | Meaning |
|---|---|---|
| **app_scheduled_job_runs_total** | Counter | Total runs by outcome |
| **app_scheduled_job_last_run_timestamp_seconds** | Gauge | Timestamp of most recent run |
| **app_scheduled_job_last_success_timestamp_seconds** | Gauge | Timestamp of most recent success |
| **app_scheduled_job_next_run_timestamp_seconds** | Gauge | Timestamp of next expected run |
| **app_scheduled_job_run_duration_seconds_bucket** | Histogram | Runtime distribution |
| **app_scheduled_job_missed_total** | Counter | Number of missed schedules if detected by scheduler |
| **app_scheduler_heartbeat_timestamp_seconds** | Gauge | Timestamp of latest scheduler heartbeat |

The metric contract must specify:
- Do counters increase monotonically and reset per process?
- Are gauge timestamps in Unix seconds or milliseconds?
- Does last-success exist immediately on initial startup?
- Is next-run updated before or after triggering?
- Are outcome labels `success`, `failure`, `timeout`, or other names?
- Where are job schedule timezones and grace periods defined?

### 4.3. Labels to use

Useful labels typically have bounded cardinality:
- `env`
- `cluster`
- `namespace`
- `queue`
- `consumer_group`
- `job`
- `schedule`
- `region`
- `result`

Do not attach `message_id`, `execution_id`, `request_id`, `trace_id`, raw payloads, or user IDs as Prometheus labels. Nearly unique values cause extreme cardinality and raise TSDB costs.

## 5. Displaying queue depth and in-flight work

### 5.1. Ready messages by queue

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
~~~

This panel shows messages waiting for consumer pickup. Use Time series to see backlog fluctuations; Stat for current value; Table to compare multiple queues.

### 5.2. In-flight/unacked messages

~~~promql
sum by (queue) (
  app_queue_messages_inflight{env="$env"}
)
~~~

If in-flight rises steadily while ack rate is low, workers may be hung, processing slowly, or failing to ack properly.

### 5.3. Outstanding work

If the metric contract confirms the two gauges do not overlap:

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
+
sum by (queue) (
  app_queue_messages_inflight{env="$env"}
)
~~~

Name the panel **Ready + in-flight** or **Outstanding work** and clearly document which states are summed. Do not call it total backlog if the broker still has uncounted delayed/scheduled states.

### 5.4. Consumer lag

With a Kafka exporter, metrics can represent lag by consumer group and partition. Illustrative name example:

~~~promql
sum by (topic, consumer_group) (
  app_kafka_consumer_lag_records{env="$env"}
)
~~~

Unit is records/offset lag per exporter semantics. If you need to spot a stuck partition, keep the `partition` label in Tables/Drilldowns; overview dashboards can aggregate by `topic` and `consumer_group`.

### 5.5. Do not sum all queues into one number if meanings differ

Email, payment, and analytics queues have different SLAs. A single system-wide backlog sum can hide an important queue falling behind. Use the overview dashboard to rank by age or SLA; allow drilldown by queue.

## 6. Throughput: enqueue, dequeue, and ack rates

### 6.1. Publish rate

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
~~~

Unit: messages/s. Counter rate tracks the speed at which new messages enter the queue.

### 6.2. Ack/complete rate

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

Unit: messages/s. This is the rate of messages confirmed complete per instrumentation semantics.

### 6.3. Retry and failure rates

~~~promql
sum by (queue) (
  rate(app_queue_messages_retried_total{env="$env"}[5m])
)
~~~

~~~promql
sum by (queue) (
  rate(app_queue_messages_failed_total{env="$env"}[5m])
)
~~~

A retry is not necessarily a final failure. A message retried three times before succeeding still produces three retry events yet only one successful completion. Name and describe panels accurately.

### 6.4. Backlog growth rate

If publish and ack count the same message type over the same scope:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
-
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

- Positive result: inflow exceeds completion rate; backlog tends to grow.
- Negative result: completion rate exceeds inflow; backlog tends to shrink.
- Near 0: throughput balanced in the window.

This is a **trend estimate**. It may not match the exact derivative of ready depth due to in-flight, retries, expirations, DLQ, batch acks, and mixed message types. Cross-check against the actual depth gauge.

### 6.5. Counter resets and rate windows

Use `rate` on counters before aggregating so Prometheus handles resets per individual series:

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

Do not take `rate` on depth gauges. Gauges can rise or fall; use gauge values directly or `delta`/`deriv` where goals and semantics fit.

## 7. Oldest-message age and queue wait time

These are two critical signals for work freshness.

### 7.1. Precomputed age gauge

If the exporter provides how many seconds the oldest message has waited:

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="$env"}
)
~~~

Use `max by (queue)` if multiple series exist across partitions/shards and you need the maximum age. Check whether the exporter outputs zero when the queue is empty or drops the series; No data handling depends on the contract.

### 7.2. Computing age from oldest-message timestamp

If the metric is the Unix timestamp of the oldest message rather than age:

~~~promql
time()
-
min by (queue) (
  app_queue_oldest_message_timestamp_seconds{env="$env"}
)
~~~

Take `min` timestamp to find the oldest moment when each partition/shard exports a timestamp. `time()` is Prometheus evaluation time. If each queue has only one series, complex aggregation is unnecessary.

**Do not use this formula if the metric is already age seconds.** Subtracting from `time()` would corrupt units and produce nonsensical values.

### 7.3. Queue wait time from histograms

If workers record the time from enqueue until processing starts:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_queue_wait_duration_seconds_bucket{env="$env"}[5m])
  )
)
~~~

The result is p95 queue wait time in seconds over a 5-minute window. This is the distribution of items that started processing and were instrumented; it may not reflect items still waiting un-dequeued. Combine with oldest-message age to see the current backlog too.

### 7.4. Processing duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_queue_processing_duration_seconds_bucket{env="$env"}[5m])
  )
)
~~~

This panel measures p95 duration workers spend executing work after pickup. If processing duration increases, the cause may lie in code, databases, or downstream services. If wait time increases while processing duration is flat, the issue may be insufficient consumers or backlog.

### 7.5. Age is not end-to-end latency

Oldest message age describes only the single oldest remaining item. It is not a percentile across all completed work. To measure p95 end-to-end, instrument enqueue and completion timestamps per job or an appropriate histogram.

## 8. Estimating backlog drain time

A common operational question: if no new messages arrive, how long will the current queue take to drain?

### 8.1. Conceptual formula

\[
\text{Drain time} \approx \frac{\text{Ready backlog}}{\text{Effective completion rate}}
\]

If ready backlog is 12,000 messages and completion rate is 600 messages/s, the simple estimate is 20 seconds.

### 8.2. Illustrative PromQL

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
/
clamp_min(
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="$env"}[5m])
  ),
  0.001
)
~~~

The result is in seconds if numerator is messages and denominator is messages/s.

### 8.3. Limitations of the estimate

- Current ack rate may change.
- Consumer capacity may scale up or down.
- Producers may keep enqueuing.
- Retries and poison messages can extend drain time.
- Batch processing causes throughput fluctuations.
- `clamp_min` prevents division by 0, yet can produce an artificially huge number when there is zero progress.

Only display a drain estimate when ack rate is positive and reasonably steady; explicitly show **No progress** when backlog is positive while ack rate is 0. This is an operational estimate, not a completion guarantee.

## 9. Consumer health and processing capacity

### 9.1. Active consumers

~~~promql
sum by (queue) (
  app_queue_consumers_active{env="$env"}
)
~~~

If active consumers is 0 while backlog is positive, the queue risks going unprocessed. A positive consumer count alone still does not prove workers are making progress.

### 9.2. In-flight and ack rate

Place two panels side by side:
- In-flight/unacked.
- Ack/complete rate.

If in-flight is high and not dropping, check worker concurrency, timeouts, stuck handlers, and broker ack timeouts.

### 9.3. Worker utilization

If the application instruments worker slots:

~~~promql
sum by (queue) (
  app_worker_slots_busy{env="$env"}
)
/
clamp_min(
  sum by (queue) (
    app_worker_slots_total{env="$env"}
  ),
  1
)
~~~

The result is the fraction of busy worker slots, 0–1. Set Grafana Unit Percent (0.0–1.0). Metric names are illustrative contracts only; ensure `busy` and `total` share the same scope.

### 9.4. Do not confuse consumer count with consumer health

Consumers may remain connected to the broker yet be deadlocked, waiting on dependencies, or failing to ack. Combine heartbeats, last-message-processed timestamp, ack rate, and error rate to determine progress.

## 10. Retries, failures, and dead-letter queues

### 10.1. DLQ depth

~~~promql
sum by (queue) (
  app_queue_dead_letter_messages{env="$env"}
)
~~~

DLQ is separate from the main queue. A small yet steadily growing DLQ can signal a new bug pushing work into dead-lettering.

### 10.2. Retry-to-publish ratio

~~~promql
sum by (queue) (
  rate(app_queue_messages_retried_total{env="$env"}[15m])
)
/
clamp_min(
  sum by (queue) (
    rate(app_queue_messages_published_total{env="$env"}[15m])
  ),
  0.001
)
~~~

This is **retry events per publish rate ratio** over the window, not necessarily the percentage of unique messages retried. One message can retry many times. Only display as a percentage if both counters and cohorts have compatible semantics; when publish rate is 0, show No traffic/undefined rather than forcing 0%.

### 10.3. Failure ratio by outcome

If runs/messages metrics have a `result` label:

~~~promql
sum by (queue) (
  rate(app_queue_processing_total{result="failure", env="$env"}[15m])
)
/
sum by (queue) (
  rate(app_queue_processing_total{env="$env"}[15m])
)
~~~

Numerator and denominator share the same counter, environment, and queue scope; the numerator filters for failure outcome. If metric names or outcome labels differ, use your real contract. Do not divide failure logs by total messages if a single message emits multiple logs.

### 10.4. Checking for poison messages

Rising DLQ or repeated retries may result from:
- Invalid payloads.
- Incompatible schema versions.
- Downstream dependencies timing out repeatedly.
- Expired permissions/credentials.
- Worker code regressions.
- Overly aggressive retry policies or missing backoff.

Dashboards should provide links to Loki Explore to view error reasons and Tempo to inspect execution traces, when correlation IDs exist in telemetry.

## 11. Dashboards for scheduled jobs

Scheduled jobs run on a cadence such as every minute, hour, day, or cron expression. For recurring jobs, the key question is **whether the schedule executed on time**, not merely how many times it ran in the past.

### 11.1. Timestamps to distinguish

- **Scheduled/due time:** when the job was supposed to trigger.
- **Actual start time:** when the worker started.
- **Finish time:** when the job ended.
- **Last run:** most recent execution, regardless of outcome.
- **Last success:** most recent successful run.
- **Next run:** next expected run time.
- **Lateness:** how late actual start was relative to due time.
- **Runtime:** duration from start to finish.

A job can run on schedule yet fail; it can also succeed yet start late. Dashboards must display these two dimensions separately.

### 11.2. Time since last success

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_success_timestamp_seconds{env="$env"}
)
~~~

The result is seconds since the last successful run. If a job runs every 5 minutes, exceeding 5 minutes plus grace period can indicate the job is stale.

### 11.3. Time since last run

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_run_timestamp_seconds{env="$env"}
)
~~~

Last run age differs from last success age. A job that just ran and failed has a small last-run age while its last-success age can be huge.

### 11.4. Next run and overdue time

If the scheduler exports the Unix timestamp of the next run:

~~~promql
clamp_min(
  time()
  -
  max by (job) (
    app_scheduled_job_next_run_timestamp_seconds{env="$env"}
  ),
  0
)
~~~

- Value 0: next run is not yet overdue.
- Positive value: next run timestamp is already in the past; the measurement is overdue time.

This formula is only accurate if the scheduler updates the next-run timestamp per an agreed contract. Some schedulers clear or overwrite `next_run` immediately upon trigger; in that case, a separate metric is needed for due time or last scheduled execution.

### 11.5. Per-run lateness

Ideally, instrumentation records a histogram:

~~~text
app_scheduled_job_start_lateness_seconds
~~~

The value is `actual_start_time` minus `scheduled_due_time`. Positive lateness means starting late; negative can mean starting early if the scheduler permits. You cannot calculate exact lateness from `last_run` timestamps alone without knowing the corresponding due time.

## 12. Scheduled job outcomes: success, failure, and timeout

### 12.1. Run counts by outcome

~~~promql
sum by (job, result) (
  increase(app_scheduled_job_runs_total{env="$env"}[24h])
)
~~~

Use Stat/Table or Bar charts to compare success/failure/timeout runs over 24 hours. `increase` on a counter gives total growth in the window, which can be fractional due to extrapolation.

### 12.2. Job failure ratio

~~~promql
sum by (job) (
  rate(app_scheduled_job_runs_total{result="failure", env="$env"}[1h])
)
/
sum by (job) (
  rate(app_scheduled_job_runs_total{env="$env"}[1h])
)
~~~

This is the ratio of failed run events to total run events in one hour. Numerator and denominator must share the same `job`, `env`, and counter; differing only by `result`.

If a job runs infrequently, `rate` over a short window can return No data or swing wildly. For hourly/daily jobs, consider `increase` over a suitable window and display run counts alongside failure ratios to avoid misreading small samples.

### 12.3. Distinguish failure from missed run

- **Failure:** scheduler triggered the job, a run record exists, and the outcome failed.
- **Missed run:** schedule came due, yet no corresponding execution occurred.
- **Late run:** job ran, yet started after due time.
- **Skipped by policy:** scheduler intentionally skipped per concurrency/misfire policy.
- **Disabled:** job intentionally disabled.

Do not lump all states into `failed`. Dashboards need outcome labels or dedicated metrics for missed/skipped runs.

### 12.4. Job duration p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(app_scheduled_job_run_duration_seconds_bucket{env="$env"}[24h])
  )
)
~~~

The result is p95 runtime in seconds over 24 hours. Pick a window wide enough to hold meaningful run counts. For a daily job, 24 hours contains only one observation; percentiles will be unreliable. Use a longer range or show individual run durations in logs/run history.

## 13. Detecting an inactive scheduler or missed schedules

### 13.1. Scheduler heartbeat

If the scheduler updates a heartbeat timestamp:

~~~promql
time() - app_scheduler_heartbeat_timestamp_seconds{env="$env"}
~~~

Values climbing past the heartbeat interval plus grace period can indicate the scheduler stopped updating. If the heartbeat metric disappears completely, that is No data/absent series and requires its own alert.

### 13.2. Job with no recent success

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{job="daily-reconciliation", env="$env"}
~~~

Compare against expected cadence plus grace period. For instance, a daily job might allow 30 minutes of slack or follow a business calendar.

### 13.3. Detecting an overdue next run

~~~promql
time()
-
app_scheduled_job_next_run_timestamp_seconds{env="$env"}
~~~

If positive for longer than the grace period, the job may be overdue. You can use `clamp_min` in panels to avoid showing negative numbers before the scheduled time.

### 13.4. Missed-run counter

If the scheduler emits the metric:

~~~promql
increase(app_scheduled_job_missed_total{env="$env"}[24h])
~~~

This panel counts missed runs in 24 hours. This counter is only trustworthy when the scheduler actually implements missed-run detection logic and updates the metric for the right job/schedule.

### 13.5. Do not rely on `absent_over_time` alone for every job

A daily job not emitting run metrics for an hour is completely normal. Using `absent_over_time` on event metrics only works when you know the emission cadence and expect continuous presence. For scheduled jobs, last-success timestamps and next-run timestamps usually express freshness more clearly.

## 14. Dashboard layout design

An application dashboard can be divided into rows organized by operational questions.

### 14.1. Queue overview row

Stat panels:
- Total ready depth.
- Maximum oldest-message age.
- Publish rate.
- Ack rate.
- Active consumers.
- DLQ depth.

Do not merge queues with different SLAs into a single Stat if doing so hides a critical queue.

### 14.2. Queue trends row

Time series:
- Ready depth by queue.
- Publish and ack rates on the same unit axis.
- Oldest age by queue.
- In-flight/unacked.
- Retry rate and DLQ growth.

### 14.3. Queue detail row

Table:
- Queue.
- Ready.
- In-flight.
- Oldest age.
- Publish/s.
- Ack/s.
- Active consumers.
- DLQ depth.
- Status/threshold.

Use transformations to join queries by the `queue` label when datasources return compatible frames. Verify join keys and null values; do not assume every queue emits every metric.

### 14.4. Scheduled jobs row

Table or State timeline:
- Job name.
- Schedule/cadence.
- Last run.
- Last success.
- Next run.
- Last outcome.
- Last success age.
- Next-run lateness.
- p95/runtime.
- Missed runs.

Additional Stat panels for overdue jobs, stale jobs, and failures over 24 hours.

### 14.5. Investigation row

Links to:
- Loki Explore for queue/job errors.
- Tempo trace for a specific execution.
- Retry/DLQ/replay runbooks.
- Scheduler history or job execution details.
- Deployment annotations.

Do not expose raw payloads or PII in panels. Use approved identifiers and enforce access controls at the backend.

## 15. Variables and data filtering

Variables let on-call engineers change dashboard scope without editing individual queries.

### 15.1. Suggested variables

- `env`
- `cluster`
- `namespace`
- `queue`
- `consumer_group`
- `job`
- `region`

Use query variables from stable, bounded labels. Multi-value/All must be tested carefully when using regex matchers.

### 15.2. Query example with variables

~~~promql
sum by (queue) (
  app_queue_messages_ready{
    env="$env",
    queue=~"$queue"
  }
)
~~~

Exact interpolation depends on variable format and multi-value settings. For multi-value regex, use a Grafana-compatible format and inspect the rendered query in Query inspector.

### 15.3. Jobs and queues have different semantics

Do not reuse a single `service` variable for queue names and job names if they do not share the same domain of values. Keep names clear so operators know whether they are filtering a queue or a scheduler.

### 15.4. Variables do not replace access control

Hiding a sensitive queue from a dropdown does not stop users from modifying the URL/query. Authorization must reside in Grafana RBAC, datasource/backend tenants, and data policies.

## 16. Thresholds and operational states

Thresholds should derive from **SLO/freshness requirements, capacity, and expected schedules**, rather than taking one generic number for every system.

### 16.1. Queue depth

Large depth is not necessarily dangerous if throughput is high and age is low. Conversely, small depth with very high age can indicate a poison message or stuck partition.

Evaluate depth alongside:
- Oldest age.
- Backlog growth rate.
- Ack rate.
- Consumer count.
- DLQ depth.

### 16.2. Oldest age

Oldest age usually ties directly to freshness objectives. If work must be processed within 2 minutes, age exceeding that threshold is far more meaningful than an arbitrary queue depth.

### 16.3. Scheduled job freshness

For a job with a 15-minute cadence:
- Expected interval: 15 minutes.
- Grace period: e.g., 5 minutes, per business requirement.
- Stale condition: last success age exceeds 20 minutes, if success is required every cycle.

Daily, monthly, or business-calendar jobs need dedicated thresholds. Never use a simple cron string to assume every day has the exact same number of runs, especially with timezones and daylight saving.

### 16.4. States to represent

| State | Meaning |
|---|---|
| **Healthy** | Age/freshness, progress, and outcomes within thresholds |
| **Backlog growing** | Enqueue rate exceeds completion rate persistently |
| **Delayed** | Oldest age or lateness exceeds target |
| **No progress** | Positive backlog while ack/complete rate is 0 |
| **Failing** | Failures/retries/DLQ exceed threshold |
| **Stale job** | Last success too old relative to cadence |
| **Missed schedule** | Next run overdue or scheduler recorded missed run |
| **No data** | Metric/query has no data; telemetry check needed |

## 17. Alert rules for queues

### 17.1. Oldest-message age exceeding SLA

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="prod"}
) > 120
~~~

120 seconds is illustrative only. Alerts need an appropriate `for` period to avoid paging on brief spikes or scrape delays.

### 17.2. Sustained backlog growth

~~~promql
(
  sum by (queue) (
    rate(app_queue_messages_published_total{env="prod"}[10m])
  )
  -
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="prod"}[10m])
  )
) > 0
~~~

Being positive briefly does not necessarily cause an incident if backlog is small and age is low. Combine with depth/age or require a sustained duration.

### 17.3. No progress while queue has backlog

~~~promql
(
  sum by (queue) (
    app_queue_messages_ready{env="prod"}
  ) > 0
)
and on (queue)
(
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="prod"}[5m])
  ) == 0
)
~~~

Alerts when ready backlog remains while ack progress is zero over the window. For low-traffic queues, this condition still requires a grace period and consumer heartbeat checks.

### 17.4. Growing DLQ

~~~promql
sum by (queue) (
  app_queue_dead_letter_messages{env="prod"}
) > 0
~~~

You can alert as soon as the DLQ is non-empty if the DLQ only receives items needing intervention. If the system intentionally dead-letters some valid messages, set thresholds per policy.

## 18. Alert rules for scheduled jobs

### 18.1. Stale last success

~~~promql
(
  time()
  -
  app_scheduled_job_last_success_timestamp_seconds{env="prod"}
) > 900
~~~

900 seconds is only an example for a matching cadence/grace period. Each job needs its own threshold. Use labels or per-job rule configurations instead of applying one threshold to all schedules.

### 18.2. Overdue next run

~~~promql
(
  time()
  -
  app_scheduled_job_next_run_timestamp_seconds{env="prod"}
) > 300
~~~

Example alerting when the next scheduled run is overdue by more than 5 minutes. Only use this if the scheduler preserves the next-run timestamp past due time until the run is recorded.

### 18.3. Failure ratio

~~~promql
(
  sum by (job) (
    increase(app_scheduled_job_runs_total{result="failure", env="prod"}[1h])
  )
)
/
(
  sum by (job) (
    increase(app_scheduled_job_runs_total{env="prod"}[1h])
  )
) > 0.1
~~~

10% is an example, not a universal threshold. Add a minimum run count condition to prevent one failure on a rarely running job from producing a 100% failure ratio on a tiny sample.

### 18.4. Stale scheduler heartbeat

~~~promql
time() - app_scheduler_heartbeat_timestamp_seconds{env="prod"} > 120
~~~

Set thresholds based on heartbeat interval and grace period. Besides alerting on stale values, handle the case where the metric disappears completely.

## 19. No data, zero, and stale metrics

This is where queue/job dashboards most easily lead to false conclusions.

| State | Example | Interpretation |
|---|---|---|
| **Zero** | Queue ready depth = 0 | Data confirms there are no ready messages |
| **No data** | Metric series does not exist | Queue may not be scraped, series not created yet, or exporter failed |
| **Stale** | Last value is no longer updated | Telemetry may have stopped while UI still shows old data depending on query |
| **Query error** | PromQL timeout/permission denied | No valid result |
| **Not scheduled** | Job disabled per policy | Should not be marked missed if disabled state is confirmed |

### 19.1. Empty queue vs. exporter losing data

An empty queue should export gauge 0 if guaranteed by the metric contract. If the exporter drops the series when a queue is empty or deleted, No data does not equal zero. Monitor exporter/target health separately.

### 19.2. Job that has never succeeded

Last-success timestamp may be uninitialized. No data or 0 is not the same as a recent success. Dashboards must distinguish **never succeeded**, **stale success**, and **telemetry missing**.

### 19.3. Do not force No data to zero for every panel

Grafana can use value mappings or transformations to show null as 0. Do this only when metric semantics prove an absent series means zero. If the exporter dies, forcing null to 0 masks telemetry failures.

### 19.4. Alert No data policy

Configure alert rules separately for:
- No data.
- Error/timeout.
- Metric value exceeding threshold.
- Target/exporter down.

A queue depth of 0 can be Healthy; a query returning no result can be a telemetry failure. Never merge the two states.

## 20. Linking queue/job metrics with Loki and Tempo

Metrics show that backlog, age, and outcomes are changing. Logs and traces help explain an individual message/job.

### 20.1. From queue panels to Loki

Logs can contain events:
- `message_received`
- `processing_started`
- `processing_completed`
- `retry_scheduled`
- `dead_lettered`
- `scheduled_job_started`
- `scheduled_job_failed`

LogQL example:

~~~logql
{env="prod", service="worker"} |= "dead_lettered"
~~~

If JSON logs include `queue` or `job` fields, use a parser to filter fields after verifying the schema. Use dashboard data links to preserve time range, `queue`/`job`, and `environment`.

### 20.2. From logs to Tempo

If workers log trace IDs, use Loki derived field links to open traces in Tempo. Traces can reveal a database call or downstream API causing a single execution to drag on.

### 20.3. Trace-to-logs

From a worker span in Tempo, open related logs based on trace ID, service, and time range. Configure the exact Loki datasource UID and attribute-to-label mappings.

### 20.4. Do not use message ID as a metric label

Message IDs or execution IDs can be used in logs/traces or detailed queries when authorized. Do not turn them into Prometheus labels because of high cardinality. Overview dashboards should group by `queue`, `job`, `consumer_group`, `service`, and `outcome`.

## 21. Complete dashboard layout example

An application dashboard can include these rows:

| Row | Panels | Operational question |
|---|---|---|
| **Queue overview** | Ready depth, oldest age, publish/s, ack/s, active consumers, DLQ | Which queue is at risk? |
| **Queue trends** | Depth time series, enqueue vs ack, age, in-flight | Is the backlog growing or shrinking? |
| **Queue detail** | Table by queue/consumer group/partition | Which queue or partition is stuck? |
| **Worker health** | Active workers, busy slots, processing p95, failures, retries | Do consumers have enough capacity and progress? |
| **Scheduled jobs** | Last success age, next run, lateness, last outcome, missed count | Are jobs running on schedule? |
| **Job performance** | Runtime p50/p95, failure ratio, runs by outcome | Are jobs slow or failing? |
| **Investigation** | Logs, trace links, runbook, deployment annotations | Where does the root cause lie? |

### 21.1. Ordering by decision sequence

Put the most critical signals at the top:
1. Oldest age and scheduled-job freshness.
2. Queue depth alongside backlog trend.
3. Consumer progress and DLQ.
4. Job outcomes and runtime.
5. Logs/traces for investigation.

Do not arrange panels merely by metric type; arrange them by the questions the on-call engineer must answer.

### 21.2. Panel names and units

Names should identify the queue/job and meaning:
- Ready messages by queue
- Oldest ready message age
- Publish vs ack rate
- Unacked messages
- Queue wait p95
- DLQ messages
- Last successful run age
- Next scheduled run
- Run lateness
- Job runtime p95
- Missed runs / 24h

Units:
- Depth: messages/jobs.
- Rates: messages/s or jobs/s.
- Age/wait/runtime: seconds or duration unit.
- Ratio: Percent (0.0–1.0).
- Timestamp: date/time.
- Outcome: state/value mapping, avoid unsuitable numeric units.

## 22. Practice A — Queue depth and oldest age dashboard

**Objective:** Build panels for the `checkout-events` queue.

1. Select the Prometheus datasource.
2. Create `env` and `queue` variables from available labels.
3. Create Time series for ready depth:

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env", queue=~"$queue"}
)
~~~

4. Create Time series for in-flight:

~~~promql
sum by (queue) (
  app_queue_messages_inflight{env="$env", queue=~"$queue"}
)
~~~

5. Create oldest age panel:

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="$env", queue=~"$queue"}
)
~~~

6. Choose units `messages` and `seconds`.
7. Compare queue depth with oldest age.
8. Open time ranges Last 15 minutes and Last 6 hours.
9. Verify empty queues show zero if the exporter contract emits zero; test No data separately.

**Acceptance criteria:** Learners can explain that queue depth and oldest age are two independent measurements.

## 23. Practice B — Analyzing throughput and backlog growth

1. Create publish rate panel:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
~~~

2. Create ack rate panel:

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

3. Create net backlog growth panel:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
-
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

4. Observe when publish rate exceeds ack rate.
5. Cross-check against the ready depth gauge.
6. Check consumer count and in-flight.
7. Record a case where backlog grows while oldest age remains low, and a case where age is high despite small depth.

**Acceptance criteria:** Do not conclude a queue is unhealthy based solely on depth; explain trend, throughput, and age.

## 24. Practice C — Monitoring scheduled job freshness

**Lab prerequisites:** Scheduler exports last-success, next-run, and runs-total metrics.

1. Create `job` variable.
2. Create panel for time since last success:

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_success_timestamp_seconds{env="$env", job=~"$job"}
)
~~~

3. Create next-run overdue panel:

~~~promql
clamp_min(
  time()
  -
  max by (job) (
    app_scheduled_job_next_run_timestamp_seconds{env="$env", job=~"$job"}
  ),
  0
)
~~~

4. Create runs by outcome panel:

~~~promql
sum by (job, result) (
  increase(app_scheduled_job_runs_total{env="$env", job=~"$job"}[24h])
)
~~~

5. Create p95 runtime panel if histograms have sufficient observations.
6. Set thresholds per each job's cadence and grace period.
7. Test success, failure, late, and disabled jobs in lab data.
8. Check No data when a job has never run or the exporter stops.

**Acceptance criteria:** Distinguish last run, last success, next run, lateness, and runtime; do not treat a disabled job as a missed run.

## 25. Self-check questions

**Question 1.** How do queue depth and throughput differ?

**Question 2.** Why does a queue depth of 0 not prove consumers are healthy?

**Question 3.** How does oldest-message age differ from p95 queue wait time?

**Question 4.** When can ready and in-flight be summed to calculate outstanding work?

**Question 5.** Why does Kafka consumer lag not always equal the number of ready messages?

**Question 6.** What does publish rate exceeding ack rate over 5 minutes indicate?

**Question 7.** Why use `rate` before `sum` on counters that can reset?

**Question 8.** What unit must the metric have in the formula computing age from oldest-message timestamp?

**Question 9.** Under what circumstances can drain-time estimates be wrong?

**Question 10.** How do last-run age and last-success age differ?

**Question 11.** How does a missed run differ from a failed run?

**Question 12.** Why is a daily scheduled job unsuitable for computing p95 runtime over a 1-hour window?

**Question 13.** When is `absent_over_time` appropriate for detecting a job that did not run?

**Question 14.** Why shouldn't message IDs or execution IDs be added as Prometheus labels?

**Question 15.** How should a dashboard handle No data differently from zero?

### Suggested answers

1. Depth is the number of items at a point in time; throughput is the rate of items entering/leaving over time.
2. There may be no backlog, yet workers/exporters could also be stopped; heartbeats and telemetry health are needed.
3. Oldest age is the age of the single oldest waiting item; wait p95 is the percentile of wait time among items that have started processing.
4. When the two metrics represent mutually exclusive states within the same scope without double-counting.
5. Kafka lag is an offset distance, affected by partition semantics, offsets, and compaction.
6. Backlog tends to grow within the window if both rates share the same cohort/units.
7. `rate` handles counter resets on each individual series before aggregation.
8. Unix timestamp seconds of the oldest message; not age seconds.
9. Producers keep enqueuing, throughput changes, retries, batch processing, or zero ack progress.
10. Last run may have failed; last success tells you the most recent successful execution.
11. A failed run executed and errored; a missed run had no execution when the schedule came due.
12. The window may lack enough observations; the percentile is meaningless.
13. When the metric is guaranteed to emit on a cadence shorter than the check window and job cadence/disabled states are handled.
14. Extreme cardinality, creating many time series and raising TSDB costs.
15. Zero is a measurement backed by data; No data may mean missing series, scrape failures, or no observations yet.

## 26. Pre-release dashboard checklist

- [ ] Metric contract clearly defines ready, in-flight, backlog, and consumer lag.
- [ ] I do not sum states that could double-count.
- [ ] Units of Kafka offset lag or broker-specific lag are clearly documented.
- [ ] Queue depth is displayed beside oldest age and throughput.
- [ ] Publish and ack rates use the same queue/environment/cohort.
- [ ] Counters use `rate` or `increase` properly.
- [ ] Age queries distinguish timestamp seconds from age seconds.
- [ ] Queue wait time and processing duration are named separately.
- [ ] Drain-time estimates include a No progress state when ack rate is 0.
- [ ] Consumer count is cross-checked against actual progress/ack rate.
- [ ] Retries, failures, and DLQ are not lumped into one outcome.
- [ ] Scheduled jobs display last run, last success, and next run.
- [ ] Lateness is computed from due time, not inferred from runtime.
- [ ] Job cadence, timezone, and grace periods are clearly documented.
- [ ] Missed runs, failed runs, skipped, and disabled states are distinguished.
- [ ] Histogram percentiles have sufficient observations in the window.
- [ ] Variables use bounded-cardinality labels.
- [ ] Message IDs, execution IDs, trace IDs, or payloads are never put in metric labels.
- [ ] Thresholds tie to queue/job freshness/capacity requirements.
- [ ] Alerts distinguish No data, query errors, and zero.
- [ ] Dashboard includes links to Loki, Tempo, and relevant runbooks.
- [ ] Data links preserve required time range, queue/job, and environment.
- [ ] Datasource and tenant permissions are verified.
- [ ] Dashboard is saved and reopened to verify panels, units, variables, and links.

## 27. Remember

Queue dashboards must show **ready depth, in-flight, enqueue/ack throughput, oldest age, wait time, retries, and DLQ**. Depth shows item count; throughput shows speed; age shows freshness; wait duration shows waiting experience for items that started processing. Combine these signals to spot growing backlogs, stalled consumer progress, or stuck groups of work.

Scheduled job dashboards must show **last run, last success, next run, lateness, runtime, and outcomes**. A job that just ran and failed cannot be treated as a fresh success; a disabled job is not a missed run; low runtime does not prove the schedule ran on time. Define the metric contract, schedule cadence, and grace period before setting thresholds.

Finally, use Prometheus for aggregated numbers, Loki to read log events, and Tempo to inspect execution traces. Keep label cardinality bounded, distinguish zero from No data, and configure alerts around real operational requirements. When the dashboard answers **where work sits, how long it has waited, whether progress is happening, and whether recurring runs are on schedule**, on-call engineers can catch backlogs and scheduler failures earlier and investigate root causes with full context.
