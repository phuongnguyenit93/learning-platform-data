# Designing Behavior When Monitoring Sources Are Unavailable

A monitoring system is only useful when its data arrives on time, covers the right scope, and can be interpreted accurately. When an exporter crashes, scrapes fail, telemetry pipelines back up, or data arrives too late, dashboards can go blank even while the service keeps running—or while it suffers a major outage. Treating missing data as zero can mislead the system into concluding the service has zero errors, zero load, or has recovered.

Alert design must explicitly define how to behave when monitoring sources become unavailable. This condition must be recognized as a distinct failure mode with appropriate severity and ownership. On-call engineers need to know what is currently observable, what cannot be verified, the blast radius of missing data, and how to check service health via independent signals.

After this lesson, you will be able to:

- Distinguish zero values, missing data, stale data, late-arriving data, and invalid data.
- Identify failure points across exporters, scrapes, collectors, transport, storage, rule evaluation, and notification delivery.
- Design freshness, completeness, availability, and heartbeat signals for monitoring sources.
- Build safe alert behavior when data is absent or untrustworthy.
- Separate service health alerts from observability pipeline health alerts.
- Test source loss, pipeline loss, zero-traffic conditions, and notification path failures.

## 1. Why an Unavailable Monitoring Source Is a Separate Risk

Suppose the `checkout` service exports metrics for successful and failed requests. If the exporter stops running, error-ratio queries may return no results. A dashboard might show an empty gap; an alert rule might enter a no-data state or emit no alert instance. Responders cannot conclude the error ratio is 0.

There are two distinct questions:

1. **Is the service functioning properly?** This is the health of the monitored system.
2. **Can we still observe the service reliably?** This is the health of data sources and the monitoring platform.

These two questions require separate signals and rules. A service can be healthy while telemetry is lost; telemetry can be complete while the service is failing. Both can also fail simultaneously.

~~~mermaid
flowchart TD
    A["Monitored Service"] --> B["Exporter / Instrumentation"]
    B --> C["Scrape or Collector"]
    C --> D["Transport / Remote Write"]
    D --> E["Storage and Query"]
    E --> F["Rule Evaluation"]
    F --> G["Alert Manager"]
    G --> H["Notification Receiver"]
    I["Independent Health Checks"] --> J["Telemetry Health Monitoring"]
    B -.-> J
    C -.-> J
    D -.-> J
    E -.-> J
    G -.-> J
    H -.-> J
~~~

A monitoring system spans many stages. Checking only the exporter can miss remote-write, storage, rule-evaluation, or notification failures. Checking only notification delivery does not confirm whether data arrives accurately and completely from sources.

## 2. Distinguishing Data States

Never lump every abnormal condition under a single "no data" label. Each state carries a distinct meaning and action.

| State | Meaning | Example | Interpretation |
|---|---|---|---|
| Zero value (`zero`) | Valid samples exist and the measured value is genuinely 0. | Error counter growth rate is 0 over the window. | Can indicate healthy state if measurements and sources are healthy. |
| Missing samples (`missing`) | No matching samples received during the observation window. | Metric vanished or scrapes produced no samples. | Cannot conclude the value is 0. |
| Stale data (`stale`) | Data exists, but timestamps or latest update times are too old. | Heartbeat still carries a timestamp from 20 minutes ago. | Source may have stopped or pipeline is serving cached/old data. |
| Late data (`late`) | Samples may be valid but arrive past when they are needed. | Batch job sends last hour's metrics 30 minutes late. | Evaluate event time, ingest time, and allowed lateness. |
| Invalid data (`invalid`) | Samples violate types, value bounds, or quality rules. | Negative latency, wrong timestamp unit, missing required labels. | Exclude from SLI calculations until resolved. |
| Incomplete data (`incomplete`) | Only a subset of targets, regions, partitions, or events arrived. | 2 of 5 clusters stopped emitting telemetry. | Aggregates can understate severity. |
| Inconsistent data (`inconsistent`) | Related sources or dimensions contradict one another. | Gateway logs requests while application emits no matching traces. | Inspect measurement boundaries and pipelines before concluding. |

