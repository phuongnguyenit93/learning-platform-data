# Detecting Delayed or Missing Data Instead of Displaying Unverified Healthy States

A developer deploys the **billing-api** service from an Internal Developer Platform (IDP) golden path. The dashboard shows a zero error rate, flat latency, and all pods Ready. Yet at 09:15, support reports that customers cannot complete payments. Looking closer, the developer notices charts stopped updating at 09:02: the Collector queue backed up and new data never reached the backend. The dashboard kept rendering the last known point, making stale data look like a healthy system.

Another case: a nightly scheduled worker emits no metrics during the day because it has no scheduled run. If the platform treats any gap without samples as an outage, the on-call team gets flooded with false alerts. Both examples illustrate one rule: **no new data does not mean no errors, nor does it automatically mean an error**. To interpret signals accurately, the platform must know which signals are expected, when the latest data arrived, how much delay is acceptable, and whether the observability pipeline itself is healthy.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is an internal product helping developers create services, provision resources, and deploy along paved paths. The service catalog describes services, owners, workloads, and environments; templates configure instrumentation; self-service APIs and policies manage lifecycles; and the **Application Observability** layer helps users evaluate status based on trustworthy data. Consequently, detecting delayed or missing telemetry must be a built-in capability across golden paths, dashboards, and alerting.

This lesson explains how to distinguish **freshness, completeness, availability, and correctness**; manage event time, observed time, and ingest time; detect ingestion lag, scrape/export failures, late arrivals, and clock skew; define expectations per workload type; build `FRESH/DELAYED/STALE/MISSING/UNKNOWN/NOT_EXPECTED` states; and design dashboards, PromQL, alerts, reconciliation, and testing. Metric names, thresholds, YAML, and queries are illustrative examples to adapt to your backend, versions, and real cadences.

## 1. No Sample Does Not Mean Zero

Dashboards can display several states that look superficially similar while carrying very different meanings:

- **Value equals 0:** fresh measurements exist and the actual measured value is 0.
- **No sample:** the query found no data points within the selected range.
- **Stale sample:** data exists, yet the latest point is past the freshness deadline.
- **Data arriving late:** the source emitted telemetry, but the pipeline has not delivered or finished processing it.
- **Data not expected:** the workload is outside its schedule or the signal does not apply in the current state.
- **Unknown:** insufficient evidence due to lost telemetry, query failure, permission limits, or source state.

| Scenario | What the Dashboard Knows | Appropriate Display |
|---|---|---|
| Fresh sample with error count = 0 | Observed recently and value is 0 | 0 errors in measurement window |
| No requests in window | No traffic recorded | Insufficient samples or no traffic |
| Collector disconnected | Pipeline is not delivering data | Telemetry degraded/unavailable |
| Latest metric from 20 minutes ago | Data is old | Stale — cannot conclude current state |
| Batch job runs only at 02:00 | Outside scheduled run | Not expected / awaiting next run |
| Backend query timed out | Cannot retrieve result | Unknown / query unavailable |
| Fresh probe failed | External check directly observed failure | Service check failed |

**Never coerce null, missing, or stale values to 0 to make charts look continuous.** Nor paint a panel green simply because no alert is firing. A healthy status requires fresh evidence within published expectations.

### 1.1. Example: Two Charts That Look Alike Yet Mean Different Things

Suppose an error counter records:

~~~text
09:00  0
09:01  0
09:02  0
09:03  no sample
09:04  no sample
09:05  no sample
~~~

If scrapes continue and the counter stays flat, there is **fresh evidence of zero increase**. If scraping/exporting stopped, the gap means **no new evidence**. Line interpolation across missing points can make both look identical; dashboards must show timestamps/freshness separately and highlight missing-data states.

### 1.2. Clear Definitions of Related Concepts

| Concept | Question | Example |
|---|---|---|
| **Freshness** | Is the latest data recent enough? | Latest sample is 40 seconds old |
| **Completeness** | Did all expected data arrive? | 9,800 of 10,000 events processed |
| **Availability** | Can the source/pipeline deliver data? | Collector exports succeeding |
| **Correctness** | Are values and semantics accurate? | Timestamps unskewed, counters not double-counted |
| **Timeliness** | Does data arrive before business deadlines? | Summary ready before 06:00 |
| **Coverage** | Are all expected services/workloads emitting signals? | 98% of production services have heartbeats |

These concepts relate without replacing each other. A pipeline can be available while data is stale; data can be fresh while missing 30% of partitions; a metric can be complete yet have wrong units or identity.

## 2. Building a Data Expectation Contract

To know data is missing, the platform must know **what should exist, from where, how often, and with what maximum allowed delay**. A blanket rule like “every metric must have a sample every minute” fails across HTTP APIs, workers, batches, and previews.

### 2.1. Contract by Workload Profile

| Workload | Expected Signals | Example Cadence / Deadline | When Data Is Absent |
|---|---|---|---|
| Production HTTP API | Service heartbeat, request metrics, collector health | Heartbeat every 30–60s | Check telemetry and synthetic traffic |
| Background worker | Worker heartbeat, completed jobs, queue age | Heartbeat every 30s; job metrics on execution | Distinguish dead worker from idle queue |
| Event consumer | Heartbeat, consumer lag, processed offsets | Short interval with watermark | Inspect broker, consumer, and ingest |
| Scheduled batch | Run-start/run-complete, output freshness | Nightly schedule, 06:00 deadline | Alert only after missed deadline |
| Preview environment | Deploy status, smoke-test result, resource state | Post-deploy and within TTL | Do not enforce production cadence |
| Local/dev | Instrumentation check while active | During dev sessions | Never page when environment is idle |
| Telemetry Collector | Receiver/exporter health, queues/drops, last export | Continuous or periodic scrape | Alert platform pipeline team |
| SLO rollup | Defined evaluation window | Per evaluation interval | Flag insufficient data |

Cadences above are examples. Define **expected cadence, max acceptable delay, grace period, quiet periods, and lifecycle** per profile. One service may emit multiple signals with different cadences.

### 2.2. Telemetry Contract Metadata

A profile might declare:

~~~yaml
# Pseudoconfiguration, not a standard backend schema.
telemetryContract:
  id: http-service-v2
  version: 2
  serviceIdentity:
    source: verified-service-catalog
    required: [catalogEntityId, environment, workload]
  signals:
    - id: service-heartbeat
      kind: heartbeat
      expectedEverySeconds: 30
      maxDelaySeconds: 90
      requiredEnvironments: [staging, production]
    - id: http-request-metrics
      kind: event-driven
      maxDelaySeconds: 120
      minimumTrafficRequired: false
    - id: collector-export
      kind: pipeline-health
      expectedEverySeconds: 30
      maxDelaySeconds: 120
  lifecycle:
    previewTtlHours: 48
    ignoreAfterDecommission: true
  missingData:
    state: UNKNOWN
    neverConvertToZero: true
~~~

This is a conceptual contract. Real systems need validators and controllers enforcing these fields; YAML alone never emits heartbeats or monitors freshness.

