# Monitoring Pipeline SLAs and Data Processing Costs on Alibaba Cloud

> **Chapter:** Data & Analytics Platforms  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot systems on Alibaba Cloud with transactional data in RDS, objects on OSS, integration pipelines via DTS/DataWorks, processing on EMR/Spark or MaxCompute, metadata through DLF, and aggregated data for APIs/BI. The focus is on **defining, measuring, and operating data delivery commitments (SLA/SLO/SLI)** while **controlling end-to-end processing costs**.

## 1. The Problem: The Pipeline Reports Success Yet the Dashboard Is Still Late

An e-commerce platform runs the following processing chain:

1. Spring Boot `order-service` writes transactions to Alibaba Cloud RDS MySQL.
2. A DTS/CDC or ETL job lands events into OSS Raw.
3. DataWorks orchestrates Spark/EMR or MaxCompute to clean and aggregate the data.
4. Tables have metadata registered/updated in Data Lake Formation (DLF).
5. BI reports and APIs read daily revenue from the Serving/Gold layer.

The business team requires: **“Before 08:00 every day Vietnam time, yesterday’s numbers must be complete, within agreed accuracy tolerances, and viewable.”**

Yet at 07:55, the DataWorks screen shows *Success*, while the dashboard is still reading an old partition because the catalog publish step failed. Another day, the report appears on time but misses late-arriving transactions. The next month, the SLA is still met, but compute costs double because jobs keep rerunning.

**Real operational challenge:** Counting green jobs is not enough. You must combine **freshness**, **completeness**, **correctness**, **availability**, **timeliness**, **recovery**, **cost**, and **business impact** across the entire data path.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish SLA, SLO, SLI, OLA, error budgets, and ordinary performance metrics.
2. Write a data contract specifying dataset, timestamps, timezone, watermark, business owner, and consumers.
3. Measure ingest/transform/publish latency, missing data, duplicates, schema drift, availability, and cost.
4. Design tracing/lineage/correlation IDs across RDS → DTS → OSS → DataWorks/EMR → DLF → BI.
5. Build dashboards and alerts with realistic thresholds, reduce false positives, and track error budgets.
6. Handle slow pipelines, late-arriving data, publication failures, backfills, and safe recovery.
7. Explain cost components: ingest/compute services, OSS storage/requests, scans, transfer, catalog/logging, backups, and retries.
8. Optimize costs without degrading data correctness or violating SLAs.
9. Complete labs on measuring SLIs, detecting breaches, comparing costs across two options, and writing runbooks.

**Note:** DataWorks, DTS, EMR, MaxCompute, DLF, Hologres, OSS, CloudMonitor, SLS, and ARMS vary across versions, billing models, Regions, and capabilities. **Menu names, SLA alerting capabilities, metric integrations, pricing, and APIs must be verified against official documentation for the exact product in use.** Forms and pseudocode in this lesson are architectural/practical templates, not self-asserted valid OpenAPI configurations.

## 2. Reference Architecture and Measurement Scope

```mermaid
flowchart LR
    App["Spring Boot order-service"] --> RDS[("RDS MySQL\nOLTP truth")]
    RDS --> DTS["DTS / CDC\ncapture"]
    DTS --> Raw["OSS Raw\nappend + checkpoints"]
    Raw --> ETL["DataWorks orchestration\nEMR Spark / MaxCompute"]
    ETL --> Curated["OSS Silver\nvalidated dataset"]
    Curated --> Gold["Gold / serving tables"]
    Gold --> BI["BI dashboard / API"]
    DLF["DLF Catalog"] -. "Schema/partition metadata" .-> Curated
    DLF -. "Metadata for readers" .-> Gold
    Monitor["SLI monitor + CloudMonitor/SLS\nbilling + alerts"] -. "Collect events" .-> DTS
    Monitor -. "Job status/duration" .-> ETL
    Monitor -. "Publish/read checks" .-> Gold
    Monitor -. "Business verification" .-> BI
```

**Critical measurement points:** RDS transaction commit, CDC source position, object arrival on OSS, ETL job completion, data quality pass, table snapshot/partition publish, catalog visibility, and the timestamp when downstream queries return fresh data.

Do not confuse the control path with the data path:

- **Control plane succeeded:** the scheduler ran and the job reported `Succeeded`.
- **Data plane ready:** accurate data has been published and is readable by the engine.
- **Business outcome:** dashboards/APIs serve the right data version, computed accurately and completely per contract.

### 2.1. Example Dataset Contract

```text
Dataset: commerce.daily_revenue
Business owner: Finance Analytics
Technical owner: Data Platform
Source of truth: RDS orders/payment ledger
Grain: business_date + currency + tenant_scope
Business day timezone: Asia/Ho_Chi_Minh
Delivery deadline: 08:00 daily on next calendar day
Freshness target: latest committed reporting partition by deadline
Completeness: >= 99.9% eligible records by agreed watermark
Correctness: reconciled net_revenue per finance rule
Availability: approved query endpoint serves valid dataset
Late data policy: corrections accepted up to 72 hours
Recovery objective: agreed with owners per severity
Cost budget: approved cost per day and per successful partition
```

This is a **sample data contract**, not a YAML or schema imposed by Alibaba Cloud. Numbers like 99.9% and 72 hours are assumptions that must be **agreed with the business**, not default values.

## 3. Distinguishing SLA, SLO, SLI, KPI, and OLA

| Concept | Meaning | Example |
| --- | --- | --- |
| **SLI** — Service Level Indicator | Objective measurement reflecting service level | Ratio of days with valid dataset ready before 08:00 |
| **SLO** — Service Level Objective | Internal target for an SLI over a window | ≥ 99% of eligible delivery periods |
| **SLA** — Service Level Agreement | Commitment between provider and consumer, possibly carrying consequences on breach | Financial report ready on schedule per agreement |
| **OLA** — Operational Level Agreement | Support agreement between internal teams | ETL receives input data before 06:30 |
| **KPI** | Broader operational/business metric | Cost per million valid records, number of pipelines |
| **Error budget** | Acceptable SLO shortfall within a window | 1 missed period out of 100 periods at a 99% SLO |

An SLA should not be phrased vaguely as “DataWorks jobs succeed 99.9% of the time” when users need a **usable dataset**. Job success is only one of several signals.

### 3.1. Calculating by Delivery Period

A pipeline runs across 100 reporting periods in a window:

- SLO: on-time and valid data ≥ 99%.
- Maximum allowed misses when applying the ratio across the full window: 1 period.
- If 2 periods fail: actual ratio = 98/100 = 98%, **SLO missed**.

```text
delivery_sli = successful_eligible_deliveries / eligible_deliveries

Example:
  successful = 98
  eligible = 100
  delivery_sli = 98 / 100 = 98%
```

If the window contains only 30 daily periods, **a single missed day** yields 29/30 ≈ 96.67%, already below a 99% SLO. Do not apply error-budget ratios to small sample sizes while ignoring discreteness.

### 3.2. Calculating Availability by Time Buckets

For a continuous data query service, availability can be measured across eligible **time buckets**, such as 1 minute:

```text
availability_sli = good_1_minute_buckets / eligible_1_minute_buckets

99.5% SLO over 24 hours:
  total = 24 × 60 = 1440 buckets
  tolerated bad duration ≈ 1440 × 0.005 = 7.2 minutes
```

7.2 minutes is an approximate proportional interpretation; when counting pass/fail 1-minute buckets, rounding behavior must be specified in the SLO policy. **Do not blend batch-period SLAs and per-minute SLAs into one number** when their denominators, criteria, and meanings differ.

## 4. Choosing the Right Unit of Measurement: Run, Partition, Record, and Business Result

A pipeline can execute multiple times for one reporting period (retries, reruns, backfills). Picking the wrong unit of measurement artificially inflates results.

| Unit | Used For | Common Mistake |
| --- | --- | --- |
| Scheduler run | Investigating operational events | Multiple retries distort the denominator |
| Dataset delivery | Consumer SLA | Failing to check written data; counting only `job succeeded` |
| Partition/time window | Freshness & completeness | Partition exists even though incomplete |
| Business record | Correctness, duplicates, missing rows | Counting duplicate events as valid records |
| Query response | Availability and serving latency | A query returning “200 OK” on a stale snapshot |
| Byte/GB scanned | Cost efficiency | Scan bytes drop yet total spend rises due to retries |
| Business value | Revenue/inventory discrepancy | Checking row count while ignoring monetary amounts |

**Recommendation:** report SLOs per **dataset delivery period** (one business date with a deadline), paired with completeness/correctness SLIs. Job run metrics serve diagnostics and operations, never replacing business SLAs.

### 4.1. Defining Eligible Windows

Do not arbitrarily exclude due periods or skipped days from the denominator. For instance, if a pipeline runs daily, must it also deliver on public holidays? If consumers agree to business-day-only delivery, document the schedule, timezone, holiday calendar mechanism, and exceptions in the contract.

