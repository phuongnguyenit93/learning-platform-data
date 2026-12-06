# Detecting Missing Data Instead of Assuming a Healthy System

A dashboard with no red alerts does not guarantee a healthy system. An application may have stopped emitting metrics, a collector may be hung, a log pipeline may be congested, an exporter may be failing scrapes, or a critical job may no longer be emitting events. If screens display only incoming values, silence can easily be mistaken for zero errors.

This is a form of silent failure: the monitoring system loses visibility into a component without detecting that loss itself. For example, a payment service stops emitting transaction metrics. The dashboard may show zero transactions and on-call assumes traffic is low, while in reality requests are being blocked before reaching the application. An order-processing pipeline may stop consuming messages yet emit no alert because the consumer lag metric stopped updating. A backup job that fails to run can leave the backup dashboard free of new errors even though data is no longer protected.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, teams must prove that critical observability data carries contracts for presence, freshness, completeness, and origin—and that alerts fire when data disappears or arrives late. Operational Readiness Reviews (ORR) must inspect both service health and the health of the monitoring pipeline itself. The objective is to distinguish "no events occurred" from "no data was received," ensuring silence is never automatically interpreted as healthy.

## 1. Why is missing data an operational signal?

Monitoring often focuses on metric values: high CPU, rising error rates, latency breaching thresholds, or large queue depth. Yet to interpret any value, operators must know whether data is being collected completely and arriving on schedule.

Missing data can indicate:

- A service is down or no longer emitting metrics.
- An exporter, agent, or collector has stopped.
- A scrape target vanished, DNS failed, or credentials expired.
- Telemetry is being dropped due to full queues, backpressure, or rate limits.
- A log/trace pipeline failed after leaving the application.
- A scheduled job failed to run or send its result.
- A consumer stopped processing messages and its heartbeat also ceased.
- A tenant, region, or shard vanished from the dataset.
- A dashboard or query filter changed, hiding a slice of data.
- Schema or label changes broke legacy queries looking for old series.

Not every absence of data is an outage. A system may receive no requests overnight, a batch job may skip holidays, or an error-only metric may appear only during failures. What matters is specifying upfront which data must appear, at what cadence, and under what conditions.

### Three states to distinguish

| State | Meaning | Interpretation |
|---|---|---|
| Zero / no events | Source is alive and explicitly reports zero | Can be valid if consistent with expected activity |
| Missing / no samples | No data received or no series returned by query | Cannot conclude the system is healthy; verify source and collection path |
| Stale / outdated data | Samples exist, but the latest update exceeds freshness limits | Current data no longer represents real state |

Zero, null, and a missing series are three distinct cases. Dashboards must display them clearly. Never convert missing series into zeros merely to keep charts continuous or avoid gaps; doing so hides collection outages.

## 2. Defining observability data contracts

An observability data contract specifies what data must be emitted, which source emits it, expected cadence, maximum staleness, required completeness, and how contract violations are detected.

For every critical metric, log stream, trace stream, or job result, document:

- **Producer:** service, exporter, agent, scheduler, or generating system.
- **Signal:** metric, log, trace, heartbeat, event, or job result.
- **Identity:** service, environment, region, tenant, shard, or job name.
- **Expected cadence:** expected emission interval or triggering condition.
- **Freshness objective:** maximum time from data creation until it becomes queryable.
- **Completeness objective:** ratio or count of expected data that must arrive.
- **Timestamp semantics:** when the event occurred, was emitted, sent, and ingested.
- **Validation:** checks on schema, sequence, counters, checksums, or expected events.
- **Owner:** team responsible when data goes missing.
- **Failure action:** alert, escalate, switch to an alternate telemetry source, or mark monitoring degraded.

For instance, `payment_requests_total` increments on requests, yet it cannot tell you whether the metric pipeline works during quiet periods without a separate heartbeat signal. Contracts should require services to emit periodic telemetry heartbeats even without transactions, or use an external probe to verify the metric path.

### Sample data contract

~~~yaml
observability_contract:
  signal: "payment_service_heartbeat"
  producer: "payment-api"
  scope:
    environment: "production"
    regions:
      - "region-a"
      - "region-b"
  expected_cadence_seconds: 30
  maximum_freshness_seconds: 120
  completeness:
    expected_sources: 2
    minimum_reporting_sources: 2
  timestamps:
    event_time: "producer timestamp"
    ingest_time: "telemetry backend timestamp"
  validation:
    required_labels:
      - "service"
      - "environment"
      - "region"
  owner: "Payment Platform on-call"
  missing_data_action: "alert"