### 2.3. Expected Signal Registry

Maintain a registry keyed by **service ID + workload profile + environment + signal type**, rather than inferring expectations only from previously seen series. If a series disappears completely, a query looking only at existing series may never realize it was expected.

The catalog or telemetry control plane should know:

- Whether the service/workload is active or decommissioned.
- Whether the environment is deployed and expecting traffic.
- Which signals are mandatory under the profile.
- Signal cadences and deadlines.
- Owners and fallback teams.
- Contract versions and effective dates.
- Approved exceptions with TTLs and justifications.

Reconcile the registry against deployments and runtime discovery so expired previews are not expected and newly deployed workloads are not overlooked.

## 3. Distinguishing Event Time, Observed Time, and Ingest Time

A telemetry event carries multiple timestamps. Picking the wrong timestamp skews freshness calculations.

| Timestamp | Meaning | Example |
|---|---|---|
| **Event time / Timestamp** | When the event actually occurred at the source | Request finished at 09:00:02 |
| **Observed time** | When the Collector/receiver observed or received the record | Agent received at 09:00:04 |
| **Ingest time** | When the backend accepted/persisted the record | Backend stored at 09:00:12 |
| **Processing time** | When a processor finished handling it | Enrichment completed at 09:00:15 |
| **Query time** | When dashboards/alerts evaluate the data | Queried at 09:01:00 |

The OpenTelemetry Logs Data Model defines `Timestamp` and `ObservedTimestamp`; depending on the source, one may be omitted. Metrics and spans have their own timestamp/temporality rules, and backends may add ingest metadata. Verify the exact semantics of your exporters and storage engine.

### 3.1. Measuring Freshness Toward Which Goal?

At least two measurements matter:

\[
\text{Source age} = \text{now} - \text{event time}
\]

\[
\text{Delivery lag} = \text{ingest time} - \text{event time}
\]

Source age shows how old the underlying state is. Delivery lag shows how long the pipeline took to deliver data to the backend. If source clocks drift, both skew—so pair them with observed time/heartbeats and clock health checks.

Example:

~~~text
Event occurred:  09:00:00
Collector saw:   09:00:03
Backend ingest:  09:00:10
Dashboard query: 09:00:30

Source age at query = 30 seconds
Delivery lag        = 10 seconds
Collector transit   = 3 seconds
Backend/query gap   = 20 seconds
~~~

Looking only at event timestamps might lead a dashboard to think the pipeline is 30 seconds behind, whereas 10 seconds was delivery lag and 20 seconds was the gap between ingest and query. Measure each stage to debug accurately.

### 3.2. Clock Skew

If an application clock runs 5 minutes fast, event timestamps appear in the future. If it runs slow, freshly ingested records look stale.

Safeguards:

- Synchronize node/VM/container host clocks using environment standards.
- Monitor clock offset/skew across hosts and clusters.
- Bound implausible future or distant-past timestamps.
- Store event time separately from observed/ingest time.
- Avoid silently overwriting raw timestamps when audits require them; record normalized timestamps and reasons separately.
- Raise findings when skew crosses thresholds.

Never trust unverified timestamps supplied by Internet clients as authoritative clocks for SLOs or retention.

### 3.3. Late-Arriving Events

Events can arrive late due to queues, retries, offline buffers, or network partitions. Event-time queries can shift retroactively as late data lands, and premature alert evaluations can fire false missing-data pages.

Define explicitly:

- Allowed lateness / window grace periods.
- Watermarks or window-closing rules.
- Duplicate/replay handling.
- Rollup recalculation rules for late arrivals.
- When a result becomes final.
- When to fire a “late data” alert versus marking results provisional.

For real-time incidents, do not wait indefinitely for complete data. Display **provisional/partial** results alongside freshness indicators and update as late records arrive.

## 4. Per-Signal Freshness

A dashboard might have fresh logs alongside stale traces, or fresh metrics while log ingestion halted. **Never summarize all signals under a single global timestamp.**

| Signal | Freshness to Measure | Evidence Source |
|---|---|---|
| Application metrics | Latest sample timestamp per service/env | Metrics backend and scrape/export health |
| Logs | Latest event/observed/ingest timestamps | Log receiver/index metadata |
| Traces | Span ingest time and sampling-adjusted completeness | Trace backend/Collector |
| Synthetic probes | Latest probe run timestamp and result | Probe scheduler/result store |
| RUM | Latest event time alongside traffic/sampling context | Browser SDK ingestion |
| Kubernetes state | Latest watch/cache update time | Cluster observer |
| Collector | Receiver/exporter success, queues, drops | Collector internal telemetry |
| SLO rollup | Evaluated window and data watermark | SLO evaluator |
| Batch output | Output data event time and latest partition | Pipeline/job metadata |

### 4.1. Freshness Cannot Rely Only on Business Event Timestamps

A low-traffic API may emit no request metrics for minutes while both the process and telemetry pipeline remain healthy. Using request counter timestamps to judge Collector health creates false positives.

Separate four signals:

- **Workload heartbeat:** periodic proof from service/agent that runtime/SDK is alive.
- **Business activity:** actual requests, jobs, and domain events.
- **Pipeline heartbeat:** proof from Collector/gateway that transport and ingest work.
- **Synthetic signal:** independent external probe verifying a sample journey.

That way, “no business events” is never confused with “no telemetry.”

### 4.2. Heartbeats Need Identity and Lifecycle Awareness

A useful heartbeat carries service ID, environment, component, source identity, timestamp, and contract version. Never let one standalone process emit a heartbeat on behalf of an entire service without modeling that relationship.

When a service scales to zero, heartbeats stop by design. The registry must read autoscaling/desired replicas and schedules so expected absence does not trigger false alerts. For multi-replica services, track heartbeats per workload or collector alongside readiness/replica counts to understand coverage.

## 5. Data State Model: FRESH, DELAYED, STALE, MISSING, UNKNOWN

Explicit data states keep dashboards and alerts from guessing.

| State | Conceptual Condition | Meaning to Users |
|---|---|---|
| **FRESH** | Data newer than freshness deadline | Recent evidence available |
| **DELAYED** | Data present, delivery lag past warning threshold but under hard deadline | Pipeline lagging; figures may be incomplete |
| **STALE** | Latest point older than max acceptable age | Cannot use this data to judge current state |
| **MISSING** | Mandatory signal absent beyond expected window | Source or pipeline may be broken; investigate |
| **UNKNOWN** | Undeterminable due to query/PDP/backend/registry errors | Insufficient evidence |
| **NOT_EXPECTED** | Signal inapplicable in current state/schedule | Do not treat as an error |
| **PARTIAL** | Subset of partitions/replicas/regions arrived while others lag | Incomplete view |
| **RECOVERING** | Fresh data resumed but verification window incomplete | Not yet fully healthy |

Compute states **per signal, service, environment, and time window**. Aggregate overall service status via explicit rules rather than picking the greenest signal.