## 5. End-to-End Pipeline SLA: Never Measure Just One Stage

An illustrative chain:

```mermaid
sequenceDiagram
    participant DB as RDS
    participant CDC as DTS/CDC
    participant Lake as OSS Raw
    participant Job as EMR/Spark
    participant Meta as DLF/Publish
    participant BI as BI/API
    DB->>DB: Commit order event at T0
    DB->>CDC: Source change captured
    CDC->>Lake: Raw persisted at T1
    Lake->>Job: Scheduled transformation starts
    Job->>Lake: Curated/Gold written at T2
    Job->>Meta: Publish partition/snapshot at T3
    Meta->>BI: New version visible/readable at T4
    Note over DB,BI: User-facing freshness is measured at T4
```

If ETL finishes at 07:30 yet DLF metadata fails to update until 09:00, the pipeline **misses** its 08:00 delivery. If the catalog updates before files finish writing and users read half a dataset, it also fails.

### 5.1. Budgeting Latency per Stage

```text
source_change_to_raw_latency = T1 - T0
raw_to_transform_latency     = T2 - T1
publish_latency              = T3 - T2
consumer_visibility_latency  = T4 - T3

end_to_end_freshness_lag     = T4 - T0
```

Calculate against a defined **event or watermark**, and never sum stage p95 latencies as the end-to-end p95; the percentile of a sum does not equal the sum of individual percentiles.

### 5.2. Defining “Success” Strictly

A period succeeds only when all of the following hold:

1. The source period closes per the agreed watermark/lateness rule.
2. The pipeline produces the correct output version/partition for the period.
3. Schema matches the contract and data quality checks pass.
4. Count/sum reconciliation meets tolerances.
5. Output is published consistently according to the table format/manifest.
6. DLF metadata and query engines see the right version.
7. An approved consumer identity can query the data.
8. Completion happens **before the specified deadline**.

This is a **logical contract for the data team**; organizations may adopt different criteria, provided they are defined and measurable.

## 6. Freshness: Multiple Ways to Measure “How Fresh”

**Freshness** can mean:

- Latency between source event time and when the record appears at the serving layer.
- Gap between current wall-clock time and the latest processed/published watermark.
- Age of the newest validated version/partition.
- On-time delivery of a batch against a business deadline.

### 6.1. Event Time, Ingestion Time, and Processing Time

| Timestamp | Question | Example |
| --- | --- | --- |
| Event time | When did the business event happen? | RDS commit / payment occurrence |
| Ingestion time | When did the pipeline receive the event? | DTS/stream collector receipt |
| Processing time | When did the job transform the event? | Spark batch execution |
| Publish time | When did it become visible to consumers? | Gold table snapshot ready |
| Observation time | When did the monitor measure it? | Monitor query checking dataset |

If mobile/offline sources send events 2 hours late, the pipeline may process them upon receipt while event time remains old. Choose the freshness metric aligned with user expectations.

### 6.2. Watermark Is Not Max Timestamp

A **watermark** is typically an event-time boundary up to which the system assumes prior data has been processed under its late-arrival policy, depending on the engine. One very recent event timestamp does not prove all older events have arrived.

Example:

```text
Events observed: 10:01, 10:04, 10:09
Maximum event time: 10:09
Watermark policy (lateness 5 min): roughly 10:04
```

This is an intuitive illustration. Watermark algorithms in Spark Streaming, Flink, or batch pipelines have distinct semantics. Never use `MAX(event_time)` as a proxy for “all events have arrived” when sources deliver out of order.

### 6.3. Reporting Day Timezone

A report for “November 29 revenue in Vietnam time” requires `Asia/Ho_Chi_Minh` boundaries, which differ from UTC dates.

```text
Business day: 2026-11-29 Asia/Ho_Chi_Minh
UTC start:    2026-11-28T17:00:00Z
UTC end:      2026-11-29T17:00:00Z (exclusive)
```

Define the business day and delivery deadline explicitly; for example, November 29 data due at **08:00 on November 30 Vietnam time** equals `2026-11-30T01:00:00Z`. This is an example timestamp and does not override policies across all tenants/Regions.

Use `ZoneId`/IANA time zones in markets with DST; never apply today’s fixed offset retroactively across all historical dates.

## 7. Completeness, Accuracy, and Correctness

A job finishing on time yet missing 2% of orders can be worse than one arriving a few minutes late. Measure separately:

- **Completeness:** ratio of delivered records/units relative to eligible source records at a consistent cutoff.
- **Uniqueness:** duplicate records by business key after deduplication.
- **Validity:** ratio of fields/schemas/ranges conforming to rules.
- **Consistency:** whether tables/layers preserve business relationships.
- **Accuracy:** alignment with the source of truth under agreed reconciliation rules.
- **Timeliness:** whether publication met the period/deadline.
- **Availability:** whether queries and read access per contract work.

### 7.1. The Completeness Denominator Matters Greatly

Suppose 1,000 orders exist in RDS at the agreed cutoff, including 20 cancelled orders. Dataset `paid_orders` must contain only the 800 `PAID` orders at that same cutoff. Measuring completeness against all 1,000 would be wrong; define eligible records first.

```text
completeness =
  distinct_eligible_business_keys_in_curated
  /
  distinct_eligible_business_keys_in_source_at_same_cutoff

Example:
  expected_paid_orders = 800
  delivered_unique_paid_orders = 796
  completeness = 796 / 800 = 99.5%
```

Source record counts also change continuously from updates, deletes, and refunds. **Pin a reproducible checkpoint, snapshot, CDC offset, or watermark** so the denominator does not shift mid-measurement.

### 7.2. Reconciling Money and Counts

Compare RDS snapshots against Gold under identical semantics:

```sql
-- Illustrative skeleton SQL; run on the appropriate engine.
SELECT
    business_date,
    currency,
    COUNT(DISTINCT order_id) AS orders,
    SUM(net_amount) AS revenue
FROM commerce.orders_curated
WHERE business_date = '2026-11-29'
  AND status = 'PAID'
GROUP BY business_date, currency;
```

`net_amount` follows the business contract; refunds, taxes, fees, and exchange rates may require different expressions. Never declare accuracy just because `COUNT(*)` matches while amounts are doubled or refunds omitted.

### 7.3. False Missing-Record Alerts Before Source Cutoff

If CDC lags by 20 minutes, comparing against live RDS right now shows missing records even while the pipeline remains within its latency budget. Monitors should record **the source cutoff used**, compare **at the same logical point in time**, and evaluate the overall delivery deadline separately.

## 8. Availability of Data and Metadata

There are at least four layers of availability:

1. Scheduler/DataWorks/job management APIs are reachable.
2. The compute engine runs and completes queries.
3. The DLF catalog returns accurate table/schema/partition definitions.
4. Actual data can be read by authorized users.

A DLF metadata API outage can prevent engines from loading a table even when OSS still holds every object. Conversely, metadata may remain intact while expired OSS permissions or deleted objects cause queries to fail.

### 8.1. Synthetic Query from the Right Principal

Do not verify table existence solely with an administrator account. Use a **representative read-only consumer principal** (properly authorized) to run a lightweight query on a published partition:

```sql
SELECT COUNT(*) AS available_rows
FROM commerce_analytics.daily_revenue
WHERE business_date = '2026-11-29';
```

Adapt the query to the actual engine dialect, schema, and partition; returning 0 rows may be technically successful yet **not** valid data if transactions were expected that day. Pair this with checks on version, manifest, reconciliation, and sample data.

## 9. Defining SLIs/SLOs as a Machine-Readable Data Contract

```yaml
# ILLUSTRATIVE INTERNAL CONTRACT, NOT DATAWORKS API YAML.
dataset: commerce.daily_revenue
environment: production
owner:
  technical: data-platform
  business: finance-analytics
schedule:
  frequency: daily
  business_zone: Asia/Ho_Chi_Minh
  data_period: previous_local_calendar_day
  publish_deadline: "08:00"
eligibility:
  calendar: all_calendar_days
  maintenance_exclusions: only_explicitly_approved
service_level_objectives:
  on_time_delivery_ratio: 0.99
  minimum_completeness: 0.999
  max_duplicate_business_keys: 0
  finance_reconciliation: "exact per approved rounding rule"
  availability_probe: "approved reader can query published version"
source_cutoff:
  policy: "defined CDC watermark / consistent snapshot"
late_data:
  allowed_window_hours: 72
  restatement_policy: versioned correction
alerting:
  warn_before_deadline_minutes: 30
  critical_at_deadline: true
ownership:
  escalation: data-oncall
  runbook: internal-owned-runbook
cost:
  daily_budget: approved-by-finance
  measurement: by_dataset_and_pipeline_run
```

Metrics, frequencies, formats, and runbook links must be agreed by owners. Mark status `ready` only after passing every policy gate. Do not confuse an **example specification** with a directly usable product API.

### 9.1. Versioning the SLA Contract

