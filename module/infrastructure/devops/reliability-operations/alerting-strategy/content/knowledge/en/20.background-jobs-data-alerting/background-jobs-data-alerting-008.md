# Detecting Missing, Invalid, or Late-Updated Data

A pipeline can report job success while the data users receive still misses records, holds wrong values, or arrives later than committed. An order-sync job may exit with code 0 yet skip a partition; an event stream keeps running while consumer lag delays dashboards by 40 minutes; or every record loads yet carries the wrong currency, duplicate keys, or references to nonexistent customers.

Job-status monitoring tells you only whether a process ran and exited. Protecting data quality requires tracking **completeness**, **validity/correctness**, and **freshness**, along with uniqueness, consistency, and reconciliation. These signals should tie directly to datasets, partitions, refresh deadlines, and user impact.

Within **DEVOPS_ALERTING_STRATEGY**, this lesson shows how to turn data quality requirements into metrics and actionable alerts for batch jobs, streams, and multi-step pipelines.

## 1. Three core problems: missing, invalid, and late

| Problem | Question to answer | Example |
|---|---|---|
| **Missing data (completeness)** | Are all expected records, partitions, files, or events present? | Revenue report misses data for one region |
| **Invalid data (validity/correctness)** | Do values conform to schemas, valid domains, and business rules? | Orders show negative totals or unsupported currencies |
| **Late-updated data (freshness)** | Is the latest data published before the committed deadline? | Shipping-status table lags 30 minutes behind source |

A pipeline can suffer multiple failure modes together. A late partition both leaves current reports incomplete and breaches the freshness SLI. When classifying alerts, record both root cause and impact to avoid firing duplicate pages for the same incident.

## 2. Defining quality contracts per dataset

No single threshold fits every table or data stream. Before creating alerts, describe each dataset as a product with an owner, consumers, and explicit commitments.

A minimum data contract should state:

- **Dataset and owner:** dataset name and team accountable for the source or pipeline.
- **Consumers:** dependent dashboards, APIs, reports, models, or business systems.
- **Refresh schedule:** continuous, every 5 minutes, hourly, daily, or event-driven.
- **Freshness objective:** how fresh data must be after source creation.
- **Completeness expectation:** expected partitions, files, record counts, or control totals.
- **Validity rules:** schemas, value domains, required keys, referential integrity, and business invariants.
- **Late-data policy:** grace window for late events, watermarks, and backfill workflow.
- **Breach action:** who gets paged, and whether to halt publishing or flag data as incomplete.

Example contract:

| Attribute | Dataset orders_daily |
|---|---|
| Owner | Data Platform / Orders |
| Consumers | Operations reports and order-lookup API |
| Schedule | Daily, partitioned by date and region |
| Freshness | Day D partitions must publish before 06:30 on Day D+1 |
| Completeness | Must include partitions for all active regions and match source manifest |
| Validity | Unique `order_id`; non-negative `amount`; `currency` within allowed catalog |
| Late data | Accepts supplemental updates for 2 hours, then emits correction records |
| Action | Do not publish complete report if partitions are missing or reconciliation fails |

Schedules and thresholds above are illustrative. Contracts must reflect operating hours, time zones, holidays, and actual user commitments.

## 3. Completeness: detecting missing data or partitions

Completeness is not simply comparing row counts against yesterday. Data volume varies by seasonality, day of week, campaigns, and user counts. You need an authoritative source defining **what ought to exist**.

Ways to establish expectations:

- Source manifests listing files, partitions, or batch IDs to deliver.
- Control totals from source systems, such as daily transaction counts or total amounts.
- Sequence numbers or offsets to catch missing gaps.
- Scheduled expected partition lists combined with active region/tenant registries.
- Expected event counts from upstream or task schedules.
- Count comparisons after applying agreed filter rules.

### Counting expected vs. completed partitions

Suppose the pipeline emits two metrics:

- `data_partition_expected{dataset, partition}` equals 1 when a partition must be processed.
- `data_partition_completed{dataset, partition}` equals 1 when the partition has been validated and published.

You can find expected yet incomplete partitions with PromQL:

~~~promql
data_partition_expected == 1
unless on (dataset, partition)
data_partition_completed == 1
~~~

The result preserves labels of missing partitions. Add `for` in the alert rule to avoid firing while the pipeline is still running normally.

Expected metrics must derive from schedules or authoritative manifests. If a pipeline emits metrics only for partitions it actually receives, a completely missing partition never appears and cannot be caught by counting what arrived.

### Comparing expected counts and observed counts

When a source provides reliable control totals, completeness ratio can be computed as:

\[
\text{Completeness} =
\frac{\text{Observed eligible records}}
{\text{Expected eligible records}}
\]

Metrics such as `data_records_expected` and `data_records_observed` must share the exact dataset, partition, data range, and filter logic. When expected equals zero, the ratio is undefined; never treat division missing a denominator as 100%.

~~~promql
sum by (dataset, partition) (data_records_observed)
/
sum by (dataset, partition) (data_records_expected)
< 0.995
~~~

The 99.5% threshold is an example only. Financial data may require exact reconciliation; telemetry or statistical datasets may allow small tolerances per contract.

### Do not blindly use yesterday's volume as expected

If today's order count is lower than yesterday's, a missing-data alert may false-positive. Conversely, a pipeline loading only 20% of data might still pass if yesterday was a trough day. Historical baselines help spot anomalies, yet should be combined with business calendars, manifests, independent sources, and seasonal bands.

## 4. Validity and correctness: detecting invalid data

Invalid data can still be complete and arrive on time. Enforce structural, domain, and business rules.

| Check layer | Example | Signal |
|---|---|---|
| Schema | Required columns present, right data types | Schema validation failures |
| Nullability | `order_id` or `event_time` cannot be null | Null ratio |
| Domain/range | `amount >= 0`; `status` in allowed values | Invalid value count |
| Uniqueness | `order_id` unique within key scope | Duplicate key ratio |
| Referential integrity | `customer_id` exists in dimension table | Orphan record count |
| Consistency | `total = subtotal + tax - discount` per rule | Reconciliation mismatch |
| Temporal validity | `event_time` not unreasonably in the future | Future/late timestamp count |
| Business invariant | Canceled orders cannot be marked delivered | Business rule violations |

Rules must spell out scope and exceptions. Negative amounts may be invalid for sales orders yet valid for certain refunds or adjustments. Without separating transaction types, validity alerts generate noise.

### Measuring invalid record ratios

Suppose the pipeline exports `data_records_checked_total` and `data_records_invalid_total` counters by dataset and rule:

~~~promql
sum by (dataset, rule) (
  rate(data_records_invalid_total[15m])
)
/
sum by (dataset, rule) (
  rate(data_records_checked_total[15m])
)
~~~

This gives the rate-based invalid ratio over the window. For monotonic counters, `increase()` can measure period totals. Numerator and denominator must count the same record set; do not mix multi-rule failure counts against unique record counts.

On low-volume datasets, ratios can spike from a handful of records. Combine ratios with minimum counts or rule severity. A primary-key violation or financial balance mismatch may require alerting on even a single bad record.

### Detecting duplicates and orphans

Dedicated metrics help pinpoint remediation:

- `data_duplicate_keys_total`: duplicate keys found in a batch or partition.
- `data_orphan_records_total`: records referencing missing targets.
- `data_schema_validation_failures_total`: schema incompatibility counts.
- `data_business_rule_violations_total`: business invariant violation counts.

Avoid sending a generic "data quality failed" alert. Attach `dataset`, `rule`, `partition`, and `owner_team` so owners know which check failed and whether publishing must halt.

## 5. Freshness: detecting late-updated data