~~~

This is a descriptive example, not a universal schema for all monitoring platforms. Cadence, limits, and source counts must match real system characteristics.

## 3. Freshness: is the data still current?

Freshness measures how up-to-date data is when operators consume it. A metric may exist whose last sample arrived 30 minutes ago. If a dashboard renders that stale figure as current state, on-call can make wrong decisions.

### Distinguishing event time and ingest time

- **Event time:** when the event actually happened at the producer.
- **Send time:** when the producer or agent transmitted the data.
- **Ingest time:** when the backend received and stored the data.
- **Query time:** when dashboards or alerts evaluate the data.

Gaps between timestamps pinpoint where lag occurs:

| Observation | Likely area to investigate |
|---|---|
| Fresh event time, stale ingest time | Producer clock drift or bad timestamps |
| Stale event time, fresh ingest time | Producer batching late or replaying old data |
| Fresh send time, static ingest time | Network, collector, exporter, or backend ingestion |
| Fresh ingest time, absent from queries | Query/filter/index/retention or dashboard issues |
| No events, yet heartbeat stays fresh | Genuine absence of business activity |
| Both events and heartbeats missing | Producer, agent, or collection path likely stopped |

Do not rely solely on producer timestamps for freshness if host clocks are unsynchronized. In distributed pipelines, preserve both event time and ingest time to measure end-to-end latency.

### Setting freshness objectives

Freshness objectives depend on use case:

- Critical incident alerts may need data within tens of seconds.
- Operational dashboards may tolerate a few minutes of delay.
- Daily summary reports may allow latency aligned to batch windows.
- Backup reports must expose the latest run timestamp and maximum allowed gap between successful backups.

Do not apply one freshness threshold to every signal. Too tight creates false positives from normal jitter; too loose delays incident detection. Measure latency distributions under normal and peak load, then set thresholds with suitable buffers.

### Alerting on stale data

Stale alerts should inspect ingest time or last successful update timestamp. Pseudo-query example:

~~~text
IF now - last_successful_ingest_time(signal) > freshness_limit
THEN alert "telemetry_stale"
~~~

For time-series metrics, beware when queries return no series: sample-age expressions may have nothing to evaluate. Pair them with dedicated absence/no-data checks or independent heartbeats.

## 4. Completeness: are all expected sources arriving?

Completeness compares actually received data against expected data. A pipeline may still transmit metrics while losing a subset of producers, regions, tenants, or partitions. Aggregate dashboards may continue looking normal because remaining data masks the missing portion.

Forms of missing data:

- **Missing source:** a service or exporter stops reporting.
- **Missing dimension:** a region, tenant, shard, or availability zone disappears.
- **Missing interval:** data drops out during a time span.
- **Partial batch:** a job emits partial results and aborts.
- **Dropped events:** producers emit events that collectors or brokers fail to forward.
- **Sequence gaps:** event sequence numbers jump, indicating missing records.
- **Duplicate/late data:** duplicated or delayed records skew aggregates.

### Comparing expected vs. observed

If every region must emit a heartbeat every 30 seconds, compare the expected region set against regions that recently reported. When one region vanishes, the alert should name that exact region instead of merely reporting a drop in total heartbeats.

For batch jobs, expected counts can derive from partitions, files, or input record counts. Record manifests or control totals to reconcile received vs. processed volumes.

For event streams, sequence numbers, offsets, watermarks, or producer counters can detect gaps. Understand system semantics: sequences may legitimately have gaps if producers allocate IDs prior to commits or across independent partitions.

Do not inspect totals alone. Suppose a 5-region system produces 100 events/minute per region, and a fifth region goes dark. Total events drop from 500 to 400, yet on an aggregate chart with hourly traffic swings, a 20% drop might go unnoticed. Per-region completeness immediately exposes the silent source.

Similarly, one huge tenant can mask the disappearance of many smaller tenants. In multi-tenant services, define which dimensions require individual monitoring while bounding cardinality.

## 5. Heartbeats and dead-man signals

A heartbeat is a periodic signal proving a producer, worker, or pipeline can still emit data. A dead-man signal detects when an expected signal fails to arrive within its allotted window.