When moving a deadline from 08:00 to 07:00 or changing the business timezone:

- Obtain sign-off between business and data platform teams.
- Record version and effective date.
- Do not retroactively apply the new deadline to closed periods unless agreed.
- Update job schedules, monitor logic, and alert routing.
- Verify dependent reports and BI consumers.

## 10. Designing Metadata per Pipeline Run

Every run needs an immutable identifier linked to inputs, outputs, and owners.

```text
pipeline_id
run_id
attempt_id
dataset_id
environment
code_version
configuration_version
source_snapshot_or_cdc_offset
source_cutoff_utc
data_period_start_utc
data_period_end_utc
job_started_at_utc
job_finished_at_utc
output_location_or_table_snapshot
publish_at_utc
consumer_visible_at_utc
row_count_input
row_count_output
distinct_business_keys
data_quality_status
delivery_status
compute_resource_usage
bytes_read_written
cost_allocation_tags
```

### 10.1. Run and Attempt Are Distinct Entities

One run `daily-revenue:2026-11-29` may have 3 attempts due to network failures/retries. SLA delivery has **one outcome** for the day, whereas cost must aggregate across **all three attempts**, including failures.

Never use `attempt_id` as the delivery SLI denominator, since frequent failures generate extra attempts and distort the SLA meaning.

### 10.2. Illustrative State Machine

```mermaid
flowchart TD
    Planned["PLANNED"] --> Running["RUNNING"]
    Running --> Failed["FAILED / RETRYABLE"]
    Failed --> Running
    Running --> Validating["VALIDATING"]
    Validating --> Quarantine["QUALITY_REJECTED"]
    Validating --> Publish["PUBLISHING"]
    Publish --> Ready["READY\nversion committed + query verified"]
    Ready --> Restate["RESTATED\nlate correction"]
    Restate --> Ready
    Failed --> Incident["INCIDENT / MANUAL INTERVENTION"]
    Quarantine --> Incident
```

These states are an **internal model**; do not assert that DataWorks/EMR/DLF use identical status enums. Sync via system events and handle cases where the monitor/observer itself fails.

## 11. Gated Data Publication Workflow

A pipeline should not write directly into the Gold table and immediately declare success when the final task exits with code 0.

**Recommended flow:**

1. Ingest into Raw with IDs, cutoffs, and verifiable provenance.
2. Transform into staging or an unpublished snapshot.
3. Validate schema, row counts, uniqueness, totals, and tenant boundaries.
4. Publish output **atomically via the table format when supported**; for plain Parquet, use explicit manifests/gating.
5. Update DLF partition/table metadata or version-appropriate catalog integration.
6. Wait for or refresh query engine metadata as needed.
7. Test the dataset using an approved query principal.
8. Record `READY` and `consumer_visible_at_utc`.
9. Emit readiness events and update SLIs.
10. Evaluate the delivery deadline and send notifications only afterward.

### 11.1. Successful OSS Object PUTs Do Not Guarantee a Consistent Snapshot

OSS is object storage; copying, deleting, or moving multiple objects across a prefix is not a single atomic transaction. Writing files straight into the final directory mid-job lets downstream readers scan partial data. With Iceberg/Hudi/Delta on supported stacks, rely on table-format commit/snapshot mechanics; with plain Parquet, implement explicit manifests or publish gating.

### 11.2. Never Mark Ready from the Scheduler Alone

An ETL task can exit with code 0 even while post-processing DLF catalog updates fail. Maintain an independent **consumer-facing verifier**, especially for financial reports.

## 12. DataWorks: Scheduler, Dependencies, Quality, and Operations

Alibaba Cloud **DataWorks** can orchestrate and manage data workflows depending on version, Region, and edition. When using DataWorks, verify:

- Workflow/task schedules and inter-node dependencies.
- Execution schedule relative to business calendar/timezone.
- Timeouts, retries, backfills, and retry policies when sources are not ready.
- Data quality, monitoring, SLA, and alerting features supported by your edition.
- Node logs, owners, notifications, and APIs.
- Resource groups and per-group billing.
- Dev/staging/production permission isolation.
- Concurrency/quotas when running multiple backfills.

**Do not assume a DataWorks “SLA rule” in every edition automatically measures business dataset completeness and correctness.** When SLA management is available, configure checks/monitors covering consumer visibility and data quality, and add external monitors where gaps remain.

### 12.1. Sample Dependency Schedule

```text
01:30 VN  CDC checkpoint reviewed
02:00 VN  Raw batch cut-off + landing
03:00 VN  Silver transformation
04:30 VN  Gold aggregation
05:00 VN  Data quality/reconciliation
06:00 VN  Publish table/snapshot
06:15 VN  DLF/catalog read verification
07:30 VN  Near-deadline alert if not READY
08:00 VN  Business delivery deadline
```

This is an illustrative timeline; hours may not match actual data volumes. Convert explicitly between scheduler UTC schedules and `Asia/Ho_Chi_Minh` business calendars; product cron expressions do not automatically follow local time unless configured.

## 13. DTS/CDC: Monitoring Source Lag, Backlog, and Replay

For RDS → DTS/CDC:

- **Source capture lag:** gap between source commit/offset and the CDC read position.
- **Delivery lag:** time for a CDC record to land in Raw/stream sink.
- **Backlog:** pending records/bytes awaiting processing.
- **Error/retry:** network drops, schema changes, permissions, and maintenance windows.
- **Checkpoint:** restartable offset/position without dropping or mis-merging records.
- **Late events:** event timestamps can be old despite recent ingestion.
- **Duplicate events:** at-least-once delivery requires deduplication/upsert on business keys.

A DTS task showing `Running` does not prove lag = 0 or that all events have reached Gold. Exact metrics and API/event availability depend on DTS task type and Region.

### 13.1. Source Checkpoints Matter More Than Max Timestamp

A table whose max event time is near `NOW()` can still be missing thousands of rows in older partitions. Proving completeness requires source checkpoints, range reconciliation, or manifest/data-quality checks—never just `MAX(paid_at)`.

### 13.2. When Binlog/CDC Retention Is Insufficient

If a pipeline halts longer than source log retention, never blindly “resume from the latest offset” and assume zero loss. Execute a controlled backfill, snapshot, and reconciliation. Backfills consume RDS resources and can impact OLTP traffic; use read replicas, off-peak windows, or throttled queries to protect application SLOs.

## 14. EMR/Spark/MaxCompute: Measuring the Compute Stage

Key metric groups for compute processing typically include:

| Group | Examples | Why |
| --- | --- | --- |
| Duration | Total runtime, queue wait, stage duration | Pinpoint where jobs slow down |
| Compute | vCPU-hours, memory-hours, billed compute units by model | Cost and capacity |
| I/O | Bytes read/written, OSS GET/PUT/LIST | Scan and storage cost |
| Shuffle | Shuffle bytes/spill, skew, task stragglers | Spark efficiency |
| Files | File count/size, partition count, compaction ratio | Small-file problem |
| Data | Records input/output/rejected, duplicate keys | Quality |
| Attempts | Failures, retries, reruns, speculation | Multiplied costs |
| Resource wait | Scheduler queue, available worker capacity | Deadline risk |
| Version | Code/config/SQL hash, table snapshot | Reproducibility |
| Downstream | Publish/reconciliation/catalog visibility | Consumer SLA |

**Always identify the metric source**: EMR Spark UI/event logs, DataWorks task logs, MaxCompute job details, CloudMonitor, or billing records. Never assume metrics sharing a name share identical units across engines.

### 14.1. Slow Jobs Are Not Just About Missing CPU

Root causes can include:

- Source RDS locking or missing indexes.
- Data skew forcing one Spark task to process most of the data.
- Excessive tiny files slowing driver/listing operations.
- Shuffle spill, GC pauses, or serialization overhead.
- Cross-region OSS/network traffic.
- Resource group quota/concurrency limits.
- DLF metadata API latency.
- Overly expensive data quality passes.
- Upstream dependencies not yet published.

Measure the **critical path**, not simply the total number of nodes/tasks in the DAG.

## 15. Critical Path and Time Budgeting

A pipeline runs parallel tasks; the SLA is governed by the **longest chain affecting publication**, not the sum of all task durations.

```mermaid
flowchart LR
    Ingest["Ingest 40m"] --> Clean["Clean 65m"]
    Ingest --> Enrich["Enrich 30m"]
    Clean --> Join["Join 50m"]
    Enrich --> Join
    Join --> Quality["DQ 25m"]
    Quality --> Publish["Publish/verify 20m"]
```

In this example DAG, the critical path is Ingest 40 + Clean 65 + Join 50 + DQ 25 + Publish 20 = **200 minutes**. The path through Enrich takes only 165 minutes absent other constraints. Reserve buffer time for queuing, retries, networking, and incidents; never schedule completion right at 08:00 with zero recovery margin.

### 15.1. Deadline Planning Formula