### 5.1. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> FRESH: Valid fresh sample observed
    FRESH --> DELAYED: Delivery lag warning threshold crossed
    DELAYED --> FRESH: Lag returns within budget
    DELAYED --> STALE: Maximum acceptable age exceeded
    FRESH --> STALE: No new sample before deadline
    STALE --> MISSING: Required signal absent beyond missing window
    MISSING --> RECOVERING: New valid sample arrives
    STALE --> RECOVERING: New valid sample arrives
    RECOVERING --> FRESH: Verification window passes
    RECOVERING --> STALE: Freshness fails again
    UNKNOWN --> NOT_EXPECTED: Registry confirms signal not applicable
    NOT_EXPECTED --> UNKNOWN: Signal becomes expected
~~~

This diagram is a logical model. Define exact transition timers, grace periods, hysteresis, and out-of-order handling. Never flip a dashboard green on a single arriving sample while a backlog is still draining.

### 5.2. Aggregating Service Status

Example aggregation rules:

- User-facing SLI **FRESH and passing**: service behavior can be evaluated in the window.
- User-facing SLI **STALE/MISSING**: health status becomes **UNKNOWN**, never HEALTHY.
- Pipeline heartbeat **MISSING** while synthetic check **FAIL**: evidence shows both a service/edge issue and degraded telemetry; keep both findings visible.
- Metrics **FRESH** while logs **STALE**: service metrics are trustworthy, while log diagnosis is degraded.
- Batch signal **NOT_EXPECTED** before deadline: do not fire an alert.
- One region **PARTIAL**: overview displays the missing slice rather than reporting global health.

Signals do not carry equal weight. SLO/business signals determine user impact; pipeline health determines confidence in that evidence.

## 6. Pipeline Freshness: Measure Every Hop, Not Just the Backend

Data can stall at multiple hops:

~~~mermaid
flowchart LR
    A["Application / SDK"] --> B["Node agent / Collector"]
    B --> C["Local queue / retry buffer"]
    C --> D["Gateway / network"]
    D --> E["Processor / enrichment"]
    E --> F["Backend ingest"]
    F --> G["Index / query availability"]
    G --> H["Dashboard / alert evaluator"]
~~~

| Hop | Causes of Lag | Signals to Track |
|---|---|---|
| App → SDK | Batch export interval, blocked threads | SDK queues, export duration/errors |
| SDK → Collector | Network/DNS/TLS, bad endpoints | Receiver accepted/rejected counts, connections |
| Collector queue | Backpressure, memory limiter, retries | Queue size, oldest item age, drops |
| Gateway | Rate limits, networking, auth | Request latency/status, throttling |
| Processor | Slow enrichment, batch timeouts | Processing duration/queues |
| Backend ingest | Quotas, partitions, storage pressure | Ingest latency/rejected records |
| Index/query | Index refreshes, compaction, query backlog | Data availability lag, query latency |
| Alert evaluator | Evaluation schedule/backlog | Last successful evaluation |
| Dashboard cache | Cache TTL/stale caches | Last refresh, query result timestamps |

Collector and backend internal metric names vary by distribution and version. Use your platform's telemetry contract, pin versions, and verify real metrics rather than copying assumed names into production alerts.

### 6.1. Heartbeats Independent of Application Data

A service heartbeat should not rely exclusively on **the exact same single failure domain** as the signal it monitors without independent checks. If heartbeats, logs, and metrics all traverse one jammed Collector, all three vanish together and the system goes blind silently.

Combine:

- Agent/Collector self-telemetry sent via a separate pipeline/platform path.
- Synthetic probes from the control plane or external vantage points.
- Ingest canaries emitting records with known IDs and timestamps.
- Backend query canaries confirming ingested records become searchable.
- Alert evaluator heartbeats verifying the alerting engine itself runs on schedule.

Independence does not mean duplicating the entire stack—just avoiding **a single failure domain concealing itself**.

### 6.2. Canary Records

A canary can periodically emit a pipeline-identified record containing zero user data:

~~~json
{
  "canaryId": "telemetry-canary-prod-east-1",
  "signal": "ingest-path-check",
  "sequence": 18422,
  "eventTime": "2026-12-01T10:00:00Z",
  "emittedBy": "platform-observability-agent"
}
~~~

Backend queries fetch the latest sequence, compare event vs. ingest time, and confirm it lands in the right scope. Canaries prove **the canary's path** works; pair them with coverage checks to verify every tenant, partition, and service is monitored.

## 7. Prometheus and PromQL: Separating Zero, Absent, and Stale

Prometheus-compatible systems exhibit key behaviors:

- A series with value `0` is still a present series.
- When a target scrape fails, `up` typically records `0` for that scrape.
- If a target disappears from service discovery or scrape config, `up` itself can vanish.
- Instant queries apply a lookback window; stale samples can still return briefly per config.
- Range functions examine only samples inside the query range.
- Recording rules/queries can return an empty vector when matching series do not exist.

Combine **scrape target health, signal freshness, and expected-target inventory**.

### 7.1. Detecting Failed Target Scrapes

~~~promql
up{job="billing-api", environment="production"} == 0
~~~

This catches targets present in discovery whose scrapes failed. It misses targets dropped entirely from discovery.

### 7.2. Detecting Series Missing Samples Over a Window

~~~promql
absent_over_time(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m]
)
~~~

This returns a result when no samples appear in the window. Yet it is meaningful only when **the service/environment is actually expected to be active**. Running it against expired previews or idle batch jobs creates false positives.

### 7.3. Measuring Age from a Heartbeat Timestamp

Assuming a gauge stores the Unix epoch timestamp of the latest heartbeat:

~~~promql
time()
-
max by (catalog_entity_id, environment) (
  idp_service_heartbeat_timestamp_seconds
)
~~~

This yields age in seconds, provided the gauge holds reliable epoch timestamps without clock skew. Never confuse this with the scrape sample timestamp: if an exporter repeatedly emits an old event timestamp, scrapes stay fresh while the heartbeat payload is stale.

### 7.4. Measuring Age of the Latest Scraped Sample

~~~promql
time()
-
timestamp(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }
)
~~~

`timestamp()` returns when the stored time-series sample was scraped, not the heartbeat value inside it. This answers “is the backend receiving new scrapes?” rather than “is the underlying heartbeat event fresh?” Pairing both distinguishes **fresh scrapes carrying stale source payloads**.

### 7.5. Detecting Missing Expected Targets

`absent(up{...})` catches empty matches for a static selector, yet static queries do not track dynamic service discovery changes. In an IDP, compare **expected target inventory** against observed targets via a registry/controller or managed inventory recording metrics.

Never manufacture fake series by forcing missing values to `0` without preserving source state; that turns “non-existent” into “measured as zero.”

### 7.6. Be Careful with Empty-Vector Queries

Ratio divisions can return empty vectors or `NaN` when denominators are absent. Never blindly append `or vector(0)` to SLIs. Emit a **separate state series** or status query preserving “insufficient data” semantics instead of converting empty data into 0% errors.

