# Handling Duplicate Data and Inconsistent Signals

An alerting system is only trustworthy when incoming data accurately reflects what is happening to the service. An event recorded multiple times can artificially inflate error rates or traffic volume. Two sources describing the same service with different units, labels, or status conventions can cause queries to miss incidents or fire false alerts. Operational alerting strategies must therefore control data quality before using telemetry to compute SLIs, track SLOs, and page on-call responders.

In `DEVOPS_ALERTING_STRATEGY`, handling duplicate data and inconsistent signals is part of building actionable alerts. The goal is not deleting every identical-looking record, but determining which records represent the same logical event, standardizing signal semantics, and detecting when data is too unreliable to support conclusions.

## 1. Identifying Data Quality Issues

Before writing alert rules, evaluate at least four properties of observability data:

| Property | Question to Answer | Failure Example |
|---|---|---|
| Uniqueness | Is a single logical event recorded more than once? | A transaction is resent three times after producer timeouts |
| Consistency | Do sources share the same definitions, units, and identities? | One exporter records latency in milliseconds while another uses seconds under the same metric name |
| Completeness | Are required sources, fields, or samples missing? | One deployment region stops sending metrics while dashboards still display another region's data |
| Timeliness | Does data arrive early enough for alerts to remain useful? | An event occurs at 10:00 but reaches the monitoring backend at 10:12 |

In addition, check **validity**: whether data types, value ranges, timestamp formats, and required fields obey the data contract. A value like `latency = -4` or a status outside the defined enum should never be silently fed into SLI calculations.

These defects directly impact alerting:

- Duplicate records inflate request, error, or transaction counts, skewing ratios and error budget calculations.
- Missing or late records leave gaps in charts, making a service appear quiet or healthy.
- Inconsistent labels split one service across multiple time-series groups, causing incomplete aggregations or misrouted ownership.
- Conflicting sources leave on-call engineers unsure which signal to trust.
- Corrupted data causes alerts to flap continuously, generating noise and eroding trust in the system.

## 2. Why Does Duplicate Data Occur?

Duplicates usually arise from how distributed components communicate and recover from errors:

1. **Timeout retries:** a producer receives no acknowledgment and resends the same event even though the first attempt succeeded.
2. **At-least-once delivery:** message brokers or consumers redeliver messages when offsets are not committed in time.
3. **Multi-layer retries:** applications, SDKs, gateways, and collectors each retry independently, emitting multiple records for one logical operation.
4. **Multi-replica collection:** multiple scrapers or collectors pull from the same source. In HA monitoring setups, data from redundant replicas must be identified and handled via proper deduplication.
5. **Data replay:** backfills or log replays during pipeline recovery can re-inject historical events into the processing stream.

Not every pair of records with identical values is a duplicate. Two users can execute valid transactions for the same amount within the same second. Two CPU readings can both be 70% on two different hosts. Therefore, never discard records solely because payloads or measured values match.

### Choosing an Event Identity Key

Prefer a stable identifier generated at the source, such as `event_id`, `request_id`, or an idempotency key. This key must stay constant across retries of the same logical operation. When no dedicated ID exists, construct a composite key from stable business fields—such as `service + transaction_id + event_type`. Use timestamps and measured values as keys only when the data contract guarantees they uniquely identify one measurement.

An observability record might carry these fields:

```json
{
  "event_id": "evt-8f31",
  "service": "checkout",
  "environment": "production",
  "event_type": "payment_failed",
  "event_time": "2026-12-01T09:58:12Z",
  "ingested_at": "2026-12-01T09:58:13Z",
  "source": "checkout-api",
  "schema_version": 2
}
```

`event_time` records when the event occurred; `ingested_at` records when the pipeline accepted it. Both timestamps help separate late events from new ones. `schema_version` tracks format evolution over time.

### Controlled Deduplication

A safe deduplication workflow typically follows these steps:

1. Define event scope and a stable identity key.
2. Check whether the event has already been processed in an idempotency store or deduplication state.
3. If already processed, increment duplicate counters and skip repeating business side effects.
4. If new, process the event and persist the key within the strongest consistency boundary the system supports.
5. Set key retention windows aligned with retry periods, replay windows, and business requirements.