```text
required_start_by =
  delivery_deadline
  - expected_critical_path_duration
  - retry_and_variance_buffer
  - verification_and_publish_buffer
```

For an 08:00 deadline, 200-minute critical path, and 40-minute buffer → start no later than roughly 04:00 if assumptions hold. Prefer historical duration percentiles over simple averages.

### 15.2. Near-Deadline Detection

Do not wait until 08:01 to alert:

- **Early warning:** predicted completion crosses deadline minus guard buffer.
- **Critical:** deadline arrives and dataset is not `READY`.
- **Recovering:** past deadline while replay/backfill runs, issuing evidence-based ETA updates.
- **Resolved:** consumer queries verify the right version, not merely a successful job restart.

## 16. Designing Accurate Alerts and Reducing Alert Fatigue

| Signal | Warning | Critical | Owner |
| --- | --- | --- | --- |
| CDC source lag | Rising steadily / near threshold | Risk of missing cutoff | Ingestion |
| Raw not landed | Approaching ETL start time | Past dependency deadline | Ingestion |
| Spark critical path | ETA eats into buffer | Forecast misses publish deadline | Data platform |
| DQ completeness | Drops below threshold at fixed cutoff | Insufficient data to publish | Dataset owner |
| Gold publish | Snapshot/catalog not yet visible | Past 08:00 and not `READY` | Data on-call |
| Serving availability | Query failure rate rising | Consumers cannot read | Engine/on-call |
| Cost per successful run | Abnormal spike | Breaches budget/billing guardrail | Platform/FinOps |
| Retry/backfill | Attempts exceed baseline | Recursive retry storm, overloaded source | Pipeline owner |

### 16.1. Required Alert Semantics

An actionable alert should include: dataset/run/date, deadline timezone, signal/actual/threshold, slow stage, last healthy run, source cutoff, owner, severity, links to logs/metrics, runbook link, and how to verify published data.

Avoid placing raw PII or cloud secrets in alert notifications. Use opaque identifiers and role-restricted links.

### 16.2. Never Treat Missing Metrics as Healthy

If a monitor fails to collect job status due to an expired credential, treat the `unknown` state as an observability failure, never an automatic PASS. Track last observation timestamps and monitor heartbeats.

### 16.3. Error Budgets and Incident Prioritization

With a 99% delivery SLO over 100 periods, missing 1 period exhausts the budget. High-risk changes (DDLs, major upgrades, partitioning changes) should face stricter review. Once the budget is exhausted, prioritize reliability work over risky new features according to organizational policy.

## 17. Predictive Alerting: History-Based ETA

Instead of merely checking whether a job started, estimate:

```text
predicted_finish =
  current_time
  + estimated_remaining_critical_path
  + expected_publish_and_verification

deadline_margin = delivery_deadline - predicted_finish
```

When `deadline_margin < 0`, the pipeline is likely to miss its SLA. Estimating remaining duration must account for remaining bytes/records, queue wait, file counts, data skew, and retries. **Never promise an exact ETA** by extrapolating from a single prior run.

### 17.1. Using Percentiles Properly

Use p90/p95/p99 stage durations or historical distributions to size buffers. However, summing per-stage p95 values does not equal the workflow’s p95; measure **actual end-to-end completion times** per period and analyze critical paths using traces/job events.

## 18. Tracking Lineage and Blast Radius During SLA Breaches

Lineage answers: “Which dashboards break if this task runs late?”

Example:

```text
RDS orders
  → DTS ingestion
  → OSS raw.orders_events
  → Spark silver.orders_curated
  → Gold daily_revenue
  → BI revenue dashboard
  → Spring Boot reporting API
```

When `silver.orders_curated` fails DQ, block `gold.daily_revenue` publication, or serve the prior snapshot **if the contract permits stale reads** while displaying an explicit as-of timestamp.

**Do not assume DLF automatically collects lineage for every DataWorks/EMR/BI asset.** Where automatic collection is unsupported, record lineage in job manifests, data contracts, or approved governance tools. Lineage must map to business owners, not just SQL table graphs.

## 19. Runbook When a Pipeline Misses Its Deadline

### 19.1. Triage Before Fixing

1. Record pipeline/dataset, business date, timezone, deadline, and `run_id`.
2. Identify the latest consumer-visible snapshot.
3. Locate the earliest stage reporting delay or error.
4. Check RDS/DTS source lag and cutoff.
5. Verify whether OSS Raw partitions/files arrived completely.
6. Inspect DataWorks workflow dependencies, retries, and queues.
7. Check Spark/MaxCompute query/job logs and resource contention.
8. Inspect DQ results and quarantined records.
9. Verify published snapshots, DLF partition metadata, OSS permissions, and query engine state.
10. Estimate business impact: affected revenue, orders, or tenants.

### 19.2. Stabilize Consumers

- Display the **last successful data version** or timestamp clearly.
- If allowed by contract, serve the prior snapshot labeled `stale`, never silently presenting it as current.
- Pause sensitive reports if completeness/correctness gates fail.
- Communicate using evidence-based ETAs and impact scope.
- Never patch Gold rows directly with manual SQL without audit logs and reconciliation.

### 19.3. Recover the Pipeline

- Rerun from a safe checkpoint or backfill an approved range.
- Ensure idempotent outputs: the same `run_id`/`business_date` must not duplicate rows or clobber valid outputs.
- Avoid full RDS scans during peak OLTP traffic.
- Re-validate schemas, counts, unique keys, totals, and tenant isolation.
- Publish the new version via the supported atomic/manifest mechanism.
- Verify from an approved consumer identity.
- Log observed delivery lateness and retry/backfill costs.

### 19.4. Postmortem

Distinguish the **trigger** (e.g., RDS failover) from the **root cause** (missing reconnect/backoff/capacity/monitoring). Propose source fixes, chaos/restore tests, and alert tuning. Never retroactively relax SLOs to erase an incident.

## 20. Backfills and Late Data: Accurate Data That Easily Inflates Cost

Backfills reprocess historical data when:

- CDC drops a window of events.
- Legacy schemas/logic contained bugs.
- Late-arriving events left reports incomplete.
- Business rules changed legitimately.
- Published data failed quality checks.
- Corrupted partition metadata/files require regeneration.

### 20.1. Backfills Must Have Guardrails

Before running:

1. Lock input period, source checkpoint, and business correction policy.
2. Identify target tables/snapshots and downstream consumers.
3. Estimate bytes, partitions, compute hours, and OSS requests.
4. Set concurrency, budget, quota, and priority limits so today’s batch is not starved.
5. Test one sample partition to verify idempotency.
6. Track a `reprocessing` state and data version for BI/APIs.
7. Never overwrite the latest reporting date simply because an older backfill finished recently.

### 20.2. The Cost of Reruns

If a day succeeds on the 4th attempt after 3 failures, the delivery SLI may still PASS if on time, yet costs accumulate across all 4 attempts. Therefore measure **cost per successful delivery**, retry counts, and bytes scanned per attempt.

### 20.3. SLA for Historical Restatements

If the contract allows corrections within 72 hours, track two separate commitments:

- **Initial on-time SLA:** did the initial version meet requirements by the deadline?
- **Correction SLA:** when a late event arrives, how quickly is the final report updated?

Never alter already-delivered reporting periods without a change/version log; financial reports require clear restatement and notification policies.

## 21. End-to-End Processing Cost Model

```mermaid
flowchart TD
    Input["RDS / events"] --> Ingest["DTS/ingestion cost"]
    Ingest --> Store["OSS GET/PUT/LIST + storage"]
    Store --> Compute["EMR / Spark / MaxCompute\ncompute/scan cost"]
    Compute --> Publish["DLF metadata/catalog\nAPI/requests if billed"]
    Publish --> Serve["BI / SQL serving"]
    Logs["CloudMonitor / SLS / logs"] --> Total["Total data pipeline cost"]
    Ingest --> Total
    Store --> Total
    Compute --> Total
    Publish --> Total
    Serve --> Total
    DR["Backups / replicas / egress"] --> Total
```

Total cost depends on products, instances/editions/Regions, billable units, storage tiers, resource groups, network paths, and retention. **There is no single fixed billing formula applicable to every Alibaba Cloud analytics stack.**

### 21.1. Cost Categories

| Component | Units to Track | Cost Drivers |
| --- | --- | --- |
| Data ingestion/DTS | Job duration, instance/spec, transfer per model | CDC backlog, 24/7 tasks |
| DataWorks orchestration/resource groups | Resource-time, resource groups, or provisioned pricing units | Workflow retries, high node concurrency |
| EMR/Spark | Node/instance resource-time, CPU/memory, disk | Overprovisioning, idle clusters, skew |
| MaxCompute | Compute/query/scan/storage per charging mode | Full scans, excessive recomputation |
| OSS | Stored bytes, GET/PUT/LIST, retrieval, egress | Small files, retention, cross-region |
| DLF/catalog | API/metadata storage/queries if billed | Overly frequent crawls/partition listing |
| Hologres/serving | Compute/instance/scan/storage per model | Dashboard refresh/query concurrency |
| Observability | Ingested logs, retention, metrics/traces | Verbose debug logs, unbounded labels |
| Backup/DR | Copies, snapshots, cross-region transfer | Keeping expired copies |
| Security/KMS | Encryption operations and related billable services | Read/write frequency, key management |