## 8. Logs and Traces: Observed Time and Ingest Lag

Logs often arrive delayed due to batching, file tailing, retries, disk buffers, or backpressure. Traces arrive span by span; a trace becomes complete only after all participating services finish and export.

### 8.1. Logs

Track separately:

- Latest event timestamp.
- Latest observed timestamp at receiver/Collector.
- Latest ingest timestamp at backend.
- Index/searchable timestamp if ingestion and search availability differ.
- Agent/Collector queue age, drops, and errors.
- Count of records arriving past allowed lateness.

A “last 5 minutes” event-time query misses newly ingested logs carrying older event timestamps. Dashboards should offer an **ingest-time window** for pipeline debugging.

### 8.2. Traces

Missing traces for a single request do not prove the trace pipeline broke, because sampling may drop requests. Track:

- SDK/Collector spans received, exported, and rejected.
- Tail-sampling decision counts per policy.
- Queues, backpressure, and dropped spans.
- Ingest-to-query lag.
- Trace completeness where measurable by the backend.
- Synthetic traces or canary spans configured for guaranteed retention.

**Never use “trace not found” as a sole heartbeat.** Sampling, propagation gaps, and low traffic all prevent traces from appearing.

### 8.3. Logs and Traces Are Not Guaranteed Audit Streams

When business rules require lossless evidence, use dedicated audit/event pipelines with guaranteed durability, delivery semantics, integrity, and reconciliation. Best-effort telemetry can sample, drop, or expire; never treat it as the sole source of truth for approvals or provisioning history.

## 9. Stream Processing, Watermarks, and Late Data

For Kafka/Flink or event-driven pipelines, freshness depends not just on the latest timestamp, but on **event-time watermarks and consumer lag**.

### 9.1. Core Concepts

- **Event time:** when the business event occurred.
- **Processing time:** when the consumer processes it.
- **Ingest/arrival time:** when the event reaches the broker or processor.
- **Watermark:** estimated event-time progress indicating how complete a time window is.
- **Consumer lag:** offset distance or backlog size, depending on broker/metric.
- **Allowed lateness:** window during which late events still update results.

Low consumer lag does not guarantee good event-time freshness: if producers halt, consumers have zero backlog while business data stops arriving. Conversely, rising lag while watermarks remain inside deadlines may not yet impact users.

### 9.2. Watermarks and Completeness

A 09:00–09:05 window may remain incomplete at 09:05 if events arrive late. Systems can label windows:

- **PROVISIONAL:** interim results subject to late updates.
- **FINAL:** watermark passed window end plus allowed lateness.
- **INCOMPLETE:** one or more partitions/sources failed to advance.
- **UNKNOWN:** watermark or pipeline state unavailable.

Never present provisional aggregations as final numbers. Real-time dashboards can display provisional values provided they surface state and lag clearly.

### 9.3. Multi-Dimensional Lag Metrics

| Metric | Question |
|---|---|
| Consumer offset lag | How many messages remain unprocessed? |
| Oldest event age | How long has the oldest queued event waited? |
| Processing duration | How long does processing one event take? |
| Watermark lag | How far behind wall clock is event-time progress? |
| Partition completeness | Is any single partition stalled? |
| Late event count | How many events arrived past expected lateness? |
| Output freshness | How recent is the latest finalized output? |

For partitioned streams, pipeline-wide averages can mask one stalled partition. Surface top-N/alerts per managed partition or source without creating unbounded dynamic key cardinality.

## 10. Batch and Scheduled Workloads: Missing Data by Deadline

For scheduled jobs, never apply “missing sample for 5 minutes = MISSING.” Track **expected schedule, start time, deadline, and grace period**.

### 10.1. Example Batch Schedule

~~~yaml
scheduledWorkload:
  id: nightly-invoice-summary
  serviceId: svc_invoice_worker
  environment: production
  schedule: "0 2 * * *"
  timezone: UTC
  expectedCompletionBy: "06:00"
  gracePeriodMinutes: 15
  signals:
    - run-start
    - run-complete
    - output-freshness
    - record-count
  missingRunState: MISSING_AFTER_DEADLINE
~~~

Cron expressions and timezones must match your scheduler, accounting for DST and holidays. For a 06:00 deadline, before 06:15 the state is “not yet due” or “running”; missing `run-complete` past the grace period flips to missing/late per contract.

### 10.2. Run Heartbeats and Completion Events

A scheduled job should emit:
- Run ID and schedule ID.
- Expected start/deadline.
- Started timestamp.
- Completed timestamp.
- Terminal outcome: succeeded/failed/canceled.
- Output watermark/freshness.
- Record/partition counts or checksums as appropriate.

If a job crashes before emitting `run-start`, the scheduler/controller must act as the independent expectation source—an in-process heartbeat cannot report its own failure to start.

### 10.3. Data Freshness Differs from Job Exit Success

A job can exit `0` while writing incomplete or stale output. Check:

- Latest business event time inside output.
- Expected partitions, files, and record counts.
- Source-to-target completeness.
- Data quality validations.
- Whether downstream consumers received the new dataset.

**Process succeeded** does not necessarily equal **data fresh and complete**.

## 11. Synthetic Checks and Canary Data to Verify End-to-End Paths

Synthetic probes and canary records add independent proof when traffic is low or pipelines go quiet.

### 11.1. Synthetic Service Checks

A probe tests DNS/TLS/HTTP, test auth, response schemas, and safe postconditions. Define:
- Probe regions/locations.
- Target/service/environment.
- Cadence and timeout.
- Managed test accounts/data.
- Zero real transactions or side effects.
- Queryable results with explicit timestamps.

A passing synthetic test proves the sample path from that vantage point, not every user, route, or tenant.

### 11.2. Telemetry Canaries

A canary emits a known ID/sequence periodically through the target ingest pipeline. Backends verify it arrives within expected latency.

~~~json
{
  "canaryId": "telemetry-canary-prod-east-1",
  "signal": "ingest-path-check",
  "sequence": 18422,
  "eventTime": "2026-12-01T10:00:00Z",
  "emittedBy": "platform-observability-agent"
}
~~~

Canaries must exclude PII/secrets and stay isolated from service business metrics. They prove **the canary's path** works; pair them with mapping/coverage checks to confirm individual tenants, partitions, and services are tracked.

### 11.3. Independent Failure Domains

If canaries, app telemetry, Collector health, and dashboards all share one backend, a backend outage silences everything at once. Use a separate platform health channel or external probe to catch backend, query, or alert-evaluator outages without duplicating the entire stack—avoid **a single failure domain masking itself**.

## 12. Alerting on Stale and Missing Data

Alerts for delayed/missing data must identify **which signal, source, service, how late, and what impact**. Never apply one rule across every profile.

### 12.1. Alert Types