### What should a heartbeat prove?

A heartbeat proves only that the code emitting the heartbeat ran. It does not prove business requests succeed, databases accept reads/writes, queue consumers process messages, telemetry reached the backend, or all replicas are healthy.

Choose heartbeat emission points aligned to what you need to verify. Process heartbeats prove processes live; external synthetic transactions prove business paths work; ingestion heartbeats prove the telemetry backend receives data.

### Internal heartbeats vs. independent probes

| Signal type | What it proves | Limitations |
|---|---|---|
| Process heartbeat | Process is running and executing heartbeat code | Does not prove dependencies or request paths work |
| Worker heartbeat | Worker is alive and updating state | Can stay alive while stuck on queue processing |
| Job completion event | Job reported completion status | Requires validating output and input/output counts |
| Exporter heartbeat | Exporter is emitting metrics | Does not prove backend ingestion succeeded |
| Ingestion canary | Backend received a test sample | Does not prove all producers or partitions arrive |
| External synthetic check | End-to-end external journey works | May cover only one region or test account |

Combine signals across different boundaries so no component self-attests health while the downstream collection pipeline is broken.

### Dead-man switches

A dead-man switch fires when an expected heartbeat or completion signal misses its deadline. For example, a daily backup job must complete every 24 hours; if no successful completion event arrives within 26 hours, an alert triggers. A consumer must refresh its heartbeat every minute; after 3 minutes without updates, inspect the worker or telemetry path.

Never emit completion heartbeats from an external scheduler that does not know whether the underlying job actually succeeded. Emit completion events only after verifying outputs and tagging status as `success`, `failed`, or `partial`.

## 6. Detecting broken telemetry pipelines

Observability data typically traverses multiple stages:

~~~text
Application -> SDK/Agent -> Collector -> Queue/Exporter -> Ingestion endpoint -> Storage/Index -> Query/Dashboard/Alert
~~~

A failure at any stage makes data disappear. Checking only application metrics misses collector or backend outages.

| Layer | Failure modes | Signals to watch |
|---|---|---|
| Application/SDK | Broken instrumentation, exporter not flushing | Internal queue growth, export errors, missing heartbeats |
| Agent | Dead process, bad config, missing permissions | Agent health, restart counts, target coverage |
| Collector | Processor failure, memory-limiter drops | Accepted/refused/dropped records, queue usage |
| Network | DNS, TLS, firewall, or routing failure | Connection errors, retries, send latency |
| Queue/broker | Unavailable partition, backlog, retention expiry | Consumer lag, oldest event age, publish failures |
| Exporter | Expired credentials, rate limits, changed endpoint | Export errors, HTTP status, retry exhaustion |
| Ingestion backend | Quota, storage, index, or tenant limits | Rejected samples, ingest latency, write errors |
| Storage/index | Full disk, unavailable shard, retention issues | Write failures, indexing lag, storage watermarks |
| Query/dashboard | Bad filters, schema drift, query timeouts | Panel no-data, query errors, panel coverage |
| Alerting | Rule evaluation halted, broken notification routes | Evaluation timestamps, pending alerts, delivery receipts |

### Monitoring the monitoring system itself

The monitoring stack needs health signals independent of the data paths it monitors. Techniques include:

- Sending canary metrics/events through the same pipeline and verifying backend receipt.
- Tracking collector accepted/refused/dropped counts.
- Comparing active scrape targets against an expected inventory.
- Monitoring queue lag and oldest record age.
- Tracking ingestion latency and rejected samples.
- Monitoring rule evaluation timestamps and notification delivery.
- Running external probes against dashboard/alert endpoints.

If the monitoring stack loses alerting capability, maintain an independent fallback—such as an external synthetic provider, a dead-man alert, or an out-of-band escalation channel.

## 7. Distinguishing zero activity from missing telemetry

This is the core distinction in missing-data alerting. Without incoming requests, transaction counters may legitimately read zero. Without heartbeats or ingestion data, you cannot conclude activity is zero.