These categories and billing mechanics form an **analytical checklist**, not current price lists. Consult official billing docs and price calculators for your Region/edition at rollout time.

### 21.2. Cost Attribution by Dataset/Run

Every cost should trace back to:

- Environment/project/owner.
- Pipeline/dataset.
- Run ID and attempt ID.
- Resource group/cluster/job/application tags.
- Time interval and underlying billable usage.
- Business partition or data delivery version.

For shared EMR clusters or resource groups, you cannot split the bill accurately by job count alone. Define an allocation rule (resource usage time, slot/CPU, bytes scanned) and document uncertainty. Never allocate full cluster cost to every job while counting the cluster cost again.

## 22. Cost-Efficiency Metrics: Beyond the Total Invoice

| Metric | Conceptual Formula | Caveat |
| --- | --- | --- |
| Cost per successful delivery | Total pipeline cost / successful dataset deliveries | Includes retries/failed attempts |
| Cost per million valid records | Total processing cost / valid records × 1,000,000 | Compare only comparable workloads |
| Cost per GiB processed | Cost / GiB input scanned/processed | Cannot compare arbitrarily across pricing models |
| Retry amplification factor | Total attempt compute / successful baseline compute | Separate failure retries from valid reruns |
| Scan amplification | Bytes scanned / useful output bytes | Account for joins/aggregations |
| Storage amplification | All lake copies / logical retained dataset | Count raw/silver/gold/backups |
| SLA cost efficiency | Cost traded for incremental SLO gain | Requires defined SLO and risk |
| Pipeline utilization | Useful workload time / provisioned time | Idle capacity may still be needed for deadlines |

**Never use “record count” as the sole cost proxy:** a 10 KB nested JSON record can cost far more to parse than a 100-byte Parquet row; filters and joins also alter compute.

## 23. Verifiable Resource-Time Estimation Example

Assume a lab Spark job processes **500 GiB of input data per day** using **8 vCPU and 32 GiB RAM**, running **1.5 hours** per period over a 30-day month:

```text
Data input per 30 days:
  500 GiB/day × 30 = 15,000 GiB

Baseline compute per successful day:
  8 vCPU × 1.5 h = 12 vCPU-hours
  32 GiB × 1.5 h = 48 GiB-hours

Baseline compute in 30 days:
  360 vCPU-hours
  1,440 GiB-hours

If 2 failed full-duration retries in that period:
  extra = 2 × 12 = 24 vCPU-hours
  extra = 2 × 48 = 96 GiB-hours

Total including retries:
  384 vCPU-hours
  1,536 GiB-hours
```

This is **hypothetical resource consumption**, not an Alibaba Cloud EMR invoice. Actual pricing may be based on node types, instance-hours, capacity units, compute/resource groups, billing granularity, or other units; storage, network, driver overhead, reservations/discounts, and OSS requests are excluded here.

### 23.1. Do Not Double-Count vCPU-Hours and GiB-Hours as Independent Bills

If a cluster bills per fixed CPU/memory instance type, the instance rate already covers both resources. Breaking down resource consumption is for capacity diagnostics; **never multiply separate CPU and RAM unit prices and add them to an instance bill** unless the pricing model actually bills that way.

### 23.2. Cost per Successful Delivery

Suppose monthly pipeline cost is `C`, with 29 successful delivery days and 1 late day:

```text
cost_per_successful_delivery = C / 29
on_time_delivery_sli = 29 / 30 ≈ 96.67%
```

Processing cost for the late day remains inside `C`. Over a 30-period month, a 99% SLO is missed by a single late delivery regardless of how low the cost was.

## 24. Bottleneck-Driven Cost Optimization

No single “cost-saving trick” always works. Compare before/after with identical output correctness and SLO compliance.

### 24.1. Storage Format and Partition Pruning

- Use Parquet/ORC for columnar workloads.
- Partition by common filter columns while avoiding extreme cardinality.
- Ensure SQL filters reference partition columns directly (when supported by the engine).
- Inspect query scan bytes and execution plans rather than judging SQL length.
- Avoid full-table scans when only one day is needed.

```sql
-- Example Spark/SQL query reading a dt-partitioned table:
SELECT currency, SUM(net_amount) AS revenue
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
  AND status = 'PAID'
GROUP BY currency;
```

If `dt` is UTC ingestion date while reports use Vietnam business date, filtering only `dt='2026-11-29'` can **miss events**. Scan optimization must never break semantics; choose partitioning, time ranges, and lookback windows carefully.

### 24.2. Small Files and Compaction

Hundreds of thousands of tiny files create list/open/scheduler overhead. Compaction reduces request counts and planning time, yet consumes compute/IO, writes temporary output files, and can affect concurrent snapshot readers.

Run compaction only when:

- File counts/sizes and query costs are measured.
- The table format handles publish/cleanup semantics cleanly.
- Headroom exists inside the deadline.
- Retention avoids deleting snapshots still being read.
- Compaction cost is weighed against long-term savings.

### 24.3. Resource Sizing and Elasticity

- Right-size based on CPU utilization, memory pressure, shuffle spill, and queue wait times.
- For batch ETL, tune concurrency and stop/scale down idle clusters post-job where supported.
- Use elastic/serverless compute modes when suited to workload patterns and actual features.
- Cap backfill concurrency so daily batches are never starved.
- Never shrink a cluster so aggressively that the 08:00 deadline breaks; compare total cost including incidents and reruns.

### 24.4. Incremental Processing vs. Full Recompute

Instead of reading 3 years of history daily, update only partitions touched by CDC or late events. However, an incremental model must handle:

- Updates, deletes, and deduplication.
- Late events modifying historical partitions.
- Business-logic changes requiring backfills.
- Checkpoints and idempotent retries.
- State/manifest consistency between storage outputs and catalog.

Incremental processing cuts scan costs when implemented right; without reconciliation, it easily produces **wrong numbers cheaply**.

### 24.5. Cutting Observability Costs Responsibly

- Log structured run/stage events rather than dumping full rows or PII.
- Sample high-volume traces/logs sensibly, **never** sampling out mandatory audit events.
- Enforce retention and metric cardinality limits.
- Use aggregated metrics; avoid per-user/per-order labels that explode series counts.
- Preserve high-value business SLA measurements and data quality evidence.

## 25. Optimizing Schedules and Resource Groups

Running too many concurrent jobs causes queuing and raises costs via:

- Overprovisioning clusters for a narrow peak.
- Contending for CPU/IO/OSS throughput, slowing all jobs down.
- Retry cascades when downstream systems slow down.
- Scanning RDS during peak OLTP hours.
- Metadata/catalog API request spikes.

### 25.1. Orchestration Problem

```text
Gold revenue deadline: 08:00 VN
Source capture must finish: before Gold cut-off
Silver dependency: paid orders + refunds + exchange rates
Compute capacity: finite
Priority: Gold finance > experimental analytics
Backfill concurrency: limited
```

Design critical-path-aware scheduling, dependency checks, priorities, and worker allocations. When using DataWorks resource groups or MaxCompute quotas, verify the exact controls and metrics supported by your edition.

### 25.2. Opportunity Cost of Late Batches

A pipeline costing 100 units that delivers financial reports late can be far more expensive overall than a 120-unit pipeline that meets deadlines reliably. Evaluate **total cost of ownership** and business risk, not merely compute instance bills.

## 26. Cost Forecasting and Preventing Bill Shock

Put three tiers of guardrails in place:

1. **Planning:** per-dataset/owner budgets, projected scan bytes, durations, retries, and backfill days.
2. **Runtime:** resource/concurrency/quota caps, timeouts, checkpoints, retry policies, and cost-aware approvals.
3. **Post-run:** billing allocation, baseline comparisons, anomaly alerts, and cost-per-successful-dataset reviews.

### 26.1. Replay Governance Example

```yaml
# Illustrative internal plan, NOT a DataWorks/EMR API.
backfill_request:
  dataset: commerce.daily_revenue
  period: ["2026-11-01", "2026-11-15"]
  reason: corrected-refund-rule
  estimated_input_gib: 7500
  maximum_concurrent_jobs: 2
  maximum_attempts_per_partition: 2
  require_approval_above_budget: true
  protect_daily_0800_sla: true
  output_mode: versioned-publish
  rollback: restore_previous_published_snapshot
  owner: data-platform
```

If backfill spend exceeds thresholds, never delete data or disable quality checks to save money. Pause at a checkpoint and seek approval or priority adjustments.

### 26.2. Budget Alerts Are Not Automatically Kill Switches