| Alert | Trigger | Typical Recipient |
|---|---|---|
| Source heartbeat missing | Service/agent misses heartbeat deadline | Service owner or runtime owner |
| Collector export delayed | Queue age/export lag exceeds budget | Platform observability |
| Backend ingest delayed | Records reach backend late | Backend/observability operator |
| Query/index unavailable | Data ingested yet unqueryable | Observability backend on-call |
| Business data stale | Output misses freshness deadline | Data/service owner |
| Partial partition | One source/partition stops advancing | Pipeline/source owner |
| Synthetic probe failed | Sample journey fails | Service/edge on-call |
| Alert evaluator stale | Rules fail to evaluate on cadence | Platform alerting |
| Expected target missing | Catalog/deployment expects runtime that is absent | Service/platform owner |

### 12.2. Severity by Impact and Confidence

- **Page:** observability loss on critical systems so severe that status cannot be verified, or paired with synthetic/business evidence of user impact.
- **Warning/ticket:** pipeline lagging within grace periods or fallback evidence remains available.
- **Informational:** inapplicable signals or off-schedule workloads.
- **Security/operations incident:** metadata spoofing, misrouted tenants, or data integrity risks.

Never page simply because a business-event metric is idle during zero expected traffic. Conversely, never ignore tier-1 telemetry loss that blinds on-call responders during incidents.

### 12.3. Hysteresis and Recovery

Use grace periods, pending durations, recovery windows, and debouncing to stop flapping:

1. Enter DELAYED when lag crosses warning thresholds.
2. Enter STALE past max acceptable age.
3. Enter MISSING past missing windows when expected.
4. On sample return, enter RECOVERING.
5. Return to FRESH only after a valid verification window/sample count.
6. Preserve telemetry-loss incidents for review even after service SLIs recover.

## 13. Illustrative PromQL for Stale/Missing Detection

Assume the platform exposes heartbeat metrics and an active-status registry. Metric names below are **illustrative internal contracts**, not Prometheus or OpenTelemetry defaults.

### 13.1. Heartbeat Age Exceeding Threshold

~~~promql
time()
-
max by (catalog_entity_id, environment) (
  idp_service_heartbeat_timestamp_seconds{
    environment="production"
  }
)
> 120
~~~

This rule fits services expecting 30s heartbeats and a 120s max delay per profile. If the heartbeat series disappears completely, the expression yields an empty vector—pair with expected-target inventory and absence checks.

### 13.2. No Heartbeat in Window

~~~promql
absent_over_time(
  idp_service_heartbeat_timestamp_seconds{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m]
)
~~~

Validate via the registry that the service is active and heartbeats are expected. Never attach this blindly to every service by name alone.

### 13.3. Target Scrape Failure

~~~promql
up{
  job="billing-api",
  environment="production"
} == 0
~~~

This catches targets scraped with failures. Missing discovery targets still require expected-inventory reconciliation.

### 13.4. Ingest Lag

Assuming a gauge stores lag between ingest time and event time:

~~~promql
max by (tenant_id, signal_type, region) (
  idp_telemetry_ingest_lag_seconds
)
~~~

For p95 lag, use a proper histogram/summary rather than averaging per-partition p95s across the pipeline.

### 13.5. Late Event Ratio

~~~promql
sum(
  rate(idp_telemetry_late_events_total{
    environment="production"
  }[10m])
)
/
clamp_min(
  sum(
    rate(idp_telemetry_events_received_total{
      environment="production"
    }[10m])
  ),
  0.000001
)
~~~

This measures late arrivals among received events, not missing events that **never arrived**. Counting missing events requires expected counts, watermarks, heartbeats, or source reconciliation.

### 13.6. Never Use Zero Fallbacks Indiscriminately

Avoid writing:

~~~promql
absent_over_time(idp_service_heartbeat_timestamp_seconds[5m]) or vector(0)
~~~

and treating `0` as healthy. `vector(0)` strips identity/scope metadata and masks missing states. Emit an explicit registry-backed state series or dedicated status query preserving missing-data semantics.

## 14. Dashboards: Always Show Freshness and Coverage Alongside Values

A number without a timestamp misleads viewers. Every service dashboard should include an explicit **data quality/freshness** section.

| Region | Content | Purpose |
|---|---|---|
| Service identity | Service ID, environment, owner, profile version | Confirm exact scope |
| User-facing SLI | Errors/latency/business outcomes | Assess impact when data suffices |
| Freshness summary | Last event, observed, ingest, query timestamps | Know how current numbers are |
| Pipeline health | Collector queues/exports, ingest/index lag | Pinpoint where data stalled |
| Coverage | Expected vs. observed signals/partitions/regions | Spot blind spots |
| Missing-data state | FRESH/DELAYED/STALE/MISSING/UNKNOWN | Never paint unverified green |
| Synthetic checks | Last probe, region, result | Independent proof |
| Change markers | Deploy/config/collector versions | Correlate changes |
| Actions | Runbook, owner, retry/diagnostic path | Next step |

### 14.1. Displaying Timestamps and Ages

Example:

~~~text
Service: billing-api / production

HTTP request metrics: FRESH
  last event:   09:14:58 UTC
  last ingest:  09:15:01 UTC
  age:          12s

Application logs: DELAYED
  last event:   09:14:40 UTC
  last ingest:  09:15:03 UTC
  delivery lag: 23s

Distributed traces: STALE
  last searchable span: 09:11:10 UTC
  age: 4m
  reason: collector export queue above threshold

Synthetic probe: PASS
  last check: 09:15:05 UTC
~~~

Numbers are hypothetical. A passing synthetic check does not erase `STALE` traces—display both facts clearly.

### 14.2. No Data Differs from No Traffic

- **No Traffic:** pipeline is fresh and heartbeats/canaries pass, with zero business requests.
- **No Data:** expected signal has no samples in the backend.
- **Stale Data:** samples exist but are outdated.
- **Query Error:** backend failed to answer.
- **Not Expected:** signal inapplicable per profile/lifecycle.

Give these distinct icons, colors, labels, explanatory tooltips, and timestamps. Never use green for No Traffic, No Data, and FRESH alike.

## 15. Measuring Completeness and Source Reconciliation

Freshness asks whether data is recent; completeness asks whether all of it arrived. Pipelines can ingest steadily while dropping a partition or slice of events.

### 15.1. Completeness Techniques

| Method | When Useful | Limitations |
|---|---|---|
| Expected vs. received counts | Batch/event sources with reliable counts | Counts can shift or arrive late |
| Partition/offset reconciliation | Stream processing | Offset progress does not guarantee business completeness |
| Sequence gap detection | Events with monotonic/sequence IDs | Must handle resets and replays |
| Checksums/manifests | File/data pipelines | Does not validate semantic content |
| Heartbeat per source/partition | Detects silent sources | Heartbeats do not prove all business events arrived |
| Synthetic/canary | Checks end-to-end path | Covers canary path only |
| Business outcome reconciliation | Payments/orders/provisioning | Needs authoritative business source of truth |

### 15.2. Expected vs. Observed Partitions

Suppose a pipeline ingests 12 partitions; 11 advance normally while partition 7 stalls. Showing only the pipeline-wide latest timestamp lets 11 healthy partitions hide the stalled one.