**Missing data is not zero.** An error-ratio measurement with a zero denominator also differs from having no samples. With zero requests, the error ratio is undefined; the system needs an independent signal to determine why traffic stopped and whether that is normal.

### Data Quality Dimensions to Monitor

- **Availability:** can the source or target be reached and scraped?
- **Freshness:** is the newest sample within acceptable age bounds?
- **Completeness:** are all expected targets, partitions, regions, or samples present?
- **Validity:** are values, types, timestamps, and labels valid?
- **Consistency:** do related sources reconcile and explain discrepancies?
- **Continuity:** is data free of unexpected drops, resets, or gaps?

Not every metric needs all checks. Select quality dimensions based on how the metric is emitted and how alerting decisions depend on it.

## 3. Failure Points in the Telemetry Pipeline

A monitoring source can fail for many reasons. Categorizing by stage helps select detection methods and owning teams.

| Stage | Failure Scenario | Observable Symptoms | What to Check |
|---|---|---|---|
| Application / instrumentation | Metrics stop updating, metrics endpoint errors, or instrumentation dropped in deployment. | Stale heartbeat, disappearing metrics, sudden drop in sample count. | Inspect app health, endpoint output, and recent releases. |
| Exporter / agent | Process crashed, hung, exhausted resources, or lost permissions. | Target scrapes fail, exporter unresponsive. | Inspect process status, logs, resources, and connectivity. |
| Service discovery | Target dropped from discovery list or discovery labels changed. | Target count drops or `up` series disappears. | Compare expected inventory against discovered targets. |
| Scrape / collector | Timeout, auth failure, misconfiguration, or overloaded collector. | `up` equals 0, rising scrape duration, collector errors. | Inspect scrape config, timeouts, credentials, and collector load. |
| Transport / remote write | Network outage, send queue full, or receiver rejecting writes. | Dropped samples, rising retries, growing remote-write backlog. | Check network, queues, quotas, and receiving endpoint. |
| Storage / query | Storage write failures, query timeouts, or indexing lag. | Write errors, slow queries, data gaps. | Check disk capacity, compaction, retention, and query engine health. |
| Rule evaluation | Scheduler lag, broken rule expressions, or skipped evaluations. | Delayed evaluation timestamps, rule errors, frozen alerts. | Check evaluation schedule, logs, and query latency. |
| Alert manager / receiver | Alerts fail to forward or downstream integration errors. | Notification delivery errors, retries, growing send queues. | Check routing, receivers, credentials, and delivery receipts. |

A successful target scrape only proves the collector retrieved output from an endpoint at that moment. It does not prove business metrics are accurate, complete, or reflective of user experience. Likewise, a successful query does not prove every partition was ingested.

## 4. Designing State Representation When Unobservable

Explicitly separate service state from observability state. A straightforward model:

| Observability State | Meaning | Display / Response |
|---|---|---|
| Healthy | Sources update within bounds, coverage is complete, and data is valid. | Allow interpreting SLIs and alerts from this source. |
| Degraded | Part of sources or data is delayed, missing, or degraded in quality. | Surface missing scope; lower confidence in aggregates; alert based on impact. |
| Unavailable | Cannot retrieve data from a critical source or the pipeline halted. | Fire dedicated telemetry alert; state that service health cannot be verified from this source. |
| Unknown | Insufficient evidence to determine whether the source is healthy or broken. | Never display as Healthy; require source checks or independent verification. |

Never mark a service "healthy" merely because no alerts are firing. When telemetry disappears, the honest state is "unknown / unobservable". This distinction matters greatly in dashboards, SLO reports, and responder notifications.

### Defining Behavior by Criticality

Not every lost source warrants waking an engineer. Assess:

- Does the source feed a critical SLI/SLO or just a secondary dashboard?
- Is there an independent, reliable fallback source?
- How long can data be missing before operational decisions are compromised?
- Is the loss limited to one target, one cluster, one region, or system-wide?
- Can data be recovered afterward or is it permanently lost?
- Which team owns the source, pipeline, and alerting system?

For instance, losing an auxiliary exporter in staging may warrant a ticket. Losing production checkout SLI telemetry across an entire region may require paging the observability team because checkout engineers can no longer verify service health. If an independent synthetic check simultaneously confirms checkout is failing, fire a service-incident alert along its own route too.

