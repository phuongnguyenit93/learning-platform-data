# Distinguishing Service Incidents from Data Collection Incidents

A dashboard showing no new requests can lead an on-call team to assume the service is down. Yet at least two distinct possibilities exist: either the application genuinely is not receiving or processing requests, or the telemetry collection pipeline broke while the application continues serving normally. Both can also occur at the same time. Failing to tell these scenarios apart leads operations teams to page the wrong team, miss real outages, or make decisions from incomplete data.

Actionable operational alerting must monitor both **service health** and **observability data-pipeline health**. Metrics, logs, traces, and events are simply evidence of system activity; they are generated, transported, processed, and stored by components that can themselves fail. When the source of evidence breaks, service state may become *unknown*. Absence of data proves neither that a service is down nor that it is healthy.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish service incidents that degrade user-facing functionality from collection incidents that drop, delay, or distort observability data.
- Describe layers across metrics, logs, traces, and events collection pipelines and the faults occurring at each layer.
- Use independent signals to verify service state when primary telemetry is missing.
- Design freshness, completeness, volume, validity, uniqueness, and consistency checks for observability data.
- Route alerts to the right team, communicate evidence confidence clearly, and structure runbook investigations.

## 1. Two Types of Health to Monitor

### Service Health

Service health indicates whether users can use committed functionality at the expected quality. Typical questions include:

- Are requests reaching endpoints?
- Can users complete tasks such as logging in, searching, checking out, or booking?
- Do error rates, latency, and availability meet SLIs/SLOs?
- Is a critical dependency like a database, queue, or external provider degrading functionality?

Signals include application-level request outcomes, task success rates, external synthetic probes, load balancer responses, and technical metrics tied to live requests.

### Data Collection Health

Data collection health indicates whether the observability platform is receiving complete, timely, and properly formatted evidence. Questions include:

- Are targets discovered and scraped successfully?
- Are exporters, agents, or OpenTelemetry Collectors running?
- Are metrics, logs, and traces being dropped, delayed, duplicated, or filtered out?
- Are transport queues congested or exceeding limits?
- Do incoming records match required schemas, timestamps, labels, and scope?

A stopped collector can leave dashboards empty while the app still serves requests. Conversely, collectors can run fine while the app fails every request. Both health dimensions require dedicated signals and alert rules.

## 2. Understanding the Telemetry Path

A typical collection pipeline involves the following steps:

```text
Application / Infrastructure
       |
       v
Instrumentation / Exporter / Agent
       |
       v
Collection (scrape or push ingestion)
       |
       v
Collector / Gateway / Message Queue
       |
       v
Processing, Filtering, Normalization, Labeling
       |
       v
Transport to Storage Backend
       |
       v
Query / Dashboard / Alert Evaluation
       |
       v
Notification to On-Call Team
```

Each layer has distinct failure modes:

| Layer | Potential Failures | Symptoms |
|---|---|---|
| Application/instrumentation | Stops emitting metrics, logs, or traces; renames metrics; alters schemas | Group of signals or critical labels missing |
| Exporter/agent | Process crash, resource exhaustion, unreachable metrics endpoint | Target scrapes fail or targets vanish from discovery |
| Scrape/receiver | Timeouts, auth errors, misconfiguration, receiver not listening | Data never enters the collector |
| Collector/gateway | Full queues, backpressure, processor errors, memory limits exceeded | Data delayed, dropped, or stuck retrying |
| Network/transport | DNS, TLS, connectivity, or rate-limit issues | Send failures, rising retries, and lag |
| Storage backend | Write failures, disk full, ingestion rejections | Data fails to appear or queries fail to read |
| Query/dashboard/rule | Wrong selectors, changed labels, query errors, skipped evaluations | Dashboards or alerts fail to reflect stored data |
| Notification | Receiver outage, misrouting, broken webhook/integration | Alerts fire but on-call team never receives them |

Simply checking "does the dashboard have data?" cannot pinpoint where the fault lies. You must determine which stage stopped passing data and what independent evidence exists for the service itself.

## 3. Incident Differentiation Matrix

Cross-check service evidence against data-collection evidence rather than relying on a single chart.