Dashboards should display:
- Expected partition count.
- Observed active partition count.
- Oldest watermark/lag.
- Missing/stale partitions.
- Latest successful output timestamp.
- Owner and runbook link.

Never turn arbitrary keys/record IDs into unbounded metric labels. Finite managed partition IDs may fit as dimensions; customer IDs and event IDs never do.

### 15.3. Reconciliation Pseudocode

~~~text
for each active telemetry contract:
    expected = registry.expectedSignals(service, environment, now)
    observed = queryBackendFreshnessAndCoverage(expected)

    for each signal in expected:
        if signal.lifecycle == NOT_EXPECTED:
            publishState(signal, NOT_EXPECTED)
            continue

        if queryBackendUnavailable:
            publishState(signal, UNKNOWN)
            raiseFinding("OBSERVABILITY_QUERY_UNAVAILABLE")
            continue

        if observed.sampleAge > signal.maxAcceptableAge:
            publishState(signal, STALE)
            raiseFinding("TELEMETRY_STALE")

        if observed.missingPartitions > 0:
            publishState(signal, PARTIAL)
            raiseFinding("TELEMETRY_INCOMPLETE")

        if observed.deliveryLag > signal.warningDelay:
            publishState(signal, DELAYED)

        if observed.isFresh and observed.isComplete:
            publishState(signal, FRESH)

    resolveOwnerFromVerifiedCatalog()
    publishFreshnessStateToServiceCatalog()
~~~

This is pseudocode, not production code. Real implementations must define state precedence, watermarks, grace periods, and concurrent conditions—for example, both `STALE` and `PARTIAL` may need separate preserved findings.

## 16. SLOs for Freshness and Timeliness

A service can meet availability SLOs while missing data freshness targets. For data products, queue consumers, and scheduled workflows, **freshness SLIs** are primary objectives.

### 16.1. Freshness SLI

A simple definition:

\[
\text{Freshness age} = \text{now} - \text{latest valid event time}
\]

Defined as:

\[
\text{Freshness SLI} =
\frac{\text{Windows where age} \leq \text{threshold}}
{\text{Total expected windows}}
\]

Example target: 99% of 5-minute windows in a production event pipeline maintain watermark lag under 2 minutes. The denominator counts only **expected active windows**, excluding decommissioned periods or unscheduled batch hours.

### 16.2. Deadline Timeliness

For batch jobs, a clearer SLI is:

\[
\text{On-time completion ratio} =
\frac{\text{Runs completed before deadline}}
{\text{Eligible scheduled runs}}
\]

Specify rules explicitly:
- Do canceled runs enter the denominator?
- Are owner-suspended schedules excluded?
- Do retried runs count once or multiple times?
- Does a job exiting 0 with corrupt output count as good?
- Are deadline changes versioned?

### 16.3. Freshness SLO Alerts

Do not page on a few seconds of delay if grace periods exist. Alerts should evaluate:
- Age/watermark vs. threshold.
- Number of affected partitions/regions.
- Remaining buffer before business deadline.
- Completeness and output freshness.
- Available fallback or synthetic evidence.
- Service tier and current owner/on-call.

## 17. Common Causes of Delayed/Missing Data and Diagnosis

| Symptom | Likely Cause | Evidence to Inspect |
|---|---|---|
| App metrics stale, logs fresh | Metrics scrape/export failure | Scrape targets, SDK metrics exporter |
| Logs stale, traces fresh | Node log agent or stdout tailer broken | Agent offsets, file permissions |
| All signals stale | Collector/gateway/network/backend outage | Independent canary, queues, exporter errors |
| Event time fresh, ingest delayed | Buffering/retries/backpressure | Per-hop event-to-ingest lag |
| Ingest fresh, queries stale | Index refresh/query layer backlog | Ingest vs. searchable timestamps |
| One region missing | Network/cluster/replica/routing fault | Region-specific heartbeats/probes |
| One partition stale | Consumer/broker partition stuck | Per-partition watermarks/offsets |
| Low-traffic service | Zero business events | Heartbeats and synthetic checks |
| Batch missing past deadline | Scheduler/job failure | Run history, expected schedule |
| Future timestamps | Clock skew or producer bug | Node clock offsets, raw vs. observed times |
| Duplicated data | Retries/replays/at-least-once delivery | Event IDs, dedup counters |
| Stale only for lower-role viewers | Permissions/filters/caching issue | Query scope and authz status |
| Alert evaluator not updating | Rule engine backlog/failure | Last evaluation timestamp, scheduler health |
| Preview flagged missing | Contract ignores TTL/lifecycle | Catalog lifecycle and expected registry |

### 17.1. Ordered Triage Workflow

1. **Verify scope:** service ID, tenant, environment, workload, profile, and lifecycle state.
2. **Check expected signal:** is the signal expected right now?
3. **Inspect last event/observed/ingest/query timestamps:** did data stall at source or downstream?
4. **Check independent heartbeats/canaries:** is the pipeline alive?
5. **Inspect queues, retries, drops, and exporter errors:** locate backpressure.
6. **Check clock skew and late arrivals:** are event timestamps trustworthy?
7. **Check coverage:** which regions/partitions/replicas are missing?
8. **Verify user-facing impact:** synthetics, SLIs, business outcomes.
9. **Route to rightful owner:** service team, collector, backend, source platform, or data pipeline.
10. **Mark recovered only after a verification window:** never flip green on a single sample.

## 18. Alert Context and Runbooks for Stale Data

A good alert carries both **data freshness status** and **service impact status**. Example:

~~~yaml
# Illustrative alert payload.
alert:
  ruleId: telemetry.signal.stale.v2
  state: FIRING
  serviceId: svc_billing_01
  environment: production
  signal: application-logs
  freshness:
    state: STALE
    lastEventTime: "2026-12-01T09:02:00Z"
    lastObservedTime: "2026-12-01T09:02:03Z"
    lastIngestTime: "2026-12-01T09:02:10Z"
    ageSeconds: 420
    allowedAgeSeconds: 120
  pipeline:
    lastSuccessfulExport: "2026-12-01T09:02:08Z"
    queueOldestAgeSeconds: 390
    droppedRecords: 0
  serviceImpact:
    syntheticState: PASS
    userFacingSloState: FRESH
  ownerResolution: platform-observability-oncall
  runbookRef: runbook://otel/stale-signal/v2
~~~

Payload is illustrative. `droppedRecords=0` does not guarantee zero loss if counters stopped updating or the pipeline halted; monitor the freshness of pipeline self-telemetry too.

### 18.1. Decision Tree