Freshness measures the lag between when data should be usable and when it is actually ready for consumers. Several distinct timestamps exist:

- **Event time:** when the event happened at the source.
- **Ingestion time:** when the system ingested the event.
- **Processing time:** when the pipeline processed the record.
- **Publish time:** when the dataset or partition was published.
- **Observed time:** when metrics or monitoring systems observed the update.

Do not conflate these points. A pipeline can process data fast after ingestion while the source emits events late. Or events arrive on time while processing slows down. Pick the timestamp matching user commitments.

### Freshness by latest publish timestamp

If an exporter records `data_last_successful_publish_timestamp_seconds` as a Unix gauge, data age is:

~~~promql
time()
- max by (dataset) (
    data_last_successful_publish_timestamp_seconds
  )
~~~

If a dataset must refresh every 15 minutes, alerts can fire once publish age exceeds 20 minutes for a short sustained period. Thresholds should include cadence, normal processing time, and a margin for late data.

Never use job completion time instead of data publish time if validation or commit steps follow. A green job does not achieve freshness if data is not yet visible to consumers.

### Freshness by event time and watermark

In streaming, events can arrive out of order. A watermark expresses how far the system believes most events prior to a given event time have arrived. A stalled watermark can signal zero pipeline progress even while consumers still pull occasional messages.

Signals to watch:

- Gap between wall clock and watermark.
- Age of the oldest event still buffered or queued.
- Per-partition consumer lag.
- Timestamp of the latest processed and published event.
- Count of events arriving past allowed lateness.

For intermittent sources, calculate freshness against source schedules or expected event times rather than blindly subtracting `event_time` from `now` on every dataset.

## 6. Detecting batch jobs that produce no new data

A batch job can exit cleanly yet produce no output, write empty output, or republish an old partition. Monitor both job status and output contracts.

A useful metric set:

- `batch_job_last_success_timestamp_seconds{job, dataset}`.
- `batch_job_last_expected_partition_timestamp_seconds{job, dataset}`.
- `data_last_successful_publish_timestamp_seconds{dataset}`.
- `data_output_records{job, dataset, partition}`.
- `data_partition_status{dataset, partition, status}`.
- `batch_job_duration_seconds` or corresponding histogram.

Example alert when a dataset has not published in 45 minutes:

~~~yaml
groups:
  - name: data-freshness
    rules:
      - alert: DatasetPublishStale
        expr: |
          time()
          - data_last_successful_publish_timestamp_seconds
          > 2700
        for: 5m
        labels:
          severity: page
          owner_team: data-platform
        annotations:
          summary: "Dataset not published on time"
          description: "Latest publish timestamp is older than 45 minutes."
~~~

A 45-minute threshold fits only datasets refreshing more frequently. For daily batches, compute from specific deadlines instead of applying one minute-based threshold.

### Checking for disappearing metrics

If an exporter stops running, timestamp metrics can vanish. `time() - metric > 2700` will not fire on missing series. Add a telemetry or heartbeat alert:

~~~promql
absent_over_time(
  data_last_successful_publish_timestamp_seconds{dataset="orders"}[10m]
)
~~~

This alerts that no metric was observed over 10 minutes; it does not by itself prove the dataset failed to publish. Runbooks must check exporter health, pipeline logs, and catalogs to distinguish lost telemetry from genuinely stale data.

## 7. Detecting jobs that succeed with missing or empty output

Exit code 0 confirms only that the process ended per the job's own definition. It does not prove output correctness. Cases to track:

- Job succeeds without finding any inputs.
- Job processes a subset of partitions and ignores errors.
- Output writes to staging without committing or publishing.
- Output ends up empty due to bad filters or schema drift.
- Job writes duplicate records from non-idempotent retries.
- Job publishes before all partitions finish.

Emit metrics for input counts, output counts, rejected counts, skipped counts, and publish status. For multi-step pipelines, propagate run IDs and partition IDs to correlate logs, metrics, and traces.