| Data | Zero is likely valid when | Missing requires investigation when |
|---|---|---|
| Request count | No users accessed the system during that window | Service stopped emitting metrics or target vanished |
| Error count | Zero errors occurred | No new samples while service must emit heartbeats |
| Queue depth | Queue is empty and exporter updates continuously | Exporter stopped updating or consumer/broker disconnected |
| Backup success | Job finished and reported zero errors / expected counts | No completion event arrived within schedule |
| Payment transactions | No transactions occurred in a permitted quiet period | Synthetic/canary traffic was sent yet metrics did not appear |
| Consumer processed count | No messages arrived while consumer still heartbeats | Messages exist yet offsets/heartbeats stopped advancing |
| Audit events | No auditable actions took place | Audit producer or pipeline is disrupted |

### Avoid context-free missing-to-zero substitution

Some query languages replace missing series with zero to make dashboards look clean. That helps for event counters once source liveness is confirmed. Applied before checking producer availability/freshness, however, it turns missing series into zeros and masks telemetry outages.

A safer order of checks:

1. Verify the producer/target is still discovered.
2. Verify the newest sample lies within the freshness window.
3. Verify the ingestion path is functioning.
4. Only then interpret metric values, including zeros.

If data cannot be verified, display `unknown` or `no data` and emit the right alert instead of showing green.

## 8. Designing alerts for missing, stale, and incomplete data

Good alerts explain what is missing, what scope is impacted, when data was last seen, and who needs to act. Alerts must not simply say "No data."

| Alert | Condition | Suggested action |
|---|---|---|
| Producer heartbeat missing | No heartbeat within freshness window | Check process, agent, and emitter |
| Target missing | Target vanished from discovery/inventory | Check service discovery, endpoint, and scrape permissions |
| Telemetry stale | Latest sample is too old | Locate the last point receiving data |
| Ingestion gap | Canary/event failed to reach backend on time | Check collector, network, queue, and ingestion |
| Completeness below threshold | Reporting sources/partitions below expected | Identify missing sources or dimensions |
| Sequence gap | Gap in sequence/offset numbers | Inspect producer, broker, replay, and consumer |
| Job completion missing | No job result within expected schedule | Inspect scheduler, job run, and dependencies |
| Alert pipeline unhealthy | Rules fail to evaluate or notifications fail | Switch to monitoring fallback/escalation |

### Required alert conditions

- Explicit expected source or inventory.
- Evaluation window and freshness threshold.
- Minimum samples or consecutive missed windows to prevent false positives.
- Impact-aligned severity.
- Affected service/region/tenant/partition.
- Last-seen timestamp and ingest lag.
- Owner and runbook link.
- Behavior when data resumes.

Do not apply one global missing-data alert to every metric. Error-only metrics naturally remain absent during healthy periods. Classify signals by cadence and semantics before writing rules.

### Tiered alerting by impact

Classification example:

- **Critical:** telemetry lost for a core service, or the alert path cannot detect critical outages.
- **High:** a region, partition, or essential data source stops reporting.
- **Warning:** delayed data or reduced completeness while redundant sources remain.
- **Info:** a test source or non-essential component stops reporting during a known window.

Severity should reflect monitoring blindness and operational consequences, not simply missing sample counts.

## 9. Expected-vs-observed checks and inventory

To detect a vanished target, the system must know which targets ought to exist. That requires an authoritative inventory or list of expected sources.

### Source inventory

Inventories can come from service registries, deployment platforms, CMDBs, or monitoring configs. Track:

- Service name and owner.
- Environment, region, cluster, namespace.
- Target/endpoint or exporter identity.
- Expected scrape/heartbeat cadence.
- Active/inactive status and last-modified time.
- Time-bound exceptions.

If the inventory itself relies on the same discovery path being monitored, both can disappear together. Maintain an independent reference or cross-check against deployment inventories.

### Set comparison

~~~text
expected_sources = inventory of sources that must report
observed_sources = sources with fresh data inside the freshness window
missing_sources = expected_sources - observed_sources
completeness = observed_sources / expected_sources
~~~

For dynamic fleets, sync inventory with scale-up/scale-down events to avoid alerting on intentionally terminated instances. Short post-deployment grace periods may be used if bounded and documented.

### Dimension-level checks

Do not compare only total series counts. Verify coverage across important dimensions:

- Region or availability zone.
- Cluster, namespace, or node pool.
- Service instance or workload group.
- Tenant/partition when operationally required.
- Job type, queue, or consumer group.
- Active version/release.

Never stuff user IDs or request IDs into labels just to measure completeness. Choose bounded dimensions to avoid cardinality explosions and data leakage.

## 10. Detecting missing data in batch and scheduled jobs