## 5. Building Health Signals for Monitoring Sources

A sound strategy combines multiple check types—no single metric catches every form of data loss.

### Target and Scrape Checks

In Prometheus, `up` is typically `1` when a target scrape succeeds and `0` when it fails. This checks scrape reachability, not application business health.

~~~promql
# Checkout target discovered, but scrape failed
up{job="checkout"} == 0
~~~

Example rule:

~~~yaml
groups:
  - name: telemetry-health
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          service: checkout
          team: observability
          env: production
          severity: ticket
        annotations:
          summary: "Cannot scrape checkout targets"
          description: "Prometheus failed to collect metrics from checkout targets for at least 3 minutes."
~~~

If a target is removed from service discovery, its `up` series can vanish instead of turning 0, so `up == 0` alone will miss it. Use `absent()` or `absent_over_time()` to detect when no matching series exist, or compare active target counts against expected inventory.

~~~promql
# No up samples for the job over 10 minutes
absent_over_time(up{job="checkout"}[10m])
~~~

This expression fires only when zero series match the selector over the window. If a job has many targets and only one disappears while others keep reporting, this selector will miss the single lost target. Catching partial loss requires knowing expected target sets or minimum counts and comparing against actual targets.

### Heartbeat and Freshness Checks

A heartbeat is a metric or event updated on a fixed cadence to prove a source stays alive. With timestamp metrics, compute the age since the last update:

~~~promql
# Heartbeat older than 2 minutes
time() - service_heartbeat_timestamp_seconds > 120
~~~

This condition works only while the heartbeat series still exists. If the series disappears completely, the comparison emits no alert instance; pair it with a separate `absent_over_time()` rule or inventory check.

Heartbeats should originate from the component they intend to verify. If an agent keeps updating a heartbeat even though collectors cannot forward data, that heartbeat only proves the agent is alive. To test the entire pipeline, emit a signal at ingress and verify it at egress, or send an end-to-end canary.

### Pipeline Freshness and Lag Checks

For data carrying event timestamps and ingest timestamps, lag can be approximated as:

\[
\text{ingestion lag} = \text{ingest time} - \text{event time}
\]

For data recording a last-updated timestamp, freshness can be measured as:

\[
\text{age} = \text{current time} - \text{last update time}
\]

These two measures answer different questions. Late events can carry old timestamps while the pipeline stays active; fresh heartbeats can show pipeline liveness while a business partition drops out. Monitor both freshness and completeness wherever both matter.

For batch pipelines, base freshness on expected run schedules, runtime duration, and acceptable delay. An hourly job should not be marked unavailable merely for having no new samples over 5 minutes. Conversely, streaming pipelines require tight windows when SLIs rely on near-real-time data.

### Completeness and Coverage Checks

If 10 targets are expected and only 7 report data, system-wide aggregates may look normal while 30% of the fleet goes blind.

Common completeness checks include:

- Comparing scraped targets against expected inventory or service discovery lists.
- Verifying completed partitions, shards, or regions per cycle.
- Tracking received sample rates against established baselines, accounting for traffic shifts.
- Monitoring last processed watermarks or offsets per partition.
- Alerting when a critical data segment fails to update within deadlines.

Avoid hardcoded fixed target counts when autoscaling legitimately changes instance counts. Derive expected counts dynamically from desired state or set meaningful minimum thresholds.

## 6. Separating Lost Telemetry from Zero Traffic

This is one of the easiest mistakes to make in alert design.

| Observation | Possible Meanings | What to Verify |
|---|---|---|
| `up = 0` | Prometheus cannot scrape the target. | Endpoint, network, exporter, auth, and timeouts. |
| Business metric series absent | No events yet, metric uninitialized, missing instrumentation, or broken pipeline. | Is the metric emitted continuously? Is traffic expected? |
| Request rate is 0 while scrapes succeed | Zero requests in window or traffic interrupted. | Is this off-peak hours? Do gateways or synthetic checks see traffic? |
| Stale heartbeat | Heartbeat emitter stalled or data stuck in transit. | Timestamps, clocks, collectors, and transport path. |
| Total sample count drops | Lower traffic, fewer targets, changed sampling, or dropped data. | Cross-check inventory, ingress, and independent sources. |