| Service Evidence | Collection Evidence | Initial Assessment | Action |
|---|---|---|---|
| Synthetic probes and live requests fail | Collectors and backends receive telemetry normally | Likely a service incident | Page service owner; use telemetry to investigate |
| Synthetic probes and live requests succeed | Scrape/ingestion fails or data is stale | Data collection incident | Route to observability/data-pipeline team; flag degraded dashboard confidence |
| Probes fail and telemetry is missing or delayed | Collection path shows errors | Possible dual outage or shared root cause | Track signals independently; notify both teams if user impact evidence exists |
| No independent probes; service metrics vanish | Collector/backend status unclear | Service state unknown | Investigate data path and run independent checks before declaring service down |

This matrix is a starting point. Independent probes can also fail due to probe-side networking, DNS, certificates, or vantage point issues. Cross-check multiple vantage points and evidence sources when impact is high.

## 4. Do Not Equate Absent Data with a Down Service

When metrics vanish, evaluate multiple hypotheses:

1. The application stopped or ceased generating data.
2. The exporter or agent cannot read metrics from the application.
3. Targets dropped from service discovery or changed labels so queries no longer match.
4. Collectors failed to receive or forward data.
5. Backends failed to store data or queries returned no results.
6. The metric only initializes on events, and zero events legitimately occurred during the window.

That last hypothesis is critical. A counter created only after the first request will not exist while a service sits idle. You cannot treat its absence as proof the service is down without understanding metric initialization semantics. For critical metrics, pre-initialize time series at 0 where appropriate or emit dedicated heartbeat/target-health metrics.

In Prometheus, `up` reports whether the latest scrape of a target succeeded. `up == 0` shows scrape failure, not necessarily that the application stopped serving users: an exporter can break while the API keeps serving traffic. Conversely, if a target vanishes from service discovery, no `up` series remains to inspect. Check expected target lists and apply absence checks tailored to your deployment model.

Operational principle: whenever primary measurement sources turn untrustworthy, surface state as **telemetry unavailable / health unknown** until independent evidence arrives. Never auto-transition status to "service down" or "service healthy".

## 5. Observability Data Quality Dimensions

Data quality is more than binary presence or absence. A pipeline can keep delivering data that is wrong, partial, or too late.

### Freshness

Measures elapsed time from event occurrence or sample creation until data becomes queryable. Track latest sample age, ingestion lag, watermarks, or time since the last heartbeat.

Example: metrics scrape every 30 seconds, yet the backend only makes them visible 8 minutes later. Dashboards still show points, yet telemetry is too stale for incidents requiring few-minute response times.

### Completeness

Measures received data against expected scope. Compare expected vs. scraped targets, source vs. destination event counts, or processed vs. total expected partitions.

A pipeline ingesting 9 of 10 partitions looks healthy overall while losing an entire region. Global ratios hide localized gaps, so check completeness across critical slices.

### Volume

Track sample, log, span, or event counts over time. Sudden volume drops can stem from quiet traffic, broken instrumentation, stalled collectors, or dropped sources. Sudden spikes can stem from log loops, retries, or cardinality explosions.

Compare against baselines accounting for seasonality, business hours, and user traffic patterns. Do not alert solely on naturally low off-peak traffic.

### Validity

Check schemas, data types, units, value bounds, and required fields. Negative latencies, malformed timestamps, or `environment` labels receiving out-of-catalog values all indicate invalid data.

### Uniqueness

Detect duplicate events or records. Producer and consumer retries create duplicates when idempotency keys or deduplication rules are absent. Double-counting transactions distorts volumes, conversion ratios, and business metrics.

### Consistency

Reconcile related fields and sources. For example, sums of `success`, `failed`, and `cancelled` outcomes should align with total attempts under matching definitions; regional sums should match global totals over the same scope. Discrepancies stem from late arrivals, mismatched filters, or instrumentation bugs.

### Timestamps and Event Ordering

Watch for clock skew, timezones, future/past timestamps, and out-of-order arrivals. Logs written on hosts in one timezone may be processed by collectors in another. Preserve both event timestamps and ingestion timestamps when analyzing lag.

## 6. Building Independent Signals to Verify Service Health