Batch jobs run on defined schedules, making expected completion straightforward to specify. Still, jobs can run late, finish partially, retry, or finish without publishing reports.

### Reliable completion events

A job completion record should capture:

- Job name and run ID.
- Scheduled time and actual start/end times.
- Input partition/file/record counts.
- Output counts and status.
- Retry count.
- Checksums/control totals where applicable.
- Error summary and log links.
- Producer/worker version.

Statuses should distinguish `success`, `failed`, `partial`, `cancelled`, and `unknown`. Do not treat process exit code 0 as sufficient if commit, upload, or publish steps occur afterward.

### Deadlines and grace periods

For example, a financial report must finish before 06:00. The job runs at 04:00 and normally takes 20 minutes. You might configure:

- Warning alert if not started by 04:10.
- High alert if not completed by 05:00.
- Critical escalation if past 06:00 or output data is incomplete.

Milestones must derive from business SLAs and historical runtime distributions. Never set grace periods extending past when downstream consumers need the data.

### Detecting partial success

Jobs may report `success` despite processing only part of their partitions. Compare expected input counts against processed counts, and validate manifests and per-partition states. A single aggregate completion event without completeness evidence is insufficient.

## 11. Detecting missing data in event streams and queues

In event-driven systems, zero new messages might be normal or indicate a stalled producer/consumer. Distinguish empty queues from frozen telemetry.

Signals to combine:

- Producer publish rate.
- Broker accepted/rejected counts.
- Consumer processed rate.
- Consumer heartbeats and offset/sequence progress.
- Queue depth and oldest message age.
- Dead-letter counts.
- Event timestamps vs. ingest timestamps.
- Expected event volume or canary messages.

Examples:

- Queue depth is 0, broker and consumer heartbeats are fresh: likely no messages waiting.
- Queue depth rises while consumer processed rate is 0: consumer may be stuck.
- Producer publish rate is 0 and synthetic producer canaries do not reach the broker: publish path or telemetry failure.
- Broker accepted count rises yet consumer offsets do not advance: inspect consumers or subscriptions.
- No metrics update at all: cannot infer the queue is empty.

For partitioned streams, monitor individual partitions or critical partition groups. One stalled partition can be masked by aggregate throughput across healthy partitions.

## 12. Synthetic checks and canary telemetry

Synthetic checks inject intentional signals to verify the path from source to observability backend. Canary telemetry can be scheduled metrics, logs, or test events verified upon arrival.

Synthetic checks should verify:

- Producers or probes can generate signals.
- Signals traverse agents/collectors and networks.
- The backend ingests and stores the data.
- Queries locate the signal by ID.
- Alert/detection rules fire when the signal is intentionally withheld.
- Notification routes deliver to designated test channels.

A synthetic check hitting only a health endpoint misses databases, queues, and telemetry pipelines. Select probes matching your goal: health, dependencies, user journeys, or telemetry ingestion.

### Separate canaries from real traffic

Apply explicit labels or event types such as `traffic_type=synthetic`, without letting those labels bypass production alert handling. Canaries should use safe test accounts and data; never generate real financial transactions or emails to real users.

### Probe across multiple failure domains

If all probes run inside the same cluster as the application, a cluster outage takes down both service and probes together. Place independent probes in another region or external monitoring service to validate endpoints and ingestion paths.

## 13. Designing SLIs for observability data quality

Monitoring data itself should be managed as a service with quality goals. Useful SLIs include:

| SLI | Interpretation |
|---|---|
| Telemetry freshness | Ratio of samples ingested within the freshness window |
| Source coverage | Ratio of expected sources reporting fresh data |
| Event completeness | Ratio of expected events/partitions received and verified |
| Ingestion success | Ratio of records accepted by the backend |
| Pipeline delivery latency | Time from event time to ingest time |
| Alert evaluation freshness | Latest rule evaluation timestamp vs. schedule |
| Notification delivery | Ratio of alerts delivered to expected endpoints/channels |

For example, a freshness SLI can be expressed as:

\[
\text{Freshness SLI} =
\frac{\text{measurement intervals with fresh data within limit}}
{\text{total expected measurement intervals}}
\]

For source coverage:

\[
\text{Coverage} =
\frac{\text{expected sources with fresh data}}
{\text{total expected sources}}
\]

Denominators must come from expected inventories or schedules, never solely from currently observed sources. Deriving denominators from observed data makes missing sources disappear from the math, letting coverage falsely read 100%.