For high-traffic services, prolonged zero requests may merit its own alert. Still, you cannot infer zero traffic solely from a missing business metric. Verify scrape health and an independent signal such as API gateway counts or synthetic probes.

If a counter only initializes upon the first event, having no new samples during quiet periods is not necessarily a fault. Emit a dedicated gauge heartbeat to confirm instrumentation and scraping remain active. Never rely on `absent_over_time()` over a transaction-triggered counter as sole proof that an exporter died.

## 7. Safe Behavior When Data Is Missing or Untrustworthy

Explicitly specify behavior per alert group rather than relying on implicit tool defaults.

### Decision Rules

1. **Valid data and condition breached:** handle as a normal alert by severity.
2. **Valid data and condition healthy:** emit no impact alert; continue monitoring.
3. **Critical source has no data:** fire a telemetry or data-quality alert and mark service health unverifiable from this source.
4. **Source partially degraded:** state missing scope, assess aggregate reliability, and alert according to impact.
5. **Late-arriving data:** use watermarks or freshness policies to distinguish acceptable delay from stalled pipelines.
6. **Invalid data:** exclude from SLI computation per policy, track dropped counts, and alert if invalid ratios exceed thresholds.
7. **Healthy fallback source available:** switch to a verified fallback and note in notifications that primary telemetry is degraded.

### Choosing Fail-Open vs. Fail-Closed by Decision Type

Two common patterns are often contrasted:

- **Fail-open:** continue workflows or operations when a check source is unavailable. This suits non-critical dashboards or availability-preserving paths backed by other safeguards.
- **Fail-closed:** block sensitive conclusions or actions when required conditions cannot be verified. This fits cases where missing data would falsely certify health or bypass critical limits.

In alerting, fail-open does not mean treating missing data as normal values. Fail-closed does not mean paging on every brief scrape hiccup. Choose based on criticality, tolerance windows, fallback availability, and the cost of false conclusions.

A sound rule of thumb: if missing data prevents verifying a critical SLI, surface an explicit "unknown/unobservable" state and alert the telemetry owner—never keep displaying the SLI as complete.

### Handling Fallback Data Sources

Fallbacks may include synthetic checks, gateway metrics, log-derived metrics, or business systems. Before relying on a fallback, confirm:

- Is it independent of the failing component?
- Does it cover an equivalent user population and business flow?
- Do its latency, sampling, and success/failure definitions differ from the primary source?
- Can data be compared without mixing incompatible SLI definitions?

When falling back, notifications must state which fallback is active, when primary telemetry dropped, and what remains unverified. Never silently splice two series with mismatched definitions into one SLO calculation.

## 8. Monitoring the Monitoring System Itself

If Prometheus, collectors, storage, and Alertmanager share one failure domain, a single broad outage can wipe out both data and alerting capability. Detection must remain independent of the path under test.

### Dead Man's Switches and Watchdogs

A watchdog sends a periodic heartbeat alert to an external service. The external service expects heartbeats on schedule; if one fails to arrive, it warns that the monitoring pipeline may be down.

In Prometheus, a simple always-firing watchdog alert looks like:

~~~yaml
groups:
  - name: watchdog
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Periodic monitoring heartbeat"
          description: "Route this alert to an external heartbeat verification service."
~~~

A watchdog works only when routed through the real delivery pipeline to an external verifier. If all of Prometheus or Alertmanager goes down, an internal watchdog cannot notify anyone by itself—requiring an external monitor watching for heartbeat absence.

### Defense in Depth Across Layers

A layered monitoring model covers:

1. **Target health:** scrape, exporter, and agent checks.
2. **Pipeline health:** queues, retries, dropped samples, ingestion lag, and storage writes.
3. **Evaluation health:** on-time rule execution and query error tracking.
4. **Delivery health:** canary notifications with receiver delivery confirmations.
5. **External watchdog:** heartbeat monitoring from a separate failure domain.
6. **Independent service checks:** external synthetic probes or business checks observing real user impact.