For instance, when a consumer sees an existing `event_id`, it can suppress duplicate side effects while incrementing `telemetry_duplicate_events_total`. Incrementing the metric exposes pipeline health without distorting business counts.

Choose deduplication retention pragmatically. Too short a window lets a late replay get counted twice. Too long a window with an insufficiently scoped key can reject legitimate events or exhaust memory. For mutable events, distinguish verbatim redeliveries from valid updates using `event_id` paired with `event_version` or domain conflict rules.

## 3. Detecting and Handling Duplicate Data

For event data in an analytics store, start by querying for repeated `event_id` values. The following SQL example uses PostgreSQL-compatible syntax; adjust table and column names to your environment:

```sql
SELECT
    event_id,
    COUNT(*) AS copies,
    MIN(ingested_at) AS first_seen,
    MAX(ingested_at) AS last_seen
FROM telemetry_events
WHERE ingested_at >= NOW() - INTERVAL '1 hour'
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

Once duplicates appear, check whether copies share identical payloads. Multiple distinct `payload_hash` values under one `event_id` can signal data conflicts or unmodeled state updates:

```sql
SELECT
    event_id,
    COUNT(*) AS copies,
    COUNT(DISTINCT payload_hash) AS distinct_payloads
FROM telemetry_events
GROUP BY event_id
HAVING COUNT(DISTINCT payload_hash) > 1;
```

Only after confirming business semantics should you select a canonical record. If the contract treats retries as immutable copies, you can keep the earliest ingestion or the record with the cleanest metadata—for example, selecting the first seen row:

```sql
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingested_at ASC
        ) AS row_number
    FROM telemetry_events
)
SELECT *
FROM ranked
WHERE row_number = 1;
```

This query illustrates picking one row per `event_id`; it is not universally right for every pipeline. If newer records contain valid state updates, keeping the first record drops information. When two records carry conflicting payloads, route them to an audit or quarantine workflow rather than silently deleting one.

For metrics, distinguish duplicate observations of one measurement from independent time series. Prometheus series identity is defined by metric name plus label set. Two series with the same name but different `instance`, `replica`, or `region` labels may be distinct valid sources. In HA deployments, configure backend deduplication with the proper replica label. Never strip labels arbitrarily—doing so can merge genuinely distinct hosts or regions. Also avoid using Alertmanager grouping as a substitute for data deduplication: grouping only bundles notifications, it never fixes corrupted input numbers.

## 4. Identifying Inconsistent Signals

Inconsistent signals happen when records describing the same entity differ in meaning or representation. Common causes include:

- **Different units:** source A reports latency in seconds while source B reports milliseconds.
- **Different label names or values:** `prod`, `production`, and `prd` all denote production; `checkout-api` and `checkout` denote the same service.
- **Different definitions:** one source computes error rate over all requests while another counts only completed requests.
- **Different status domains:** one system emits `healthy/unhealthy` while another emits `1/0` or `UP/DOWN`.
- **Timing discrepancies:** skewed host clocks, unclear timezones, or out-of-order arrivals.
- **Different aggregation scopes:** one metric is emitted per pod while another is pre-aggregated per service.
- **One-sided data loss:** one source stops emitting while another keeps updating.

For example, if a dashboard filters by `environment="production"` while part of a fleet emits `prod`, aggregations silently drop traffic. If two metrics share a name but differ in units, direct comparisons can be off by a factor of 1,000.

### Standardizing Data Contracts

Establish a single data contract for alerting signals. The contract should define:

- Canonical identities for `service`, `environment`, `region`, `team`, and routing labels.
- Metric names, types (counter, gauge, histogram), units, and field semantics.
- Valid value domains, status encodings, and unknown-value conventions.
- Timestamp formats, timezones, event time, and ingestion time rules.
- Required fields, schema versions, and backward-compatibility change processes.
- Aggregation scopes: per instance, pod, endpoint, service, or system-wide.

Normalize data at the ingestion edge or in a transformation layer where origin and version metadata can be recorded. Avoid rewriting labels in ways that erase source identity. Retain metadata like `source` or `collector` to debug signal disagreements, stripping technical labels in aggregate queries only when their behavior is fully understood.

### Checking for Conflicting Signals

Suppose a system exposes a standardized gauge `service_health_status` where `1` is healthy and `0` is unhealthy, aggregated per `service`, `environment`, and `source`. `synthetic` comes from external probes while `application` comes from the service itself. You can detect when both sources exist yet disagree:

```promql
abs(
  service_health_status{source="synthetic"}
  - on (service, environment)
  service_health_status{source="application"}
) > 0
```

Example alert rule:

```yaml
groups:
  - name: telemetry-data-quality
    rules:
      - alert: ServiceHealthSignalsDisagree
        expr: |
          abs(
            service_health_status{source="synthetic"}
            - on (service, environment)
            service_health_status{source="application"}
          ) > 0
        for: 5m
        labels:
          alert_class: data_quality
          severity: warning
          team: observability
        annotations:
          summary: "Service health signals are inconsistent"
          description: "Compare synthetic and application health signals for the same service/environment."
          runbook: "/runbooks/observability/health-signal-disagreement"