~~~mermaid
flowchart TD
    A["Signal stale/missing"] --> B{"Signal expected now?"}
    B -->|No| C["NOT_EXPECTED; no incident"]
    B -->|Yes| D{"Query backend available?"}
    D -->|No| E["UNKNOWN; alert backend/query owner"]
    D -->|Yes| F{"Independent canary fresh?"}
    F -->|No| G["Investigate collector/gateway/backend"]
    F -->|Yes| H{"Source heartbeat fresh?"}
    H -->|No| I["Investigate app/agent/runtime source"]
    H -->|Yes| J{"Business activity expected?"}
    J -->|No| K["No traffic; retain pipeline healthy state"]
    J -->|Yes| L["Check event lag, partitions, sampling, mapping"]
    G --> M["Verify service impact with synthetic/SLI"]
    I --> M
    L --> M
    M --> N["Assign owner; recover only after fresh window"]
~~~

### 18.2. Runbook Contents

- Signal ID, contract version, and expected cadence.
- Service/catalog ID, tenant, environment, and workload.
- Last event/observed/ingest/index timestamps.
- Query/Collector/agent health and canary results.
- Expected vs. observed coverage/partition counts.
- Clock skew, late-arrival allowances, and watermarks.
- User-facing SLI/synthetic status.
- Safe diagnostics and required permissions.
- Escalation via owner resolver.
- Recovery criteria and verification windows.

Never suggest restarting a service just because telemetry went stale. If the bottleneck sits in backend indexing, restarting the app can discard buffered telemetry and add load.

## 19. Embedding Freshness into Golden Paths and the Service Catalog

Developers should never have to guess why a dashboard is blank. When creating a service from a template, the IDP can register telemetry expectations automatically and expose live statuses.

### 19.1. Workflow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP Portal/API
    participant Catalog as Service Catalog
    participant Deploy as Deployment Pipeline
    participant Obs as Observability Platform
    participant Reconcile as Freshness Reconciler

    Dev->>IDP: Create service from golden path
    IDP->>Catalog: Register identity, owner, profile, environment
    IDP->>Obs: Register expected signals and cadence
    Deploy->>Obs: Emit telemetry and deployment markers
    Obs-->>Reconcile: Observed event/ingest timestamps
    Reconcile->>Catalog: Publish freshness/coverage state
    Catalog-->>Dev: Dashboard with freshness and missing-data explanation
~~~

### 19.2. Catalog Page Status View

A service page might show:

| Field | Example |
|---|---|
| Service | `billing-api` |
| Environment | `production` |
| Profile | `http-service-v2` |
| Metrics | FRESH — sample 15 seconds ago |
| Logs | DELAYED — ingest lag 45 seconds |
| Traces | STALE — last searchable span 7 minutes ago |
| Synthetic | PASS — probe 30 seconds ago |
| Coverage | 2/2 regions; 1/1 workload |
| Owner | Payments Team |
| Runbook | Stale telemetry / collector pipeline |

Status is **per signal**. Never collapse into one “Healthy” badge when traces are stale even if metrics are fresh; clearly surface degraded diagnostic visibility.

### 19.3. Lifecycle and Exceptions

- Preview created: register expectations post-deploy/smoke test.
- Scale-to-zero: adjust heartbeat expectations to desired replicas.
- Off-schedule batch: `NOT_EXPECTED`.
- Decommissioned: stop expectations after effective timestamp.
- Rollouts: allow grace periods for agents/Collectors to start.
- Maintenance: scoped exceptions with owner, reason, expiry—never silence indefinitely.
- Ownership transfer: update routing while preserving contract history.

## 20. Reliability of the Freshness Evaluator

If an evaluator computes freshness states, the evaluator itself must be observed.

### 20.1. Monitoring the Evaluator

- Last successful evaluation timestamp.
- Expected contract count vs. evaluated count.
- Evaluation lag/queue depth.
- Query errors/timeouts.
- Registry sync age/version.
- Counts of UNKNOWN/STALE/MISSING states.
- State transition errors and stale caches.
- Notification delivery/alert rule evaluation health.

If the evaluator stops running, old states can linger. Dashboards must display **state calculated at** and evaluation age rather than treating stale evaluations as current.

### 20.2. Fail-Safe Semantics

- Never treat a stale cached state as healthy.
- If the registry lags, newly created or recently decommissioned resources should show UNKNOWN.
- If the query backend is unavailable, never claim sources are missing.
- If the PDP is down, never loosen permissions just to fetch data.
- If canaries fail, flag the pipeline suspect while tracking service behavior separately.
- If state computation lags, display last evaluation age.

**UNKNOWN is a valid answer** when evidence is insufficient. The goal is honesty about certainty, not forcing every indicator into red or green.

## 21. Testing Freshness, Missing Data, and Recovery

Testing alert rules solely with populated metrics is insufficient. Test **zero, absent, stale, late, partial, query error, and not expected** scenarios.

| Scenario | Expected Outcome | Verification |
|---|---|---|
| Fresh heartbeat | FRESH | Event timestamp and ingest age |
| Stale heartbeat payload inside fresh scrape | STALE source, fresh scrape | Compare metric value vs. sample timestamp |
| Metric value 0 with fresh sample | Fresh zero | Never flag missing |
| Zero business traffic, fresh heartbeat | No Traffic, telemetry healthy | Separate business signal/pipeline |
| Active service heartbeat disappears | MISSING past grace | Expected registry |
| Preview expires past TTL | NOT_EXPECTED | Catalog lifecycle |
| Batch prior to deadline | NOT_EXPECTED/WAITING | Schedule registry |
| Batch past deadline with no completion | MISSING/LATE | Scheduler/run metadata |
| Collector queue backs up | DELAYED | Oldest queue age |
| Collector export fails | Pipeline degraded | Export errors/canary |
| Backend ingest fresh, indexing slow | Query availability delayed | Ingest vs. searchable timestamps |
| Query backend times out | UNKNOWN | Query health |
| Event arrives late within allowed lateness | PARTIAL/PROVISIONAL | Watermark |
| Event arrives past final window | Late event finding | Late-arrival policy |
| One partition stalls | PARTIAL | Per-partition watermark |
| Future clock skew | Timestamp anomaly | Clock offset validation |
| Past clock skew | Source age warns accurately | Observed/ingest comparison |
| Duplicate/replay events | Dedup/reconciliation | Event IDs/sequences |
| Synthetic fails, app metrics absent | External check failure + telemetry context | Independent probe |
| Synthetic passes while logs stale | Two separate states | Dashboard consistency |
| Alert evaluator halts | Evaluator stale/UNKNOWN | Last evaluation timestamp |
| Registry sync lags | UNKNOWN/registry degraded | Version and sync age |
| Samples return post-outage | RECOVERING then FRESH | Verification window |
| Fresh samples from one region only | PARTIAL | Coverage state |
| Alert auto-resolves on vanished series | Test must fail | Missing-data semantics |
| Role lacks query access | Authorization error, not MISSING | PEP/PDP status |
| Cache serves stale state | State age shown or cache invalidated | Cache freshness |
| Rollup incorporates late data | Provisional/final updated properly | Watermarks and recalculation |

### 21.1. Minimal E2E Fault-Injection Suite