Whenever possible, avoid having a single component both generate health signals and collect them. If application, exporter, collector, and dashboards share one network path or backend, one shared failure wipes out all evidence simultaneously.

Independent verification sources include:

- **External synthetic probes:** send test requests to endpoints along paths close to real users. Verify status codes, minimal payloads, and completion times.
- **Critical user-journey checks:** execute safe synthetic transactions—such as test logins, search queries, or controlled bookings—without creating real transactions or touching customer data.
- **Load balancer / API gateway telemetry:** compare edge request counts, response codes, and latencies against in-app metrics.
- **Client or business-system signals:** monitor task completion rates and affected transaction counts via systems with separate collection paths.
- **Out-of-band infrastructure checks:** inspect collector health endpoints, queue depth, export errors, and backend capacity through a separate management plane if available.

Select independent signals across failure domains. A synthetic probe running inside the exact same cluster, DNS, and network path as the application can fail alongside the app during cluster or network outages. For critical services, consider multi-region vantage points or edge-layer checks.

## 7. Alert Patterns for Prometheus and Telemetry Pipelines

These examples illustrate condition logic; adapt job names, metrics, and labels to your configuration.

### Target Scrape Failure

```promql
up{job="checkout"} == 0
```

This indicates target scrapes failed. Route it as a data-collection or exporter alert unless independent evidence also shows the service failing requests. Use `for` to avoid paging on a single transient scrape error.

### No Expected Target Series Remaining

```promql
absent(up{job="checkout"})
```

This illustrative expression detects when zero `up` series match the selector. It only detects total absence across that selector's scope; if one target out of many vanishes, compare against expected target lists or inventory metrics.

### Growing Telemetry Send Queue

```promql
prometheus_remote_storage_samples_pending > 100000
```

This illustrates monitoring pending samples in a Prometheus remote-write queue. Exact metric names and thresholds depend on version, setup, and scale. Read queue size alongside send throughput, error rates, backlog age, and queue capacity—a large queue draining rapidly means something very different from one climbing toward saturation.

### Event Stream Freshness Check

For event pipelines, emit periodic heartbeats with timestamps and track the age of the newest heartbeat at the backend. Example logic:

```text
freshness_seconds = now - timestamp_of_latest_heartbeat

If freshness_seconds > freshness_limit for hold_duration:
    fire alert telemetry_stale
```

Heartbeats must traverse the exact collection pipeline under test to validate end-to-end flow. Still, maintain a separate health check on the heartbeat producer; if the producer crashes, missing heartbeats alone cannot tell whether the fault is in the producer or the collector.

## 8. Combining Conditions to Avoid False Conclusions

A practical strategy separates at least three alert categories:

1. **Service impact:** independent signals show users cannot use functionality or SLOs are at risk. Route to the service owner.
2. **Telemetry degradation:** targets, collectors, transport, or backends fail to collect or display data on time. Route to observability or data-pipeline teams.
3. **Unknown health:** primary evidence is lost and no reliable independent signal is available. Communicate the visibility gap clearly, require runbook verification, and escalate priority according to service criticality.

Avoid mandating an AND condition like "app metrics missing AND synthetic probe failing" across all service alerts. If app metrics drop due to a broken collector, passing probes classify the fault as telemetry degradation. If probes fail too, it may be service impact or a probe/network fault requiring further checks. Keep each signal's semantics intact so one broken component never hides another's state.

Investigation logic can be visualized as:

```text
Service metrics missing or stale
              |
              v
Check collection pipeline
       /             \
     Error            Healthy
      |                   |
      v                   v
Check independent    Check app / independent
probe                probe
      |                   |
      v                   v
Probe healthy?       Probe failing?
  /       \            /      \
Yes       No         Yes       No
 |         |          |         |
Telemetry  Check     Service    Health
degradation both     impact     unknown
```

Treat this as a diagnostic guide rather than a rigid automated classifier. If probes fail due to probe infrastructure issues, probe output is untrustworthy. Inspect multi-vantage probe counts, DNS/TLS errors, edge gateway responses, and customer signals before concluding.

## 9. Real-World Example: Blank Checkout Dashboard