### Telemetry SLOs

Not every metric needs its own SLO. Select signals vital for operations and incident detection. Examples:

- 99.9% of critical service heartbeats ingested within 2 minutes.
- 100% of backup jobs record completion results before deadline.
- 99.5% of expected scrape targets observed in every window.
- Critical alerts evaluated and delivered to on-call channels within target latency.

Targets must be approved by owners and stakeholders based on risk. Telemetry SLOs do not replace service SLOs; they certify that visibility is trustworthy enough to operate against service SLOs.

## 14. Avoiding false positives and alert fatigue

No-data alerts generate noise when operating schedules and semantics are misunderstood. Jobs paused on weekends, services intentionally scaled to zero, or error-only metrics produce legitimate absences.

False-positive controls:

- Use expected schedules and owner-backed maintenance windows.
- Sync inventories with deployment and scaling events.
- Apply bounded grace periods when new targets start up.
- Emit dedicated heartbeats rather than overloading event counts to check liveness.
- Alert only when a source was expected to report.
- Require multiple consecutive missed samples or cadence-matched windows.
- Separate stale, missing, zero, and partial data.
- Ensure maintenance suppressions auto-expire.
- Never suppress monitoring-stack alerts if they are the sole detection path.

### Maintenance and suppression

Suppressions must record reason, requester, scope, start/end times, and linked ticket. Never use open-ended maintenance windows. If maintenance runs long, owners must intentionally extend it and evaluate the risk of monitoring blindness.

### Tier alerts by impact

A dev exporter dropping telemetry may need only a ticket; a production region losing payment telemetry demands an immediate page. Severity must consider service criticality, scope of lost sources, backup probes, incident blindness, and expected time to restore visibility.

## 15. Runbook when observability data disappears

Runbooks must help on-call identify which layer lost data and whether the real service is down or only the monitoring path failed.

### Step 1: Confirm scope

- Which signals stopped updating?
- Which producers, services, regions, tenants, or partitions are affected?
- When did the last data arrive?
- Is only one dashboard/query empty, or does the backend lack records too?
- Do synthetic canaries still reach the backend?

### Step 2: Check producer and target

- Is the service/process still running?
- Are exporters/agents running and scrape endpoints reachable?
- Is the target still present in service discovery/inventory?
- Have credentials, certificates, or permissions expired?
- Did instrumentation configs change in a recent release?

### Step 3: Trace the pipeline

- Is the collector showing accepted/refused/dropped records?
- Are queues building backlogs or rising oldest-event ages?
- Are exporters hitting retries, timeouts, or rate limits?
- Does the backend report ingestion errors, quota limits, or storage issues?
- Are queries/indexes failing or using newly altered filters?

### Step 4: Cross-check service health independently

- Are synthetic user journeys succeeding?
- Do gateway/access logs or provider metrics show traffic?
- Do databases, brokers, or external dependencies emit independent signals?
- Did a deployment/config change coincide with data loss?

### Step 5: Restore and verify

- Restore producer/agent/collector/backend per its runbook.
- Confirm both canaries and real data reappear.
- Verify completeness across regions/partitions/tenants.
- Verify alert rules evaluate and notifications deliver.
- Record the blind telemetry window and operational decisions made during it.
- If lost telemetry cannot be replayed, document the evidence gap and assess impact.

Do not close the incident solely because charts show data again. Confirm collection, alerting, and notification pipelines all work, and review events that may have occurred during the unobservable interval.

## 16. Example: transaction metrics vanish while dashboards stay silent

A payment service emits `payment_requests_total` from an application exporter. Dashboards display request rate and error rate. After a deployment, an exporter config change stops exposing that metric. The application continues serving requests, yet no new time series appear. Panel queries are configured to treat missing values as 0, so charts look like zero traffic and emit no error-rate alert.

**Detection:** An external synthetic payment test runs. The gateway logs the request, yet canary metrics never arrive in the monitoring backend. Meanwhile, the producer heartbeat freshness alert transitions to stale.

**Isolation:** The team checks the application and confirms transactions are processing. The exporter endpoint lacks the metric post-deploy; collectors and the backend still ingest canaries from other services. The fault lies in payment service instrumentation/configuration.

**Remediation:** Restore exporter config, verify metric schema and labels, and remove the rule converting missing series into zeros prior to freshness checks. Add alerts for missing heartbeats and missing expected metrics.