Billing data arrives with delay; a budget alert does not necessarily halt running jobs automatically. For hard guardrails, configure **platform-supported** quota, concurrency, and job controls, test them in non-production, and define data-safety rules for cancellations.

## 27. Comparing Planned vs. Actual Costs

An effective dashboard table should include:

| Column | Meaning |
| --- | --- |
| `period` | Reporting day/month with clear timezone |
| `owner` | Cost-bearing unit |
| `dataset_id` | Attributed dataset |
| `run_id` | Processing period |
| `attempt_count` | Run count including retries |
| `processing_input_gib` | Input volume read |
| `compute_resource_time` | Resource-hours per billing model |
| `oss_request_count` | GET/PUT/LIST counts when obtainable |
| `published_version` | Delivered snapshot/partition |
| `delivery_sli_good` | Pass/fail against contract |
| `allocated_cost` | Attributed cost |
| `cost_confidence` | Confidence level of shared-resource allocation |

**Never blame Spark for a higher bill from simple correlation.** Cross-check billing line items, resource group utilization, data scanned, retries, change events, and cross-region traffic.

### 27.1. When Is a Cost Anomaly Legitimate?

- Mandatory backfill following a correctness bug.
- 3× traffic surge during a sales campaign.
- New tables added for a new business contract.
- Scheduled DR/restore drills.
- Edition/Region change altering unit prices.

Distinguish unit price changes, workload growth, and operational defects rather than lowering quality thresholds.

## 28. Publishing Data Status via Spring Boot

In a microservices architecture, a Spring Boot reporting API should not scan terabytes of data on every request. It can read a **status manifest** for the dataset and return current snapshot state to callers.

### 28.1. Consumer-Facing JSON Contract

```json
{
  "dataset": "commerce.daily_revenue",
  "businessDate": "2026-11-29",
  "businessZone": "Asia/Ho_Chi_Minh",
  "status": "READY",
  "publishedVersion": "gold-revenue-20261129-v2",
  "sourceCutoffUtc": "2026-11-30T00:30:00Z",
  "consumerVisibleAtUtc": "2026-11-30T00:42:12Z",
  "deadlineUtc": "2026-11-30T01:00:00Z",
  "dataQuality": "PASS",
  "lateCorrectionsPending": false
}
```

All values are purely synthetic; this is not a DLF/DataWorks API schema. Clients can display “Data updated as of ...” instead of assuming HTTP 200 guarantees up-to-date data.

### 28.2. Illustrative Spring Boot DTO

```java
import java.time.Instant;
import java.time.LocalDate;

public record DatasetDeliveryStatus(
        String dataset,
        LocalDate businessDate,
        String businessZone,
        String status,
        String publishedVersion,
        Instant sourceCutoffUtc,
        Instant consumerVisibleAtUtc,
        Instant deadlineUtc,
        String dataQuality) {

    public boolean onTimeAndReady() {
        return "READY".equals(status)
                && "PASS".equals(dataQuality)
                && consumerVisibleAtUtc != null
                && deadlineUtc != null
                && !consumerVisibleAtUtc.isAfter(deadlineUtc);
    }
}
```

This logic is a **minimal example**, not a complete SLA contract: it omits completeness, uniqueness, source reconciliation, eligibility, and late corrections. Never treat this DTO as sole proof for commercial SLA settlements.

### 28.3. Preventing Internal Information Leaks

Public APIs do not need to expose private OSS bucket paths, RAM principals, job logs, cost centers, or raw customer data. Return only authorized metadata and enforce tenant authorization. Operator endpoints may return richer diagnostics under stricter access controls.

## 29. Sample SQL: Delivery Audit Table

Orchestration state can be persisted in RDS or a durable metadata store with proper transactions. **MySQL lab** example, not a DLF schema:

```sql
CREATE TABLE pipeline_delivery_audit (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    dataset_id VARCHAR(200) NOT NULL,
    business_date DATE NOT NULL,
    contract_version VARCHAR(64) NOT NULL,
    run_id VARCHAR(128) NOT NULL,
    attempt_count INT NOT NULL,
    deadline_at_utc DATETIME(6) NOT NULL,
    source_cutoff_at_utc DATETIME(6),
    published_at_utc DATETIME(6),
    consumer_visible_at_utc DATETIME(6),
    delivery_status VARCHAR(32) NOT NULL,
    data_quality_status VARCHAR(32) NOT NULL,
    expected_records BIGINT,
    delivered_records BIGINT,
    UNIQUE KEY uk_dataset_period_contract
        (dataset_id, business_date, contract_version)
) CHARACTER SET utf8mb4;
```

**Limitation:** this table stores one row per dataset/date/contract version. If you must retain history across multiple snapshots, corrections, or attempts, use separate event/attempt tables alongside a current summary table; never overwrite audit history. `DATETIME(6)` carries no intrinsic timezone: `*_utc` conventions must be enforced via code, session, and driver tests.

### 29.1. Querying On-Time Delivery Ratio

```sql
-- MySQL example against a finalized audit summary.
SELECT
    COUNT(*) AS eligible_deliveries,
    SUM(CASE
        WHEN delivery_status = 'READY'
         AND data_quality_status = 'PASS'
         AND consumer_visible_at_utc <= deadline_at_utc
        THEN 1 ELSE 0
    END) AS on_time_deliveries
FROM pipeline_delivery_audit
WHERE dataset_id = 'commerce.daily_revenue'
  AND business_date >= '2026-11-01'
  AND business_date < '2026-12-01';
```

Then `SLI = on_time_deliveries / eligible_deliveries`. Ensure the table contains all **eligible and finalized** periods without omitting completely failed days that never inserted a row. Without pre-creating `PLANNED` records from the expected calendar, the query risks skipping missed runs and reporting falsely high SLOs.

### 29.2. Monitors Need an Expected Calendar

Initialize records ahead of the deadline from the business calendar and contract so that if a pipeline fails to start, delivery still counts as failed. A job emitting zero events must never disappear from the denominator.

## 30. Metrics Abstraction: Standardize Before Sending to Monitoring

Alibaba Cloud services do not necessarily share identical metric names. Standardize at the internal monitoring layer:

```text
pipeline_delivery_on_time{dataset,env} 0|1
pipeline_source_lag_seconds{pipeline,env}
pipeline_publish_lag_seconds{dataset,env}
pipeline_data_completeness_ratio{dataset,env}
pipeline_quality_failed_checks{dataset,env}
pipeline_run_attempts{pipeline,env}
pipeline_last_success_timestamp_seconds{dataset,env}
pipeline_cost_allocated{dataset,env,billing_period}
pipeline_input_bytes{pipeline,env}
pipeline_failed_run_count{pipeline,env}
```

These are **team-proposed metric names**, not default CloudMonitor/DataWorks metrics. When implementing via SLS queries, CloudMonitor custom metrics, ARMS/Prometheus, or another backend, verify supported ingestion, units, dimensions, quotas, and pricing.

### 30.1. Watch Cardinality

Never attach `run_id`, `order_id`, emails, or arbitrary tenants as labels on long-lived Prometheus metrics: it can generate millions of time series and drive up costs. Keep detailed run/attempt IDs in logs/audit tables; use bounded-cardinality dimensions in metrics.

### 30.2. Last-Value Gauges Alone Are Insufficient

If `pipeline_last_success_timestamp_seconds` still points to yesterday, alerts must evaluate distance to the deadline rather than waiting for the gauge to become 0. Likewise, if no metric arrives because a job never ran, monitor heartbeats must surface an unknown/failure state.

## 31. Recommended Dashboard for Data On-Call

An effective dashboard puts **data consumers and SLAs first**:

| Section | Widgets / Metrics | Purpose |
| --- | --- | --- |
| Delivery status | `READY`/`NOT READY`, as-of time, deadline | Know which datasets arrived |
| SLA trend | 7/30/90-period on-time delivery ratio | Reliability trend |
| Data quality | Completeness, duplicates, reconciliation | Prevent “green yet wrong” |
| Critical path | Stage durations, queue, retries | Locate bottlenecks |
| Freshness | Source cutoff, watermark, publish lag | Know how current the data is |
| Serving | Query success, p95, permission errors | Verify real consumer experience |
| Incident | Open incidents, ETA, impacted datasets | Coordinate remediation |
| Cost | Cost/run, cost/success, scan bytes, retry amplification | Spot cost anomalies |
| Governance | Owner, contract version, schema drift, lineage | Explain figures |

### 31.1. Two Essential Drill-Downs

**Delivery→run:** click a late day → inspect stages, attempts, resource group, logs, DQ checks, publish metadata, and consumer queries.  
**Cost→resource:** click an expensive day → inspect retries, scanned bytes, cluster uptime, OSS requests, cross-region transfers, and backfill reasons.

Never evaluate a pipeline using a dashboard showing only “Success Count”; drill down into actual data outcomes.

## 32. Lab 1 — Defining an SLO and Computing On-Time Delivery