Example checking empty output in a batch expected to hold data:

~~~promql
data_output_records{dataset="orders"} == 0
~~~

In practice, pair this with expected counts from manifests or business calendars. Avoid paging when a dataset can legitimately be empty on holidays or outside operating hours.

## 8. Distinguishing quiet sources from broken pipelines

Zero new records can happen because:

1. The source genuinely generated no events.
2. The source emitted data, yet connectivity or ingestion failed.
3. The pipeline received data, yet failed to process it.
4. Data processed, yet failed to publish.
5. Monitoring metrics or exporters stopped working.

These cases require independent signals:

| Checkpoint | Signal | Question |
|---|---|---|
| Source | Source heartbeat, sequences, manifests, or control totals | Is the source emitting data? |
| Ingestion | Received event count, last received timestamp | Is the pipeline receiving data? |
| Processing | Consumer lag, processed count, failed count | Is data being processed? |
| Validation | Invalid, duplicate, orphan counts | Does processed data meet rules? |
| Publish | Last publish timestamp, partition status | Can consumers see the data? |
| Monitoring | Scrape health, exporter heartbeat | Are we observing true state? |

If source heartbeats climb while ingestion stays flat, check connectivity or connectors. If ingestion climbs while processed stays flat, check consumers and queues. If processed climbs while publish timestamps sit still, inspect commits, catalogs, or publish steps.

## 9. Designing thresholds around schedules and criticality

A fixed threshold creates false positives for irregularly scheduled pipelines. Choose the right model:

- **Deadline-based:** alert when a partition remains incomplete past its published deadline.
- **Interval-based:** alert when time since last publish exceeds cadence plus safety margin.
- **Volume-based:** alert when observed count falls below expected count or a valid baseline.
- **Ratio-based:** alert when invalid, duplicate, or missing ratios cross thresholds.
- **Progress-based:** alert when watermarks, offsets, or completed partition counts stall.
- **Contract-based:** alert when schemas, invariants, or referential checks fail.

Separate severity levels:

| Level | Example | Action |
|---|---|---|
| Warning | Freshness nearing deadline; invalid ratio rising without consumer impact yet | Monitor, inspect trends, and open a ticket |
| Page | Critical dataset breaches freshness SLO or missing partitions serve wrong data to users | Page owner, halt publish if needed, investigate immediately |
| Critical / incident | Widespread invalid data, financial discrepancies, or risk of bad business decisions | Trigger incident, quarantine output, and notify affected consumers |

Severity must match impact and potential harm. One missing partition in a secondary report may be a warning; one missing partition in a ledger or pricing feed can be an incident regardless of row count.

## 10. Example alert rules for invalid data and completeness

### Invalid ratio exceeding threshold

~~~yaml
groups:
  - name: data-quality
    rules:
      - alert: DatasetInvalidRecordRatioHigh
        expr: |
          (
            sum by (dataset) (
              rate(data_records_invalid_total[15m])
            )
            /
            sum by (dataset) (
              rate(data_records_checked_total[15m])
            )
          ) > 0.01
        for: 5m
        labels:
          severity: warning
          owner_team: data-platform
        annotations:
          summary: "Invalid record ratio elevated"
          description: "More than 1% of checked records failed rules over 15 minutes."
~~~

The 1% threshold is an example only. For uniqueness or financial integrity rules, a single violation may warrant paging. Also ensure checked counts exceed zero and invalid/checked metrics share the exact scope.

### Expected partition incomplete

~~~yaml
groups:
  - name: data-completeness
    rules:
      - alert: ExpectedPartitionNotCompleted
        expr: |
          data_partition_expected == 1
          unless on (dataset, partition)
          data_partition_completed == 1
        for: 10m
        labels:
          severity: page
          owner_team: data-platform
        annotations:
          summary: "Expected data partition not completed"
          description: "Check manifest, ingestion, processing, and publish for this partition."