**Verification:** Synthetic transactions succeed, request counters increment, fresh heartbeats arrive, source coverage passes, and test notifications reach on-call. The team documents the untrusted dashboard interval and reconciles transactions against the payment ledger.

The lesson is that a chart reading zero does not prove request rate is zero. Independent signals are needed to confirm producers and telemetry paths remain active.

## 17. Sample missing-data detection configuration

The template below illustrates declaring expected sources, freshness, completeness, and actions. Translate it into rules suited to your actual monitoring platform.

~~~yaml
missing_data_detection:
  signal: "payment_service_heartbeat"
  owner: "Payment Platform on-call"
  expected_sources:
    - "region-a/payment-api"
    - "region-b/payment-api"
  cadence:
    expected_interval_seconds: 30
    freshness_limit_seconds: 120
    consecutive_missed_windows: 2
  completeness:
    minimum_sources: 2
    required_dimensions:
      - "environment"
      - "region"
  validation:
    require_event_time: true
    require_ingest_time: true
    reject_unknown_schema: true
  alerts:
    source_missing:
      severity: "critical"
      notify: "payment-on-call"
    telemetry_stale:
      severity: "high"
      notify: "observability-on-call"
    completeness_below_target:
      severity: "high"
      notify: "service-owner"
  maintenance:
    suppression_requires_ticket: true
    maximum_suppression_minutes: 60
  recovery:
    require_canary_delivery: true
    verify_source_coverage: true
~~~

This illustrates policy structure. `expected_sources` must stay synced with an authoritative inventory; if this list disappears alongside service discovery, no-data detection can still miss targets.

## 18. Testing missing-data detection capabilities

Do not assume no-data alerts work just by reading rules. Intentionally drop a signal in a test environment and confirm alerts fire on time, carry the right severity, and reach the right people.

| Scenario | How to simulate in test | What to verify |
|---|---|---|
| Producer heartbeat stops | Stop emitter or block test endpoint | Missing heartbeat alert fires within freshness window |
| Exporter stops exposing metric | Alter test config or stop exporter | Target/metric absence detected |
| Collector drops records | Configure controlled drops | Dropped count climbs and completeness alert fires |
| Ingestion endpoint fails | Block endpoint or use failing test sink | Canary fails to reach backend and pipeline alert fires |
| One region disappears | Disable source in one test region | Expected-vs-observed identifies missing region |
| Batch job fails to finish | Omit completion event or fail job | Dead-man alert fires at deadline |
| Partial batch | Process only a subset of partitions | Completeness/control total detects gap |
| Queue consumer hangs | Stop test consumer | Heartbeats/offsets stall and queue age alerts fire |
| Broken dashboard query | Alter test label/filter | Query health or synthetic panel check catches it |
| Alert notification fails | Block test route | Delivery failure or independent dead-man alert fires |
| Maintenance suppression expires | Create short test suppression | Alerting resumes upon expiry |

### Pass criteria

- Alert fires within committed lead time.
- Alert accurately names missing signal, service, environment, and dimension.
- Severity matches operational impact.
- Notification reaches the right on-call or owner.
- Runbook link opens and provides appropriate investigation steps.
- When data returns, alerts resolve per defined criteria.
- Missing values are never shown as zero or healthy.
- Evidence records timestamps, rule evaluations, and notification deliveries.

Testing must not disrupt production telemetry. Use test namespaces, synthetic signals, or scoped fault injection. When testing production alert routes, use approved canary notifications to avoid triggering false incidents.

## 19. Evidence required for Operational Readiness Review

ORR must verify a service can detect when observability data is missing, stale, or incomplete. Reviewers inspect data contracts, expected inventories, rules, pipeline health, and test results.