Suppose the `checkout` dashboard shows zero new requests for 7 minutes and `NoTraffic` fires. Responders check in order:

**Step 1 — Verify scope and time range.** Confirm the dashboard is not filtering the wrong `environment`, `region`, `service`, or `release`. Verify the query time window and timestamp of the latest recorded sample.

**Step 2 — Inspect the collection pipeline.** Check target discovery, scrape status, exporters, collector receivers, queues, and backend write errors. Compare the newest sample timestamp against current time. If unrelated services lost metrics simultaneously, a shared pipeline fault becomes far more likely.

**Step 3 — Verify the service independently.** Trigger synthetic requests to the checkout endpoint from external vantage points. Check API gateway/load balancer responses and alternate traffic sources. If probes pass and edge logs show normal traffic, the blank dashboard is likely a telemetry failure.

**Step 4 — Respond according to evidence.** If telemetry broke, route to the observability team and flag affected dashboards/SLIs as degraded confidence. If probes and edge telemetry show request failures, route to the checkout team. If both fail, open linked incident tracks and coordinate so impact is never missed.

**Step 5 — Verify recovery.** Do not stop as soon as one new data point appears on the dashboard. Confirm continuous data arrival, draining backlogs, complete target counts, and passing probes. Then document the unobservable interval to ensure accurate SLO evaluation and incident reporting.

## 10. Routing, Severity, and Alert Content

Route each alert to the team capable of fixing the failing layer. For example:

| Alert | Primary Receiving Team | First Action |
|---|---|---|
| Checkout API returning errors, probes failing | Checkout team | Verify user impact, dependencies, and recent changes |
| Exporter or scrape target failing while probes succeed | Observability/platform team | Check agents, target discovery, and scrape path |
| Collector queues growing, export errors | Telemetry/data-pipeline team | Check backpressure, retries, capacity, and backend |
| Event schema changed, records dropped | Producer owner and data-pipeline team | Check schema contracts and validation rules |
| Insufficient evidence to determine service health | Service on-call with observability per criticality | Run independent checks and restore visibility |

Alert payloads should explicitly state:

- Whether this is a service incident, a telemetry incident, or an unknown-health condition.
- Which data source is lost, stale, incomplete, or invalid, and when good data was last seen.
- Impacted scope: service, environment, region, target, or pipeline.
- Available independent evidence and confidence level.
- Impact on SLO monitoring and the potentially unobservable interval.
- Owner, dashboard, runbook, first action, and resolution criteria.

Avoid assigning one fixed severity across all incident types. A telemetry fault may not hurt users immediately, yet still be critical if it blinds incident detection on a Tier-1 service. Severity should reflect both immediate user impact and blindness risk according to internal policy.

## 11. Runbook for Data Collection Incidents

Runbooks should guide responders to pinpoint where data stopped and restore layers safely:

1. Record the timestamp of the last valid data and affected metrics/logs/traces scope.
2. Check whether producers, instrumentation, and exporters continue emitting telemetry.
3. Check service discovery, scrapes/receivers, authentication, DNS, TLS, and network paths.
4. Check collectors/gateways: CPU, memory, restarts, queue depth, retries, dropped records, and processor errors.
5. Check backends: ingestion status, rate limits, storage capacity, write errors, and query health.
6. Determine whether data is permanently lost, delayed, or queued in backlog; avoid uncontrolled replays that cause duplicates or overload.
7. Recover the pipeline in safe order, watch backlogs drain, and confirm data reaches target scopes.
8. Rerun freshness, completeness, and service probe checks; communicate unobservable gaps to SLO owners.
9. Document root cause, lost/delayed data volume, recovery time, and preventive actions.

If data is permanently lost, never interpolate synthetic values to make dashboards look clean or pad SLO calculations. Mark the gap explicitly, apply agreed SLO policies for missing data, and disclose reporting limitations.

## 12. Testing Alerting and Data Quality

Testing should cover both service outages and telemetry pipeline outages using staging, synthetic data, or approved fault injection.