Route each layer to the proper owner. Observability teams typically own collectors, storage, and alerting pipelines; app teams own instrumentation and metric semantics; service on-call handles user impact. Incidents affecting both services and telemetry require coordinated multi-team response.

## 9. Configuration Examples and Interpretation

The following Prometheus examples illustrate common rules. Adjust metric names, labels, windows, and thresholds to match your environment.

### Failed Target Scrape

~~~yaml
groups:
  - name: telemetry-source
    rules:
      - alert: CheckoutTargetScrapeFailed
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          service: checkout
          team: observability
          env: production
          severity: ticket
        annotations:
          summary: "Checkout target scrape failing"
          description: "Check exporter, metrics endpoint, network, and scrape configuration."
~~~

This rule detects configured targets failing scrapes. If targets disappear from service discovery, add inventory or absence checks.

### Missing Heartbeat Samples in Window

~~~yaml
groups:
  - name: telemetry-heartbeat
    rules:
      - alert: CheckoutHeartbeatMissing
        expr: absent_over_time(service_heartbeat_timestamp_seconds{service="checkout"}[5m])
        for: 1m
        labels:
          service: checkout
          team: observability
          env: production
          severity: page
        annotations:
          summary: "Checkout heartbeat missing"
          description: "No checkout heartbeat samples in 5 minutes; verify instrumentation and pipeline."
~~~

This assumes the heartbeat emits periodically regardless of traffic. If emitted only on transactions, quiet hours cause false alerts. If one instance vanishes while others still emit heartbeats, an aggregate selector misses the gap—check per instance or compare against expected inventory.

### Stale Heartbeat Data

~~~promql
time() - service_heartbeat_timestamp_seconds > 120
~~~

This checks each heartbeat series individually, catching instances whose timestamp stopped advancing for over 120 seconds. Preserve instance-identifying labels so a fresh heartbeat from one target never masks a stale one elsewhere. This complements absence checks: data still arrives, yet its payload is stale. Keep a separate rule for complete metric disappearance.

### Using Independent Sources to Confirm Service Health

~~~promql
# Example periodically updated synthetic metric
min by (service, region) (synthetic_checkout_success) == 0
~~~

This metric requires scheduled probe execution and independent scraping. If probes stall or probe telemetry drops, results disappear too—so monitor probe health and freshness as well. A failed probe proves failure along one specific access path rather than necessarily proving all of checkout is down.

## 10. Runbook When Monitoring Sources Are Unavailable

A runbook should let responders quickly determine which source dropped, what data is impacted, whether the service remains observable elsewhere, and what to restore first.

### Investigation Sequence

1. **Identify scope:** which source, metric, target, region, cluster, or partition lost data; start time and duration.
2. **Check targets:** is the target still in service discovery? Is `up == 0` or is the `up` series gone?
3. **Check freshness:** when was the last heartbeat or sample timestamp? Is new data arriving late?
4. **Check pipeline:** do collectors, queues, remote write, storage, or queries show errors, backlogs, or rising retries?
5. **Cross-check independently:** do synthetic checks, gateways, logs, or business systems still show traffic and activity?
6. **Assess SLIs:** is remaining data representative enough for SLIs, or must the window be marked unobservable?
7. **Remediate:** repair failing components per owner procedures; avoid clearing backlogs or resetting state before understanding impact.
8. **Verify:** confirm fresh heartbeats, restored coverage, shrinking ingest lag, and complete query results.
9. **Close alert:** resolve only after stability holds through a confirmation window and impacted metrics are documented.

### Required Notification Details

- Affected source or pipeline name.
- Impacted target, region, cluster, or partition scope.
- Timestamp of last valid sample and outage duration.
- Freshness, completeness, or missing-target counts.
- Which SLIs or operational decisions are currently unverifiable.
- Available fallback sources and their limitations.
- Dashboard, query, and runbook links.
- Owning team and response severity.

Never report "service down" when evidence only shows an unresponsive exporter. State accurately "telemetry unavailable from target" and specify whether independent evidence indicates user impact.

## 11. Testing Unavailability Behavior

Tests must cover total data loss, partial loss, stale data, corrupted data, and broken alert delivery. Use staging or controlled fault injection; never cut production telemetry without approved change procedures.