~~~

Set `for` according to normal processing duration. If expected metrics are generated right before job execution, allow an appropriate grace period. When datasets span multiple days or regions, keep `partition`/`date`/`region` labels so independent slices are not merged.

## 11. Using grouping to consolidate symptoms while preserving dataset and partition

A single upstream outage can make many datasets go incomplete or stale simultaneously. Grouping cuts duplicate alerts, yet group keys must preserve enough detail for action.

Labels typically needed:

- `dataset`: dataset or data product.
- `pipeline`: responsible pipeline.
- `owner_team`: team receiving the alert.
- `environment`: production, staging, or other environments.
- `region` or `partition`: impacted scope.
- `rule`: which completeness, validity, or freshness check failed.

Grouping all datasets solely by `owner_team` leaves responders guessing which dataset broke. Adding ultra-high-cardinality `partition_id` values to every group key fragments notifications excessively. Keep dataset and operationally meaningful scope in group keys; leave granular partition details inside alert instances and dashboards.

When one shared source breaks multiple datasets, correlate them into a single incident while preserving source and per-dataset alerts to verify full data recovery.

## 12. Runbook when missing, invalid, or late data is detected

Good alerts point straight to the first check. A general runbook follows this sequence:

1. **Identify scope:** dataset, partition, data date, region, tenant, and impacted consumers.
2. **Verify contract:** publish schedule, expected partitions, freshness objective, and allowed lateness.
3. **Check source:** manifests, heartbeats, sequences, control totals, and schema changes.
4. **Check ingestion:** connectivity, connectors, queues, consumer lag, and received counts.
5. **Check processing:** job run IDs, retries, skipped/rejected records, checkpoints, and watermarks.
6. **Check validity:** failing rules, bad record samples, nulls, duplicates, orphans, and business invariants.
7. **Check publish:** commits, partition visibility, catalogs, and latest timestamp visible to consumers.
8. **Assess impact:** which dashboards, APIs, or business decisions are reading invalid/stale data.
9. **Quarantine if needed:** flag dataset as incomplete, halt publishing, or switch consumers to a safe snapshot per procedure.
10. **Recover and reconcile:** rerun partitions, backfill, deduplicate, or apply corrections; compare control totals before reopening.
11. **Verify recovery:** freshness, completeness, and validity all pass criteria; consumers confirm data usability.

Never blindly delete bad data or rerun backfills without understanding idempotency. A repair operation can introduce duplicates or overwrite valid records.

## 13. Backfills, late data, and repeat alerts

Backfills are routine in data operations yet shift metrics sharply:

- Backfills spike input and output counts abruptly.
- Late data can make event-time freshness look poor despite recent publishes.
- Reprocessing can create duplicates if jobs lack idempotency.
- A partition undergoing repair may still fail completeness even though a rerun finished cleanly.

Distinguish among:

- When original data was generated.
- When data arrived at the system.
- When it was first processed.
- When it was published or corrected.

When a late-arrival window applies, freshness alerts should evaluate watermarks or final deadlines instead of paging immediately whenever older events appear. During approved backfills, adjust expectations for the specific partitions and time windows; never silence an entire dataset or leave silences open indefinitely.

After backfilling, verify both counts and quality. "Rerun succeeded" does not prove data is duplicate-free, complete, and visible to consumers.