- **Service failure:** make a test endpoint return controlled errors while pipelines stay healthy. Confirm service-impact alerts fire and route properly.
- **Exporter failure:** stop an exporter or block scrapes in staging while synthetic probes keep passing. Confirm telemetry-degradation alerts fire.
- **Collector backpressure:** inject test load to grow queues or trigger export failures. Confirm backlog alerts fire before data goes stale.
- **Backend ingestion failure:** simulate write rejections or rate limits. Confirm independent health checks catch the errors.
- **Schema/data error:** inject records missing required fields, wrong types, or invalid timestamps. Confirm validation catches and routes them appropriately.
- **Partial outage:** drop data from one region or partition to verify completeness checks are not masked by global ratios.
- **Recovery:** restore normal conditions, verify backlog drainage, steady fresh data, and timely alert resolution.

Never test by disrupting production or injecting synthetic traffic that touches customer state without approved procedures. Every test must capture evidence of trigger conditions, recipients, alert content, and resolution behavior.

## 13. Common Mistakes

- **Treating blank dashboards as service down:** it may be a broken query, lost target, or dead collector. Verify with probes and independent sources.
- **Treating zero alerts as healthy service:** rule evaluators or notification pipelines can also fail. Monitor the alerting path itself.
- **Monitoring a collector solely through itself:** a shared fault kills both app data and collector metrics. Use independent health checks outside the failure domain.
- **Checking only aggregate volume:** one region can go dark while global totals stay normal. Track completeness across critical dimensions.
- **Conflating scrape failure with app failure:** exporters can crash while apps keep serving. Use labels and routes reflecting true incident type.
- **Ignoring lag:** late data still draws dashboard lines yet arrives too late for paging. Measure freshness and ingestion lag.
- **Uncontrolled data replay:** triggers duplicates, overloads backends, or corrupts business metrics. Enforce idempotency, rate limits, and reconciliation.
- **Failing to record visibility gaps:** SLO reports get misinterpreted when blind intervals go unmarked. Flag missing data and state measurement limits.

## 14. Production Readiness Checklist

- [ ] Service-health SLIs are separated from data-collection-health SLIs.
- [ ] Paths for metrics, logs, traces, and events are mapped with layer owners.
- [ ] Freshness, completeness, volume, and ingestion error checks exist.
- [ ] Disappeared targets or partitions are detected against expected inventories.
- [ ] Independent probes or verification sources cover critical user journeys.
- [ ] Missing telemetry surfaces an unknown state until reliable evidence returns.
- [ ] Service-impact and telemetry-degradation alerts route to appropriate owners.
- [ ] Alert payloads include last-good-data timestamp and affected scope.
- [ ] Runbooks cover layer-by-layer triage, backlog handling, and recovery verification.
- [ ] Service failures, collection failures, partial outages, bad data, and recovery have been tested.
- [ ] Data-loss intervals are recorded in SLO evaluations and incident reports.

### Triage Exercise

A search service exhibits these symptoms over the same window:

- Application metrics dashboard shows no new samples for 6 minutes.
- Synthetic probes from two external locations return HTTP 200 and complete searches within SLO.
- Load balancers continue recording live user requests with normal 5xx rates.
- Exporter target scrapes fail and collectors report rising export errors.

Answer:

1. Does current evidence point to a service incident or a data collection incident?
2. Which team should receive the primary alert and which components should be inspected first?
3. Can the dashboard be treated as a complete reflection of service health during this interval?
4. What conditions confirm recovery?

**Suggested Answer:** Evidence points to a data collection incident because two independent external probes and load balancers show normal user service, while scrapes and telemetry forwarding are failing. Route to the observability/platform team to inspect exporters, scrape paths, collectors, and backends. Dashboards cannot be considered complete during missing-metric intervals; record the visibility gap. Confirm recovery only when scrapes succeed, fresh data arrives continuously, backlog/send errors normalize, and service probes remain within SLO.

## Conclusion

Service incidents degrade user-facing functionality; data collection incidents degrade visibility and can obscure true service state. Either can happen alone or simultaneously. Monitor both paths, enforce multi-dimensional data quality checks, use independent evidence for verification, and explicitly surface unknown health when telemetry goes missing. Route alerts to the team able to fix the broken layer while documenting visibility gaps so operational decisions and SLO reviews never rest on unreliable evidence.