| Topic | Evidence to review | Evaluation question |
|---|---|---|
| Signal inventory | Catalog of key metrics/logs/traces/heartbeats/job results | Which data must exist to operate the service? |
| Data contracts | Producer, cadence, freshness, completeness, owner | Is it clear when data counts as missing? |
| Source inventory | Expected targets by service/region/partition | Can targets vanishing from discovery be detected? |
| Freshness | Event time, ingest time, last-seen, freshness SLIs | Is stale data caught even while series exist? |
| Completeness | Expected-vs-observed, sequence gaps, batch control totals | Are partial data losses caught? |
| Heartbeat/dead-man | Heartbeat emitters, completion events, alert rules | Are overdue silent producers/jobs detected? |
| Pipeline health | Agent/collector/exporter/queue/ingestion metrics | Are broken monitoring paths detected? |
| No-data semantics | Query, dashboard, and alert handling of zero/missing/stale | Is missing data ever rendered as healthy or zero? |
| Synthetic/canary | Probe definitions, canary results, backend queries | Is the data path checked independently? |
| Alert routing | Rule evaluations, delivery receipts, owners | Do missing-data alerts reach the right owners? |
| Runbook | Steps to isolate producer, pipeline, backend, and service | Does on-call know where to start investigating? |
| Testing | Missing/stale/partial/region-loss/notification-failure tests | Have no-data alerts been tested practically? |

### Minimum readiness criteria

Before service handoff, demonstrate:

- Critical signals have owners and expected cadences.
- Freshness and completeness thresholds are defined by purpose.
- An independent, trustworthy expected inventory or schedule exists.
- Zero, missing, stale, and partial data are distinguished.
- Heartbeats or completion events detect silent producers/jobs.
- The monitoring pipeline is observed from producer through query/alert.
- Canaries/synthetic checks cover critical telemetry paths.
- No-data alerts have severity, owners, notifications, and runbooks.
- Maintenance suppressions carry tickets, scopes, and expirations.
- Missing-data scenarios have been tested with recorded evidence.
- Operators can measure blind monitoring windows and assess their impact.

If a team only has dashboards plotting available data without expected inventories or no-data detection, silent-failure detection is unproven. Record this as a readiness gap rather than passing an alert-free panel.

## 20. Common mistakes

**Assuming no alerts means healthy.** Alerts may not be running or data may have stopped reaching the backend. Monitor freshness, rule evaluations, and notification paths.

**Converting missing values into zero.** This hides vanished sources. Use zero only when producers are verified alive and emitting zero events.

**Tracking only aggregates.** A region or tenant can disappear while totals still look reasonable. Compare expected-vs-observed across key dimensions.

**Heartbeats proving only process liveness.** A process can emit heartbeats while stuck on requests or queues. Pair with business probes and progress signals.

**Lacking an expected inventory.** Without knowing which sources must report, lost targets go undetected. Maintain an owned list of expected sources.

**Monitoring only producers, not ingestion.** Generated metrics can drop mid-pipeline. Use end-to-end canaries and monitor collectors/backends.

**One freshness threshold for all data.** Cadences differ across events, batches, metrics, and backups. Set limits by semantics and schedule.

**No-data alerts on error-only metrics.** Absence may be normal state. Classify signals before applying dead-man rules.

**Unexpiring maintenance suppressions.** Monitoring can stay disabled indefinitely. Require tickets, owners, and auto-expiration.

**Not testing notification paths.** Rules fire while nobody receives notifications. Test delivery and maintain independent escalation channels.

**Failing to record blind intervals.** Once telemetry returns, teams forget to inspect events missed during downtime. Log blind windows and cross-check independent sources.

## 21. Review closure checklist

Before ORR signs off on missing-data detection readiness, verify:

- Critical signals, producers, and owners are cataloged.
- Expected cadence, freshness objectives, and completeness objectives are defined.
- Event time and ingest time can be compared.
- Expected source inventory does not depend solely on the monitored discovery path.
- Zero, missing, stale, partial, and late data have distinct interpretations.
- Heartbeats/dead-man switches detect overdue silent producers, workers, and jobs.
- Collectors, exporters, queues, ingestion, storage, queries, and alert evaluation are monitored.
- Expected-vs-observed checks cover needed regions, partitions, or tenants.
- Synthetic/canary telemetry tests the path end-to-end.
- No-data alerts have thresholds, severity, owners, runbooks, and notification routes.
- Suppressions/maintenance windows have scopes, tickets, and expirations.
- Tests for missing heartbeats, stale data, partial batches, region loss, and notification failure have passed.
- On-call can identify blind monitoring periods and assess impact.
- Remaining gaps have owners, deadlines, and risk acceptance from proper authority.

A trustworthy monitoring system must know when it can no longer see the system. When data presence, freshness, and completeness are tracked as dedicated operational signals, teams distinguish zero activity from lost observability, catch silent failures sooner, and base ORR decisions on solid evidence.