**Environment:** learners use synthetic data without touching production. Can be run in a MySQL lab or test spreadsheet/table; the objective is validating the formula and denominator.

### 32.1. Exercise

Ten consecutive reporting periods (simulated):

```text
Day   Deadline(VN)  Consumer-ready(VN)   DQ      Result
01    08:00         07:35                PASS    GOOD
02    08:00         07:58                PASS    GOOD
03    08:00         08:12                PASS    LATE
04    08:00         07:42                PASS    GOOD
05    08:00         07:50                FAIL    BAD_DATA
06    08:00         07:34                PASS    GOOD
07    08:00         missing              N/A     NO_DELIVERY
08    08:00         07:59                PASS    GOOD
09    08:00         07:48                PASS    GOOD
10    08:00         07:30                PASS    GOOD
```

There are **7 GOOD days out of 10**, so SLI = 70%; Day 03 was late, Day 05 failed DQ, and Day 07 had no delivery. Replacing the denominator with the 9 days that “had a run” yields 7/9 ≈ 77.78%, which is still wrong because a scheduled day with no run must count as failed.

### 32.2. Completion Criteria

- Distinguish dataset delivery pass from technical job success.
- Compute the denominator accurately from the business calendar.
- Identify that the 99% SLO failed in the sample.
- Classify DQ failure, lateness, and no-delivery as three distinct failure modes.
- Propose pre-08:00 alerts and actions for each cause.
- Record contract version and timezone.

## 33. Lab 2 — Building a Synthetic Pipeline on OSS, Spark, and DLF

**Prerequisites:** authorized Alibaba Cloud lab account/Region, private OSS bucket, a Spark/EMR or compatible engine, and DLF metadata integration if available. Never use customer data.

### 33.1. Preparing Data

A synthetic dataset:

```json
{"order_id":"o-001","business_date":"2026-11-29","net_amount":"120000.00","currency":"VND","status":"PAID"}
{"order_id":"o-002","business_date":"2026-11-29","net_amount":"80000.00","currency":"VND","status":"PAID"}
{"order_id":"o-003","business_date":"2026-11-29","net_amount":"0.00","currency":"VND","status":"CANCELLED"}
```

This is **JSON Lines**, not a single JSON array. Store it in the Raw prefix of your lab OSS bucket via an authorized path; never pretend renaming a suffix to `.parquet` converts its format.

### 33.2. PySpark Example

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

spark = SparkSession.builder.appName("revenue-sla-lab").getOrCreate()
spark.conf.set("spark.sql.session.timeZone", "UTC")

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("business_date", T.StringType(), False),
    T.StructField("net_amount", T.StringType(), False),
    T.StructField("currency", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
])

rows = [
    ("o-001", "2026-11-29", "120000.00", "VND", "PAID"),
    ("o-002", "2026-11-29", "80000.00", "VND", "PAID"),
    ("o-003", "2026-11-29", "0.00", "VND", "CANCELLED"),
]

df = spark.createDataFrame(rows, schema)
typed = df.withColumn(
    "net_amount", F.col("net_amount").cast("decimal(18,2)"))

paid = typed.where(F.col("status") == "PAID")
revenue = paid.groupBy("business_date", "currency").agg(
    F.sum("net_amount").alias("net_revenue"),
    F.countDistinct("order_id").alias("paid_orders"))