```

This rule works only when both sources share value conventions and normalized labels. Vector subtraction requires matching series pairs on `service` and `environment`; if one source disappears, the expression will not report disagreement. Pair it with dedicated freshness or missing-series checks to catch silent sources. When each source emits multiple per-pod series, aggregate them under a clear policy before comparing—never blindly apply `max` or `avg`, which can mask failing instances.

## 5. Tracking Data Quality as an Operational Signal

Pipelines should expose dedicated metrics telling operators whether telemetry is trustworthy. An illustrative metric set includes:

| Metric | Meaning |
|---|---|
| `telemetry_events_received_total` | Total events ingested by the pipeline |
| `telemetry_duplicate_events_total` | Events identified as duplicates |
| `telemetry_invalid_events_total` | Events failing schema or value-domain checks |
| `telemetry_events_quarantined_total` | Events isolated for inspection |
| `telemetry_source_lag_seconds` | Delay from event occurrence to ingestion |
| `telemetry_source_last_seen_timestamp_seconds` | Timestamp when a source was last observed emitting |

Include just enough labels to identify the source or pipeline—such as `service`, `environment`, and `source`. Keep `event_id`, `request_id`, and user IDs out of Prometheus labels to prevent runaway cardinality.

For instance, if `telemetry_duplicate_events_total` counts dropped duplicates and `telemetry_events_received_total` counts total received events, the five-minute duplicate ratio can be estimated as:

```promql
sum(rate(telemetry_duplicate_events_total[5m]))
/
clamp_min(sum(rate(telemetry_events_received_total[5m])), 1)
```

You can alert when this ratio remains elevated over a sustained window:

```yaml
groups:
  - name: telemetry-data-quality
    rules:
      - alert: TelemetryDuplicateRateHigh
        expr: |
          (
            sum(rate(telemetry_duplicate_events_total[5m]))
            /
            clamp_min(sum(rate(telemetry_events_received_total[5m])), 1)
          ) > 0.01
        for: 10m
        labels:
          alert_class: data_quality
          severity: warning
          team: observability
        annotations:
          summary: "High rate of duplicate telemetry events"
          description: "More than 1% of ingested events were identified as duplicates over 10 minutes."
          runbook: "/runbooks/observability/duplicate-telemetry"