## 14. Avoiding common data-alerting design mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Alerting only on job exit codes | Green jobs with missing or invalid outputs | Monitor outputs, publish status, completeness, and validity |
| Using yesterday's volume as expected | Seasonal or holiday false positives | Use manifests, control totals, and calendar-aware baselines |
| Lacking expected-partition metrics | Completely missing partitions go undetected | Build expected sets from schedules or authoritative sources |
| Measuring only event time | Quiet sources look like slow pipelines | Track source heartbeats and ingestion timestamps |
| Measuring only processing time | Late-arriving data processed quickly still looks healthy | Compare event time, ingestion time, and publish time |
| Grouping all errors as "data quality failed" | Unclear which rule or dataset needs attention | Attach dataset, rule, partition, and owner |
| Using ratios without checking volume | Single bad record triggers 100% or rare critical bugs get missed | Combine counts, severity, and business impact |
| Ignoring disappearing metrics | Dead exporters prevent freshness alerts from firing | Maintain heartbeats, absent checks, and separate telemetry alerts |
| Closing alerts when jobs succeed | Data not yet published or reconciled | Verify consumer-facing state |
| Non-idempotent backfills | Duplicates or data overwrites | Verify keys, checkpoints, and reconciliation |

## 15. Design and operations checklist

### Data contracts

- [ ] Datasets have owners and documented consumers.
- [ ] Refresh schedules and freshness objectives are clear.
- [ ] Expected partitions, manifests, or control totals have authoritative sources.
- [ ] Validity rules and business exceptions are defined.
- [ ] Late-data, watermark, and backfill policies are published.

### Telemetry and alerting

- [ ] Expected/observed records and partition completions are tracked.
- [ ] Invalid, duplicate, orphan, and schema failures are tracked.
- [ ] Last successful publish and event-time lag are tracked.
- [ ] Source heartbeats, ingestion, processing, and publishing are monitored separately.
- [ ] Metric labels stay stable and avoid high cardinality.
- [ ] No data is distinguished from no telemetry.
- [ ] Thresholds account for schedules, volume, SLOs, and impact.
- [ ] Alerts include owner, dataset, partition, dashboard, and runbook.

### Recovery

- [ ] Procedures exist to quarantine or prevent consumers from using bad data.
- [ ] Backfills verify idempotency and checkpoints.
- [ ] Reconciliation runs after reruns.
- [ ] Consumers are notified once data recovery is verified.
- [ ] Incidents close only when completeness, validity, and freshness meet criteria.

## 16. Self-check exercise

An orders pipeline runs every 15 minutes. At 10:30, dashboards still show data from 09:45. The latest job reported success at 10:20. Source manifests list 12 expected partitions, yet only 10 published. The remaining two partitions have input files; across the 10 published partitions, 0.8% of records violate the currency rule.

**Question 1:** Does the successful job at 10:20 prove the dataset is fresh?

**Suggested answer:** No. Check the publish timestamp visible to consumers. A job can finish without publishing all partitions.

**Question 2:** Can completeness be considered met because 10 of 12 partitions published?

**Suggested answer:** No, if the contract requires all 12 partitions. Partition completeness is 10/12, roughly 83.3%; locate the two incomplete partitions and prevent consumers from treating the dataset as complete.

**Question 3:** Is a 0.8% invalid ratio always a warning?

**Suggested answer:** No. Inspect the currency rule, record counts, transaction types, and impact. If wrong currencies corrupt financial totals, even a small ratio may require paging or blocking publish.

**Question 4:** Where should you check first?

**Suggested answer:** Verify the manifest and the two missing partitions; inspect source arrival, ingestion, processing, checkpoints, and publishing. Then inspect invalid record samples to distinguish schema bugs, mapping bugs, or bad source data.

**Question 5:** Once backfilling the two partitions finishes, can the incident close immediately?

**Suggested answer:** Not yet. Reconcile counts, check duplicates/validity, confirm publish, and verify consumer dashboards/APIs show accurate data.

## Key takeaways

To catch missing, invalid, or late-updated data, monitor data outcomes rather than job status alone. Completeness requires knowing what should exist; validity requires schema and business rules; freshness requires timestamps and deadlines aligned with user commitments. Monitor source, ingestion, processing, validation, and publishing separately to pinpoint causes. During recovery, keep backfills safe and reconciled, and close incidents only after data is complete, valid, and ready for consumers.