revenue.show(truncate=False)
```

Result on synthetic data: **2 PAID orders, total 200000.00 VND**. The code illustrates logic; using real OSS and DLF requires compatible connectors, permissions, storage formats, and publish protocols. `show()` is for lab use only since it prints data to stdout; production requires protected sinks.

### 33.3. Adding SLA Signals

1. Record `run_id` and `source_cutoff_utc`.
2. Write staging output with row count and sum.
3. Run uniqueness and total reconciliation checks.
4. Publish a snapshot/partition using the supported format.
5. Register/update DLF metadata as needed.
6. Query using an approved reader identity and record `consumer_visible_at_utc`.
7. Compare against the UTC deadline converted from `Asia/Ho_Chi_Minh`.
8. Inject a synthetic schema-error record to test quarantine/DQ rejection.
9. Simulate a delayed DLF metadata update and verify delivery does not PASS.
10. Clean up OSS prefixes, compute resources, and test metadata upon approval.

### 33.4. Deliverables

A delivery manifest containing: dataset/run/version, source cutoff, expected/actual counts, DQ results, output location/snapshot, publish time, consumer visibility, deadline, SLA good/bad verdict, and estimated cost.

## 34. Lab 3 — Identifying the Critical Path and Deadline Misses

**Synthetic scenario:** given DAG:

```text
Raw capture: 40m
Clean:       65m
Enrich:      30m (parallel with Clean)
Join:        50m (waits for Clean and Enrich)
DQ:          25m
Publish:     20m
```

Learners:

1. Draw the DAG and find the 200-minute critical path.
2. Suppose the job starts at 04:30 with an 08:00 deadline → 210 minutes available; only 10 minutes of buffer.
3. Suppose Join slows by 20 minutes → projected finish is 08:10, missing the deadline.
4. Design a warning firing as soon as ETA passes 08:00 without waiting for failure.
5. Propose improvements: earlier pre-start, mitigating data skew, incremental processing, or adding capacity if cost-effective.
6. Document the incremental cost of adding compute.
7. Validate improvements using run history and data quality, not assumed ETAs alone.

## 35. Lab 4 — Cost Calculation and Choosing an Execution Option

Suppose two (actually three) lab Spark configurations are given, with all amounts in **hypothetical units** for comparison rather than Alibaba Cloud prices:

| Option | Resources | Runtime/Run | Assumed Cost/Run | Meets Deadline? |
| --- | --- | --- | --- | --- |
| A | 4 vCPU, 16 GiB | 3 hours | 60 units | Yes, if started early enough |
| B | 8 vCPU, 32 GiB | 1.5 hours | 80 units | Yes, larger buffer |
| C | 16 vCPU, 64 GiB | 1.2 hours | 140 units | Yes, but diminishing returns |

Tasks:

1. Add queue/publish/DQ buffers and compare against the real deadline.
2. Compute monthly cost assuming 30 periods/month plus 2 full reruns.
3. Compute cost per successful delivery under different pass rates.
4. Evaluate whether paying 20 extra units for B is justified when A’s 3-hour runtime risks missing the SLA with zero buffer.
5. If 10% of B runs suffer skew, estimate retry cost and skew remediation.
6. Separate fixed resource-group costs from job-level billing on shared clusters.
7. Select an option balancing **cost + SLO + recovery risk**.
8. Document assumptions; never insert hypothetical units into real Alibaba Cloud cost sheets.

### 35.1. Sample Calculation for 32 Full Attempts

```text
A: 32 × 60 = 1,920 assumed units
B: 32 × 80 = 2,560 assumed units
C: 32 × 140 = 4,480 assumed units
```

These totals **exclude** OSS requests/storage, DTS, DLF, BI, SLS, KMS, transfer, reserved compute, and billing-granularity differences. The takeaway is optimizing cost for end-to-end outcomes rather than assuming slower configurations are always cheaper.

## 36. Lab 5 — Incident Response, Backfill, and Cost Guardrails

**Test environment only:**

1. Generate a synthetic reporting day with 1,000 events and 20 late-arriving events.
2. Publish Gold on time from the 980 valid events within the recorded cutoff.
3. Simulate adding the 20 late events after cutoff; determine whether policy counts this as an initial SLA failure or within the late-correction window.
4. Run a partition backfill using a new `run_id` for the old business date.
5. Confirm the output does not duplicate the original 980 rows.
6. Record the correction version and new consumer-visible timestamp.
7. Trigger a simulated retry and verify **cost still includes the failed attempt**.
8. Set max concurrent backfills to avoid contending with the daily 08:00 job.
9. Verify monitoring tracks the new version while retaining initial SLA history.
10. Write a mini-postmortem: root cause, affected datasets, RPO/RTO if applicable, SLO impact, and cost delta.

## 37. Production Acceptance Matrix

| Criterion | Evidence |
| --- | --- |
| Assigned SLA ownership | Business owner and technical owner sign-off |
| Valid SLI | Numerator/denominator, eligibility, timezone, window |
| Accurate deadline | UTC timestamp converted from business zone |
| Data completeness | Reconciled with source at identical checkpoint/cutoff |
| Data correctness | Totals, uniqueness, null checks, currency/refund rules |
| Consumer availability | Test query executed from approved identity |
| Publish integrity | Version/snapshot/manifest; no partial reads |
| Metadata freshness | DLF partition/table visible to engine |
| Lineage | RDS → Raw → Silver → Gold → BI |
| Alerting | Pre-deadline warning and deadline-missed critical alert |
| Recovery | Idempotent rerun/backfill with rollback plan |
| Audit | Run/attempt, config/code hash, approvals |
| Cost attribution | Dataset owner, attempt usage, allocated cost |
| Cost efficiency | Cost per success/record/scan, retry amplification |
| Guardrail | Max concurrency, quotas, budget anomaly alerts |
| Security | RAM/OSS/engine least privilege, PII redaction |
| Disaster recovery | Checkpoint, OSS/table/metadata recovery tests |
| Cleanup | No lingering chargeable test jobs/OSS objects/resource groups |

## 38. Operational Deployment Checklist

- [ ] Every critical dataset has a clear business-ready definition, not merely job succeeded.
- [ ] SLA/SLO/SLI are separated, with assigned owner, timezone, and sample window.
- [ ] Eligible calendar is declared; unexecuted days are never dropped from the denominator.
- [ ] Source cutoff/CDC offset and late-data policies are explicit.
- [ ] Source→raw→transform→publish→consumer visibility latencies are measured.
- [ ] Freshness is never measured by `MAX(event_time)` alone.
- [ ] Completeness/reconciliation align on cutoff and business semantics.
- [ ] Duplicate keys and refund/foreign currency logic are tested.
- [ ] Data publication and DLF/engine metadata coordinate consistently.
- [ ] Consumer query probes do not substitute admin credentials for user roles.
- [ ] Schema evolution follows contract/versioning, tests, lineage, and rollback.
- [ ] Metrics use appropriate dimensions, units, retention, and bounded cardinality.
- [ ] Alerts include pre-deadline warning, not-ready critical, and monitor heartbeat.
- [ ] Alerts are never silenced merely because metrics go missing.
- [ ] Runbooks exist for CDC lag, Spark skew, quality failure, stale partitions, and permission denials.
- [ ] Backfills enforce concurrency caps, approvals, checkpoints, and idempotency.
- [ ] Late corrections never overwrite initial publication/SLA history.
- [ ] Costs account for ingest, compute, OSS, DLF/catalog, BI, observability, network, and DR.
- [ ] Retries and failed attempts are properly attributed to cost.
- [ ] Shared compute cost allocation avoids double-counting.
- [ ] Query scans, small files, and partition design are measured prior to tuning.
- [ ] Cost-per-successful-delivery and resource-utilization dashboards are active.
- [ ] Data quality and completeness are never degraded solely to lower bills.
- [ ] Staging and prod are isolated, and root accounts are never used for monitoring/deployment.
- [ ] Security and data residency are reviewed for OSS, RAM/KMS, and logs.
- [ ] Changes to deadlines, business metrics, pipelines, and DQ thresholds are audited.
- [ ] Metadata/OSS/checkpoint recovery and post-failover SLOs are tested periodically.
- [ ] Data owners hold accountability when pipelines lag, not infrastructure ops alone.

## 39. Review Questions

1. How do SLA, SLO, SLI, and OLA differ?
2. Why does a DataWorks job showing `Succeeded` not imply the dataset is `READY`?
3. Why is counting attempts as the delivery SLI denominator wrong?
4. Should a day when a pipeline failed to run be excluded from the SLA denominator?
5. What is the difference between event time, ingestion time, and publish time?
6. How does a watermark differ from `MAX(event_time)`?
7. Why must a Vietnam business-day report convert UTC boundaries accurately?
8. At what cutoff must completeness be compared against the source?
9. In revenue reporting, if row counts match yet monetary sums differ, can the check PASS?
10. How does consumer-visible time differ from job finish time?
11. Can DLF metadata cause a pipeline to miss its deadline even after all OSS files land?
12. Why is publishing multiple OSS objects not automatically an atomic transaction?
13. How does a batch-period SLA differ from a minute-bucket availability SLA?
14. What does an error budget mean for a 30-period window at a 99% SLO?
15. How does a predicted completion ETA provide early warning?
16. Why does end-to-end latency p95 not equal the sum of per-stage p95s?
17. How does data lineage help determine incident blast radius?
18. Can a backfill create duplicate data?
19. Why should late corrections carry a separate SLA?
20. How is cost per successful delivery calculated when failed runs occur?
21. Between CPU-hours and instance-hours, is there a risk of double billing in estimation spreadsheets?
22. Why does scaling up cluster size not always reduce total cost?
23. How does the small-file problem impact latency and OSS request costs?
24. When does incremental ETL save money, and when does it introduce inaccuracy?
25. Why avoid per-order labels in Prometheus?
26. Does a budget alert automatically terminate a DataWorks job?
27. Can security/OSS permissions cause consumer queries to fail even when a DLF table exists?
28. Why is one late day out of 30 already enough to miss a 99% SLO?
29. When a dataset fails completeness, should yesterday’s snapshot be served silently?
30. After changing a refund rule, what steps are needed to backfill without breaking published metrics?

## 40. Capstone Project: Operating SLAs and FinOps for a Data Platform

**Context:** A Java/Spring Boot application runs on Alibaba Cloud ACK or SAE, transactions live in RDS, invoices are stored on OSS, DTS/CDC lands data in Raw, DataWorks orchestrates Spark/EMR/MaxCompute, DLF manages the catalog, and reports sit in Gold/BI.

Business requirement: yesterday’s revenue dashboard must be ready before **08:00 Asia/Ho_Chi_Minh**, late corrections are accepted within 72 hours, total processing spend stays within budget, and OLTP remains unimpacted.

**Tasks:**

1. Build a data contract specifying owner, timezone, cutoff, deadline, completeness, correctness, and access control.
2. Draw the DAG stages and critical path, computing the earliest safe start time.
3. Define separate SLIs/SLOs for data delivery, quality, and query availability.
4. Design an audit schema tracking `run_id`, `attempt_id`, partition, watermark, and output version.
5. Create synthetic events, a Spark transformation, and a published manifest.
6. Write SQL calculating on-time delivery across the full eligible calendar without skipping failed days.
7. Add data quality checks for unique business keys, totals, and late-event handling.
8. Verify DLF table/partition visibility from an approved consumer identity.
9. Design a 7/30/90-period dashboard and near-deadline alerts.
10. Write runbooks for CDC lag, Spark skew, and metadata publication failure.
11. Design an idempotent backfill with concurrency and budget caps.
12. Estimate OSS GET/PUT/LIST, storage, compute, retries, logging, and cross-region charges.
13. Compare at least two compute configurations by cost, SLO, and risk.
14. Prove each optimization leaves data correctness and SLAs intact.
15. Write a DR plan for catalog metadata loss, OSS partition loss, or CDC checkpoint loss.

**Deliverables:** architecture diagram, data contract, event/audit model, SLI/SLO table, metric/alert table, test log, reconciliation queries, backfill plan, and cost model with explicit assumptions.

**Pass criteria:** the pipeline succeeds when consumers receive data **accurately, completely, on time, and with proper permissions**; processing and rerun charges trace clearly to datasets and owners; and failures have verified observability, response, and recovery.

## 41. Official Documentation to Cross-Check Before Implementation

Consult documentation matching the exact **product, version/edition, Region, and pricing model**:

- **Alibaba Cloud DataWorks:** workflow orchestration, scheduling/dependencies, monitoring/alerts, data quality, SLA management where supported by edition, resource groups, and billing.
- **Alibaba Cloud Data Transmission Service (DTS):** replication/CDC synchronization latency, task states, checkpoints/retention, monitoring, and resumption.
- **Alibaba Cloud EMR / Spark:** job metrics, event logs, resource sizing, shuffle tuning, autoscaling, and OSS integration.
- **Alibaba Cloud MaxCompute:** job monitoring, resource plans, SQL scan/cost models, quotas, and billing.
- **Alibaba Cloud Data Lake Formation (DLF):** table/partition metadata, catalog permissions, supported engines, API/audit, and billing if applicable.
- **Alibaba Cloud Object Storage Service (OSS):** object requests, storage classes, lifecycle, network transfer, encryption, versioning, and pricing.
- **Alibaba Cloud CloudMonitor / Simple Log Service (SLS) / ARMS:** metrics, custom monitoring, log collection, dashboards, alerts, and usage billing.
- **Alibaba Cloud RAM / KMS / ActionTrail:** least-privilege authorization, encryption, and auditing.
- **Alibaba Cloud RDS:** OLTP monitoring, backups, CDC source settings, and connection/load safety.
- **Apache Spark Structured Streaming / Batch:** watermarks, event time, checkpoints, data quality, and jobs.
- **Apache Iceberg/Hudi/Delta documentation:** snapshot commits, table maintenance, schema evolution, and backfill semantics when supported by the engine.
- **Spring Boot, Micrometer, and Java Time API:** status API publication, metrics, `Instant`, `ZoneId`, and robust exception handling.

**Final principle:** **A pipeline is valuable only when consumers receive accurate, complete, and timely data—not when the scheduler turns green. SLAs are measured where consumers actually use the data; costs are measured across failed attempts, storage, queries, and recovery.** On Alibaba Cloud, optimize compute/storage only after establishing business contracts, end-to-end observability, access controls, and verified backfill/rollback procedures.