```

The 1% threshold and 10-minute duration are examples only. Measure per-source baselines and verify counter increment points before applying thresholds. If `received` already excludes duplicates before incrementing, change the denominator to raw input events so the ratio remains meaningful. During zero-traffic periods, `clamp_min` prevents division by zero, though it does not replace dedicated silent-source alerts.

Complement duplicate checks with freshness, completeness, and validity checks—alerting if `telemetry_source_lag_seconds` stays above bounds, or comparing current time against `telemetry_source_last_seen_timestamp_seconds` to catch silent sources. Base thresholds on each source's emission cadence, network delay, and normal processing latency.

## 6. Separating Data Errors from Service Incidents

When input telemetry is flawed, responders may receive alerts disguised as service outages. Clearly distinguish two situations:

- **Actual service degradation:** SLIs or independent checks confirm users are impacted.
- **Unreliable monitoring signals:** duplicate, missing, stale, or conflicting data prevents concluding true service state.

Never default missing data to healthy values. When metrics disappear, the honest result is "unknown" rather than `0` or `1`. Similarly, do not treat disagreement between two sources as automatic proof of a broken service; emit a data-quality alert, inspect sources, and use independent signals to verify user impact.

Route data-quality alerts to the pipeline, collector, or observability platform owner, while keeping user-impact alerts routed to the service owner. When both relate to one incident, group by `service`, `environment`, and incident type so responders see full context. Apply inhibition only when dependency relationships are unambiguous; never let a data-quality alert be suppressed by a service alert—or vice versa—when both require separate action.

Runbooks for data-quality alerts should guide engineers through checking producers, collectors, queues, retries, schema versions, timestamps, and pre/post-deduplication counts. Once fixed, confirm steady incoming telemetry and decide whether affected windows require replay, backfill, or SLI recalculation.

## 7. Investigation and Remediation Workflow

When duplicates or conflicting signals appear, follow a verifiable sequence:

1. **Scope:** identify affected services, environments, sources, metrics, or event types, plus start time.
2. **Inspect raw records:** examine `event_id`, payload hashes, event times, ingestion times, schema versions, and collector metadata.
3. **Identify mechanism:** determine whether cause is retries, replays, consumer redelivery, multi-scraper duplication, schema drift, unit mismatch, or clock skew.
4. **Quantify impact:** measure duplicate volume, invalid record rates, lag, and windows where SLIs/SLOs may be skewed.
5. **Fix at the right layer:** fix consumer idempotency, configure replica deduplication, standardize schemas, or repair the producer. Avoid workarounds like dropping labels or filtering out matching values blindly.
6. **Recover metrics:** decide whether to replay, backfill, or recompute SLO reports, recording audit trails to explain any deltas.
7. **Verify:** watch data-quality metrics, rerun queries, and confirm false alerts stop firing.

If flawed data impacted SLO reports or incident decisions, document the affected window and uncertainty level. Never silently rewrite historical metrics without an audit trail, or stakeholders will not understand why before-and-after numbers differ.

## 8. Testing Before Production

Data-quality testing should verify both normal flows and deliberate fault injections:

- Replay the same `event_id` multiple times and verify business effects apply only once.
- Send two valid events with identical payloads but distinct IDs and verify both are preserved.
- Send the same ID with different payloads and verify conflict detection or quarantine triggers.
- Replay an old batch and confirm deduplication respects the configured retention window.
- Send out-of-order and late events to verify event-time and ingestion-time handling.
- Emit metrics with the same meaning under differing units, labels, or schema versions to confirm normalization.
- Stop a data source and confirm freshness/missing-source alerts fire.
- Force two sources to report conflicting states and verify disagreement alerts route to the right owner.
- Test zero-traffic periods to verify ratio rules neither fire false alerts nor ignore dead pipelines.

Test the notification pipeline as well: trigger conditions, routing labels, grouping, inhibition, receivers, and runbook links. A query that spots the fault yet fails to reach the right team still falls short operationally.

## 9. Data-Quality Alert Design Checklist

For every critical data source, verify:

- Is an event key or duplicate-identification rule clearly defined?
- Can retries, replays, or at-least-once delivery cause duplicate side effects?
- Are verbatim copies distinguished from valid updated versions?
- Are units, label names, service identities, environments, timestamps, and schemas standardized?
- Are duplicate rates, invalid records, lag, completeness, and silent sources monitored?
- When data is unreliable, how does the system represent an unknown state?
- Do data-quality alerts have clear owners, severities, runbooks, and routing paths?
- Have retries, duplicates, conflicts, late arrivals, and source outages been tested?

Duplicate data and inconsistent signals can distort both incident detection and response decisions. When event identities are well defined, telemetry conforms to contracts, and pipeline quality is monitored operationally, SLI/SLO alerts represent services far more reliably and give responders sounder evidence to act on.