1. Block OTLP export in staging; verify queues/lag/drops and platform alerts.
2. Stop target scraping while keeping workload alive; verify `up=0` or missing target.
3. Emit stale heartbeat payloads inside fresh scrapes.
4. Emit fresh heartbeats with zero business traffic; verify No Traffic instead of No Data.
5. Inject future and past timestamps; test skew guards.
6. Delay queued events controllably; test watermarks/allowed lateness.
7. Stall one partition; verify PARTIAL and right ownership.
8. Slow backend indexing while ingest succeeds; verify ingest vs. query freshness.
9. Disable alert evaluator; verify last-evaluation age alerts.
10. Expire a preview past TTL; verify expected signal transitions to NOT_EXPECTED.
11. Run batch before and after deadline; verify schedule-aware missing states.
12. Restore pipeline with a single sample; verify RECOVERING rather than instant FRESH.
13. Trigger query permission denial; verify UNKNOWN/ACCESS_DENIED rather than MISSING.
14. Run independent canary during primary backend outage; verify failure-domain separation.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Displaying missing samples as 0 | Dashboards fake healthy states | Separate zero/empty/stale |
| One TTL across all signals | False positives on batch, false negatives on APIs | Workload-specific contracts |
| Checking only event timestamps | Confuses clock skew with pipeline lag | Track event/observed/ingest/query times |
| Equating fresh scrapes with fresh payloads | Repeats stale heartbeat values | Check both sample and payload timestamps |
| Using business counters as pipeline heartbeats | Low traffic triggers telemetry alerts | Independent heartbeats |
| Using absent traces to call services down | Sampling triggers false positives | Pipeline health and synthetics |
| Running `absent` queries without expected inventory | Alerts on decommissioned services | Registry/lifecycle tracking |
| Checking only cluster-wide latest timestamps | Hides stalled partitions/regions | Per-partition/per-region coverage |
| Equating ingest success with queryability | Blind to index lag | Searchable timestamps/canary queries |
| Resolving alerts when metrics vanish | Hides pipeline outages | Explicit missing-data states |
| Coercing empty vectors to zero | Turns No Data into healthy | Explicit meaningful state series |
| Ignoring clock skew | Corrupts freshness/retention | Time sync and skew monitoring |
| Dropping or double-counting late events | Broken completeness | Watermarks/allowed lateness |
| Paging on unscheduled batch heartbeats | Alert noise | Schedule-aware expectations |
| Alerting on expired previews | Noise and owner confusion | Lifecycle-aware registries |
| Not monitoring the state evaluator | Dashboards freeze on stale states | Track last evaluation age |
| Caching stale green states | Users trust outdated status | Auth/freshness-aware caches |
| Flipping green on one returning sample | Premature recovery while backlogs drain | RECOVERING and verification windows |
| Testing only happy paths | Misses zero/absent/stale failures | Fault-injection matrix |
| Omitting timestamps on dashboards | Users cannot tell data age | Dedicated freshness/coverage panels |

## 23. Freshness Contract Release Checklist

Before shipping a new telemetry profile or golden path, confirm:

1. **Expected signals:** which signals are mandatory for this workload and environment?
2. **Cadence:** are intervals, max delays, grace periods, and deadlines published?
3. **Identity:** are service/tenant/env/component/region/partition mappings trustworthy?
4. **Timestamps:** are event, observed, ingest, index/query, and evaluator times separated?
5. **Clocks:** are time synchronization and clock-skew monitoring active?
6. **Pipeline:** do SDKs, Collectors, queues, gateways, processors, backends, and indices emit freshness metrics?
7. **Independent evidence:** do heartbeats, canaries, synthetics, and backend query checks span independent failure domains?
8. **States:** are zero, no traffic, delayed, stale, missing, partial, unknown, not expected, and recovering distinct?
9. **Lifecycle:** are scale-to-zero, preview TTLs, decommissions, maintenance, and batch schedules handled?
10. **Stream semantics:** are watermarks, allowed lateness, duplicate/replay handling, and finality defined?
11. **Dashboards:** does each signal show last timestamp, age, coverage, and clear explanations?
12. **Alerts:** are severity, ownership, grace, hysteresis, missing-data behavior, and recovery windows defined?
13. **SLOs:** do freshness/timeliness/completeness have proper targets and denominators?
14. **Access:** are query denials separated from missing data, with tenant scope enforced?
15. **Reconciliation:** is expected registry reconciled against observed runtime and telemetry?
16. **Evaluator health:** are last evaluation, registry sync, and query availability monitored?
17. **Cost:** do heartbeats/canaries/series avoid unbounded cardinality or ingest?
18. **Tests:** does fault injection cover zero, absent, stale, late, partial, query errors, and recovery?

### Hands-On Exercise: Investigating a Green Dashboard Whose Data Stopped Updating

The IDP runs production **billing-api**, **invoice-worker** on a 02:00 UTC batch schedule, and 48-hour TTL preview environments. At 09:15, the `billing-api` dashboard still shows 0 error rate, yet logs and metrics stopped updating at 09:02. Synthetic probes still PASS; Collector queue oldest age is climbing. `invoice-worker` has no samples this morning, while a preview decommissioned yesterday is still firing heartbeat alerts.

Address:

**A — Billing API:** explain why zero errors does not prove health; separate event, scrape, ingest, and query times. Propose distinct states for metrics, logs, traces, and synthetics.

**B — Collector:** design DELAYED/STALE/MISSING alerts from queue age, last export, and canaries; clarify ownership between Platform Observability and the service team.

**C — Batch worker:** define expected schedule, deadline, grace period, and run-complete signals. Explain when status is `NOT_EXPECTED` versus `MISSING`.

**D — Preview:** update the expected registry on TTL/decommission so stale alerts resolve cleanly without touching production services.

**E — Recovery:** once the Collector recovers, backlogged data streams in over 3 minutes. Design `RECOVERING`, late-arrival handling, and transition criteria back to `FRESH`.

**F — Dashboard:** design a status panel showing `FRESHNESS`, `COVERAGE`, `LAST EVENT`, `LAST INGEST`, `LAST EVALUATION`, `USER IMPACT`, and `OWNER`.

**G — Validation:** write at least ten E2E tests covering zero vs. absent, scrape failure, late events, clock skew, missing partitions, query timeouts, evaluator outages, preview expiry, batch deadlines, and recovery.

Deliverables should include telemetry contract YAML, state machines, PromQL examples for heartbeats/absence/ingest lag, a stale-signal decision tree, a routing matrix, and a test matrix. Success means developers **cannot mistake stale data for a healthy service**, and immediately know whether to fix the service, telemetry pipeline, or workload schedule.

**Detecting delayed or missing data is prerequisite to making any dashboard or SLO meaningful.** When an IDP publishes workload expectations, tracks event/observed/ingest/query timestamps separately, reconciles completeness, runs independent heartbeats and canaries, and surfaces `FRESH/DELAYED/STALE/MISSING/UNKNOWN/NOT_EXPECTED` accurately, it stops painting systems green simply because fresh data stopped arriving. Developers can judge certainty accurately, locate the right owner, and restore telemetry or services using real evidence.