| Test Case | Expected Behavior |
|---|---|
| Exporter stopped while target remains discovered | `up` flips to 0 and scrape-failure alert fires after hold duration. |
| Target vanishes from discovery | Absence or inventory check detects the missing target. |
| One of several targets stops emitting | Coverage check alerts on missing scope despite samples in aggregates. |
| Heartbeat arrives with frozen timestamp | Freshness alert detects stale data. |
| Collector receives data while remote write stalls | Pipeline lag or queue health alerts; ingest freshness degrades. |
| Storage queries error out | Query/evaluation health detects failures and dashboards show unverifiable state. |
| Service legitimately has zero traffic | No traffic is not confused with unavailable telemetry; synthetic or gateway checks confirm. |
| Service fails while telemetry stays healthy | SLI/impact alerts fire independently of telemetry health alerts. |
| Alertmanager or receiver fails to deliver | Delivery canary or external watchdog detects broken notification path. |
| Watchdog heartbeat stops reaching external monitor | External service alerts on lost monitoring pipeline. |

After each test, verify notifications reach the right owner, message bodies report accurate status, and dashboards do not render missing data as 0 or healthy.

## 12. Metrics for Evaluating Telemetry Reliability

To drive continuous improvement, track:

- **Telemetry availability:** percentage of time sources supply valid data.
- **Freshness lag:** delay from update or event time to query availability.
- **Coverage:** fraction of expected targets, partitions, or regions reporting data.
- **Dropped samples:** count of samples discarded or lost in collection and transport.
- **Rule evaluation lag:** delay between scheduled evaluation and actual execution.
- **Notification delivery success:** ratio of canaries or alerts acknowledged by receivers.
- **Unobservable duration:** time critical SLIs cannot be verified due to missing telemetry.

Do not collapse these into one health score if doing so hides failure modes. High availability does not compensate for poor freshness; full storage ingestion does not compensate for a blind region. Keep core dimensions separate and set thresholds per operational need.

## 13. Common Design Mistakes

- Treating missing samples as 0 and reporting zero errors.
- Treating empty query results as proof of zero traffic.
- Relying solely on `up == 0`, missing targets removed from service discovery.
- Using `absent()` across multi-target jobs and missing partial target losses.
- Using event-only counters as heartbeats, firing false alerts during quiet hours.
- Checking agent liveness while ignoring collectors, remote write, storage, and receivers.
- Letting system-wide aggregates mask regional or partition outages.
- Marking SLIs healthy when telemetry is insufficient to verify them.
- Lacking an external watchdog, allowing the whole monitoring stack to go dark unnoticed.
- Splicing fallback data with differing definitions into SLO series without annotation.
- Closing alerts on the first arriving sample before freshness and coverage stabilize.

## 14. Production Readiness Checklist for No-Data Behavior

- [ ] Zero, missing, stale, late, invalid, and incomplete states are explicitly distinguished.
- [ ] Every critical source has a documented owner and criticality tier.
- [ ] Scrape/target checks and disappeared-target checks are both in place.
- [ ] Heartbeats or freshness signals match each source's emission cadence.
- [ ] Completeness checks verify expected inventory, partitions, and regions.
- [ ] Telemetry loss alerts are separate from service-impact alerts.
- [ ] Services never appear healthy while required telemetry is unavailable or unknown.
- [ ] Zero traffic is verified via independent sources whenever abnormal.
- [ ] Fallback sources are validated for scope, lag, and SLI alignment.
- [ ] Pipelines, rule evaluators, Alertmanager, and delivery paths all have health checks.
- [ ] A watchdog or canary operates outside the monitored failure domain.
- [ ] Total data loss, partial loss, stale data, and broken delivery paths have been tested.
- [ ] Runbooks document outage scope, owners, recovery steps, and closure criteria.

## Conclusion

When monitoring sources become unavailable, systems must clearly surface that service health cannot be verified from that source. Distinguish zero values from missing, stale, late, or incomplete data; monitor targets, pipelines, rule evaluation, and notification delivery independently; and use external heartbeats or watchdogs to detect lost pipelines. Designing this way ensures responders know exactly what broke, which evidence remains trustworthy, and which components to restore before making service health judgments.
