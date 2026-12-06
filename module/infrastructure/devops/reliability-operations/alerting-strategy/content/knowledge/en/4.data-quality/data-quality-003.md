# Detecting Stale Data, Collection Gaps, and Ingestion Lag

An alerting system is only trustworthy when the data used to evaluate alerts is fresh, continuously collected, and arrives at the processing layer within the allowed time. When telemetry becomes stale or a pipeline is interrupted, rules may continue showing a normal state even when a service is already experiencing an incident. Conversely, late-arriving or replayed data can cause alerts to appear at the wrong time, repeat, or describe a condition that has already ended.

Within **DEVOPS_ALERTING_STRATEGY**, data quality is a foundational prerequisite for designing actionable alerts based on service health, SLOs, and user impact. This lesson focuses on three common problems: stale data, collection gaps, and ingestion lag. The goal is to help operators identify where data is delayed or lost, set thresholds aligned with service requirements, and route notifications to the right people for remediation.

## 1. Distinguishing the Three Data Issues

These three phenomena are related, but they are not the same. If you use a single shared alert or only look at record counts, the on-call team can miss the root cause.

| Phenomenon | Meaning | Example | Risk to Alerting |
|---|---|---|---|
| Stale data | The latest value does not reflect the current state or has exceeded the allowed time limit | A service's last heartbeat was 15 minutes ago | Rules evaluate an outdated state as if it were still true |
| Collection gap | One or more data retrieval steps are no longer receiving new samples | Exporter unresponsive, scrape failing, or collector stopped running | No data available to detect incidents; "no alert" is mistaken for healthy |
| Ingestion lag | Data has been generated, but takes too long to reach the destination system or become queryable | An event was created at 10:00 but only becomes queryable at 10:12 | Alerts arrive late, and real-time metrics are distorted |

For example, an application continues exposing metrics every minute, while a forwarding collector has data backed up in a queue for 20 minutes. This is ingestion lag even though scrapes may be succeeding. Another case is when a collector fails to send new samples and a dashboard keeps displaying the last data point; this is a collection gap accompanied by stale data. Each phenomenon needs to be measured with the appropriate signal.

## 2. Time Model of a Data Stream

To detect stale and late-arriving data, you need to know at least two timestamps:

- **Event time:** the time the event actually occurred at the source.
- **Ingestion time:** the time the system ingested the event into the pipeline or data store.

In a multi-stage pipeline, you can add the collector received time, processing completion time, and query-available time. Each milestone helps isolate where delay is introduced.

Two key measurements:

\[
\text{Ingestion latency} = \text{ingestion time} - \text{event time}
\]

\[
\text{Data age} = \text{current time} - \text{latest event time}
\]

Ingestion latency indicates how long an event takes to enter the system. Data age indicates how old the latest available data currently is. These two measurements answer different questions: a record may be ingested very quickly while the source has stopped emitting events; or the source may still be emitting steadily while the ingestion pipeline is slow.

For example, an event generated at 10:00 and ingested at 10:02 has an ingestion latency of 2 minutes. If at 10:10 the latest event is still the 10:00 event, the data age is 10 minutes. If the application legitimately had no business activity during that interval, a heartbeat or independent liveness signal is needed to distinguish valid quiet periods from a stuck pipeline.

### Clocks and Event Ordering

Timestamp-based measurements are reliable only when the clocks of sources and pipeline components are synchronized. Clock skew can place event times in the future or the past, causing negative or abnormally inflated latencies. You should:

- Synchronize host clocks using the platform's standard time mechanism.
- Store timestamps in UTC and keep units explicit (seconds, milliseconds, or microseconds).
- Monitor events with future timestamps exceeding the allowed tolerance.
- Distinguish valid late-arriving events from out-of-order events.
- Never overwrite event time with ingestion time when end-to-end latency needs to be measured.

## 3. Defining Freshness Expectations by Source Type

No single data age threshold applies to all sources. Service metrics may need updates every minute; batch data is only expected to appear after a scheduled run; business events may not occur continuously. Thresholds must be derived from data cadence and consumption requirements.

| Data Type | How to Define Expectations | Illustrative Example |
|---|---|---|
| Operational metrics | Scrape interval or exporter update interval plus tolerance margin | Scrape every 30 seconds, allow at most 2 minutes without samples |
| Heartbeat | Heartbeat emission interval plus allowed missed intervals | Sent every minute, alert when more than 3 minutes without a new heartbeat |
| Stream/event | Event-to-ingestion latency and age of the oldest pending record | 95% of events queryable within 2 minutes; oldest pending record no more than 5 minutes |
| Batch | Expected completion schedule, typical runtime, and grace period | Daily report must be ready before 02:15 UTC |
| Synthetic check | Check execution interval and number of consecutive failures | Run every minute, alert on 3 consecutive failures |

You should document a clear freshness objective for each source: which source must update, expected cadence, maximum latency, grace period, downtime schedules, or valid no-data windows. Using a single global threshold can cause a daily scheduled batch job to alert continuously for the remaining 23 hours, while a stream pipeline delayed by several minutes goes undetected.

### From Cadence to Alert Thresholds

For sources with a regular cadence, you can estimate the alert threshold using:

\[
\text{Freshness threshold} = \text{expected interval} + \text{grace period}
\]

The grace period needs to account for network variance, scrape timing, processing time, and clock skew. For batch jobs, thresholds should be calculated from the due time rather than mechanically from the last update time. For streams, you should consider typical latency percentiles, commitment levels, and the age of the oldest pending record.

You should not choose thresholds based solely on averages. The p95 or p99 percentiles of ingestion latency under normal conditions help understand tail latency, but the final threshold must also reflect the delay that users or SLOs can tolerate. If a pipeline frequently runs close to the threshold, investigate capacity root causes rather than raising the threshold to mask the issue.

## 4. Detecting Stale Data

Stale data can manifest in two ways:

1. **Samples are no longer updated:** a metric or heartbeat does not appear within the expected time window.
2. **Samples continue to be sent, but business values do not change:** the exporter still scrapes successfully, yet the timestamp of the latest processing run or event is too old.

Distinguishing these two cases is critical. A target still being scraped does not prove that the business data inside it is fresh. For example, an exporter may return the same `last_success_timestamp` value for hours even while the scrape process itself operates normally.

### Measuring the Age of the Latest Event

If a source provides a metric containing the Unix timestamp of the last successful run, you can compute the event age by subtracting that timestamp from the current time. PromQL example:

```promql
time() - checkout_last_success_timestamp_seconds{environment="production"} > 600
```

This condition selects services whose last successful run was more than 600 seconds ago. The 600-second value is only an example; replace it with the agreed freshness objective. Add `service`, `team`, and `environment` labels so notifications can be routed and investigated.

An illustrative rule:

```yaml
groups:
  - name: telemetry-freshness
    rules:
      - alert: CheckoutDataStale
        expr: |
          time() - checkout_last_success_timestamp_seconds{
            environment="production"
          } > 600
        for: 2m
        labels:
          severity: ticket
          team: checkout
        annotations:
          summary: "Checkout data is stale"
          description: "The last successful processing run was more than 10 minutes ago."
          runbook_url: "https://runbooks.example/telemetry/freshness"
```

In this example, `for: 2m` requires the condition to persist continuously for an additional 2 minutes before the alert fires. Verify that the metric truly carries the timestamp of the successful processing run, rather than the scrape timestamp or the time the exporter read the metric. If the metric disappears completely, this expression produces no output series to trigger an alert; a separate rule is required to detect missing data.

### Detecting Disappearing Metrics or Heartbeats

With Prometheus, `absent_over_time` can detect the absence of any samples over a time window:

```promql
absent_over_time(
  checkout_pipeline_heartbeat_timestamp_seconds{
    environment="production"
  }[10m]
)
```

If you use `for: 2m` on this rule, the alert fires only after a 10-minute window with no samples and the condition continuing for another 2 minutes. Both intervals must be accounted for when determining detection targets. The metric and labels in the example must be replaced with the system's actual heartbeat.

For metrics that carry timestamp values while still being scraped regularly, use value age measurement as shown in the previous section. For metrics that vanish from the dataset, use an absence check or cross-check against an expected source inventory. Never interpret an empty result as a zero value.

## 5. Detecting Collection Gaps

Collection gaps can happen at many layers: the application stops exporting metrics, the exporter stops running, service discovery fails to find the target, the network blocks scrapes, the collector stops, or the scrape configuration is wrong. Signals are needed at each critical point so the on-call engineer can distinguish a source failure from a failure along the collection path.

### Checking Scrape Status

In Prometheus, the `up` metric indicates the result of the latest scrape for a target. A value of 0 means the latest scrape failed; you can alert on it as follows:

```yaml
groups:
  - name: scrape-health
    rules:
      - alert: ScrapeTargetDown
        expr: up{job="checkout-exporter", environment="production"} == 0
        for: 3m
        labels:
          severity: page
          team: platform-observability
        annotations:
          summary: "Unable to scrape checkout exporter"
          description: "Target has been failing continuously for at least 3 minutes."
```

This rule only detects targets that Prometheus has already discovered but failed to scrape. If a target disappears from service discovery, the `up` series may disappear as well; you need to monitor the expected target count, inventory, or a separate absence rule. Detecting a missing target must rely on an expected target list to avoid false alarms when a target is intentionally decommissioned.

### Monitoring an Independent Heartbeat

Heartbeats should be emitted periodically even when there are no business transactions. That helps distinguish "valid absence of activity" from "source or pipeline stopped working." Heartbeats should traverse the critical components of the collection path, or be observed from an independent system so that a single failure does not knock out both data and alerting.

Do not rely solely on the `up` metric to prove data quality. `up == 1` only shows that Prometheus scraped the endpoint successfully; it does not prove that business metrics have new samples, that timestamps are accurate, or that downstream pipelines received the data.

### Detecting Data Loss via Inventory

For systems with many services, clusters, or tenants, maintain a set of expected sources. Comparing actively emitting sources against the inventory catches cases where a source disappears completely and no longer has a metric series to alert on itself. The inventory must reflect deployment state, service lifecycle, and maintenance windows to avoid alerting on legitimately stopped sources.

## 6. Detecting Ingestion Lag in Pipelines

Ingestion lag is the time between when an event is created and when it becomes available at the consumption side. Lag can arise from slow networks, growing queues, under-provisioned consumers, congested processors, prolonged retries, or storage backends unable to keep up with writes.

A pipeline can be broken down into measurement points:

```mermaid
flowchart LR
    A[Producer<br/>event time] --> B[Collector<br/>received time]
    B --> C[Queue<br/>oldest event age]
    C --> D[Processor<br/>processed time]
    D --> E[Storage<br/>ingestion time]
    E --> F[Query/API<br/>available time]
```

You should measure both per-stage latency and end-to-end latency. Measuring only storage write time can hide how long an event sat in a collector or queue beforehand. Where possible, attach a correlation ID or a test event identifier to compare emission, receipt, processing, and query times.

### Measuring the Age of Queued Data

Queue record count is useful, but it does not always reflect wait time. A queue with one million records may drain quickly if throughput capacity is high; a queue with only a few records can still hold a critical record stuck for hours. Therefore, track:

- Queue depth or number of pending records.
- Age of the oldest unprocessed record.
- Queue ingress rate and egress rate.
- Consumer lag per partition or shard if the system is partitioned.
- Retry rate, processing error rate, dead-letter volume, and storage write time.

Example rule based on the oldest record age:

```yaml
groups:
  - name: ingestion-lag
    rules:
      - alert: EventIngestionLagHigh
        expr: |
          pipeline_oldest_unprocessed_event_age_seconds{
            pipeline="orders", environment="production"
          } > 300
        for: 5m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Orders pipeline is ingesting events slowly"
          description: "The oldest pending record has been waiting for over 5 minutes."
          runbook_url: "https://runbooks.example/pipelines/orders-lag"
```

The metric `pipeline_oldest_unprocessed_event_age_seconds` is an illustrative name for a metric emitted by the pipeline. Real systems may expose consumer lag in offsets or watermarks; convert these into event age or measure event-to-ingestion latency to set meaningful thresholds. `for: 5m` helps avoid paging on brief slowdowns, but must be tuned to the freshness objective.

### Distinguishing Backlogs from Silent Sources

If queue depth is zero, the pipeline may be healthy or the producer may have stopped sending. If queue depth is rising, the producer may be sending faster than processing capacity or the consumer may be failing. Consequently, interpret queue depth alongside heartbeats, input throughput, output throughput, and oldest record age.

| Observation | Possible Interpretation | Investigation Direction |
|---|---|---|
| Input drops to 0, output drops to 0, heartbeat missing | Source or collection path interrupted | Check producer, scrapes, and connectivity |
| Input rises, output low, queue grows | Consumer or processor cannot keep up | Check consumer, processing errors, and capacity |
| Input and output normal, but event age is high | Events arriving late from source or bad timestamps | Check event time, clock skew, and upstream |
| Queue low, but oldest age is high | A single partition or record may be stuck | Check per-partition state, retries, and dead-letter queue |
| Storage writes fast, but queries see data late | Delay in indexing, compaction, or query layer | Check available time and read latency |

## 7. Selecting Alert Severity by Impact and SLO

Not every stale data incident warrants a page. Severity must reflect how quickly delayed data impacts users or operational decisions.

| Severity | Example | Appropriate Response |
|---|---|---|
| `page` | Telemetry needed for production incident detection is lost; a critical pipeline is delayed enough to obscure SLOs or transactions | Wake the on-call team and immediately inspect the collection/ingestion path |
| `ticket` | Reporting data or a less urgent pipeline exceeds its freshness objective without immediate impact | Create a work item for the owning team and track recovery deadline |
| `info` | Slight latency increase within bounds or a batch source not yet due | Record or monitor trends |

If data feeds other alerts, losing that data can degrade detection capability across the entire system. A collection gap in a production monitoring pipeline may require higher severity than a delayed internal reporting batch. Identify dependencies and impact before assigning severity.

### Connecting to Data SLOs

Freshness objectives can be defined as the percentage of events reaching the destination within a time limit. For example: 99% of production events must be queryable within 2 minutes of event time. From this target, track:

- Percentage of events meeting the freshness objective.
- p50, p95, and p99 of ingestion latency.
- Age of the latest data and the oldest pending record.
- Duration the pipeline spends with no heartbeat or no progress.

Alerts should trigger before an SLO breach lasts long enough to become unrecoverable within the target window. For ratio-based objectives, burn rates or multi-window (short/long) checks can detect both severe outages and gradual degradation. Thresholds must account for traffic volume and sampling methods; do not let a low-volume source skew the overall pipeline ratio.

## 8. Reducing Noise and Routing Data Quality Alerts

A large pipeline may have many sources, topics, partitions, collectors, and consumers. When a central collector stops, hundreds of downstream sources can simultaneously report stale or missing data. Sending each alert individually makes it difficult for on-call responders to spot the root cause.

To reduce noise:

- Group by `pipeline`, `environment`, `region`, or shared responsible component.
- Keep `source` or `partition` labels detailed enough for investigation without creating unbounded cardinality.
- Deduplicate repeated notifications for the same error state.
- Inhibit secondary alerts when a root alert already confirms that a central component is down, provided the matching criteria are tight.
- Do not inhibit alerts about user impact or SLOs just because an infrastructure alert is firing.
- Use time-bounded silences for scheduled maintenance; never leave long-running silences to hide a chronically failing pipeline.

Routing labels should clearly specify `team`, `pipeline`, `environment`, and `severity`. If collection agents are managed by the platform team while business pipelines are owned by the data team, define who receives the initial alert and when escalation occurs. Receivers must have a fallback when labels are missing or ownership has not been declared.

## 9. Runbook for Handling Stale or Late Data

A runbook should help the on-call engineer pinpoint whether the problem lies at the source, collection layer, queue, processor, or storage. The sequence below provides an investigation framework; specific commands and actions depend on the tooling and permissions of the environment.

1. **Confirm scope:** check alert name, source, pipeline, environment, region, and start time.
2. **Check source signals:** inspect heartbeats, latest event timestamp, throughput, and application or exporter status.
3. **Check collection:** inspect scrape success, collector health, connection errors, retries, and service discovery.
4. **Check queues:** inspect queue depth, oldest event age, consumer lag, stuck partitions, and dead-letter queues.
5. **Check processing/storage:** compare received, processed, written, and queryable timestamps; look for processor or indexing errors.
6. **Isolate changes:** correlate with deployments, configuration changes, traffic spikes, quotas, credentials, or network issues.
7. **Controlled recovery:** execute authorized actions such as restoring collectors, scaling consumers, or handling dead-letter messages per procedure; avoid dropping data or running uncontrolled replays.
8. **Verify:** confirm heartbeats have returned, backlog is draining, event age is within target, and new data is queryable.
9. **Close and document:** update the incident record, recovery timestamp, affected data scope, and follow-up actions to prevent recurrence.

Do not close an alert solely because queue depth has dropped. Verify that data has reached the intended destination and that there are no gaps or duplicates outside policy. If the pipeline supports replay, define how idempotency and event ordering are handled before replaying.

## 10. Testing Stale Data and Ingestion Lag Detection

Testing must prove that the system detects real issues accurately and does not false-alarm when a source legitimately has no new events. You can use staging, synthetic data, or test receivers to avoid causing real production incidents.

| Scenario | Expected Result | What to Verify |
|---|---|---|
| Stop emitting heartbeat | Stale/missing alert fires after defined threshold | Detection time and source labels |
| Exporter keeps scraping while last-success timestamp stays frozen | Alert detects stale business data | Scrape timestamp is not confused with event timestamp |
| Scrape target returns errors | Collection failure alert fires | `up` or equivalent signal and correct routing |
| Target disappears from discovery | Inventory/absence alert detects missing source | Intentionally removed targets do not trigger false alarms |
| Pause consumer | Oldest event age or consumer lag increases | Alert matches correct pipeline/partition and severity |
| Increase delay between event and ingestion | Ingestion latency exceeds objective | Both event time and ingestion time are measured accurately |
| Source clock skewed | Clock skew alert or anomalous timestamp data | No negative or falsely inflated latencies produced |
| Batch not yet scheduled to run | No premature alert fired | Schedule and grace period are respected |
| Pipeline recovers | Alert resolves and freshness metrics return to target | Backlog, queryable data, and resolved notification |

A useful end-to-end test is to emit a canary event with a unique identifier, record the emission time, and check when it appears in the query layer. This test validates the entire data path, even when individual component metrics report healthy. Canaries must be filtered out or clearly labeled so they do not distort business metrics.

Also test the case of legitimate business inactivity. When there are no requests for a period, the pipeline can still be healthy if heartbeats and scrapes continue working. Conversely, heartbeats running while event time fails to advance may indicate that the producer or business workflow is stuck. Both signals must be interpreted together.

## 11. Metrics for Tracking Data Quality

Operations teams should monitor a sufficient set of metrics to recognize incidents, pinpoint delays, and evaluate trends.

| Metric | Meaning | Used to Detect |
|---|---|---|
| Source heartbeat age | Age of the latest heartbeat from the source | Source or collection path stalled |
| Scrape success rate | Percentage of successful scrapes | Exporter, network, or scrape configuration failures |
| Collection gap duration | Duration with no samples received | Collection interruptions |
| Event-to-ingestion latency | Time from event time to ingestion time | Late-arriving data |
| Oldest unprocessed event age | Age of the oldest pending event | Backlogs or stuck partitions |
| Queue depth and throughput | Pending volume and ingress/egress rates | Consumer falling behind producer |
| Freshness objective compliance | Percentage of data available within deadline | Data SLO adherence |
| Canary end-to-end latency | Time for a test event to reach the query layer | Overall pipeline reliability |

Do not optimize a single metric in isolation. Low queue depth does not prove good freshness; high scrape success does not prove business data is new; low ingestion latency does not prove the source is still emitting data. Read metrics in context and define measurement boundaries clearly.

## 12. Common Design Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Using `up == 1` as proof of fresh data | Scrapes succeed while business values may be stale | Track the timestamp of the latest processing run or event |
| Treating missing samples as zero | Collection failures are masked | Add separate absence and heartbeat alerts |
| Measuring only queue depth | Fails to catch a single record stuck for a long time | Measure oldest event age and per-partition lag |
| Using ingestion time instead of event time | Hides time spent waiting before ingestion | Store both timestamps and measure the difference |
| Using one freshness threshold for all sources | Batch or stream sources generate false alerts | Define cadence and SLAs per source |
| Not synchronizing clocks | Negative or artificially inflated latency | Synchronize time and alert on clock skew |
| Having no expected source inventory | Disappearing targets fail to trigger alerts | Reconcile active sources against an inventory |
| Alerting per partition without grouping | Notification storms when a single consumer fails | Group by pipeline/cluster and retain partition context |
| Checking only internal metrics | Misses failures at the final query layer | Use an independent end-to-end canary |

## 13. Pre-Production Checklist for Data Quality Alerts

- [ ] Data source, owner, environment, and expected cadence are defined.
- [ ] Event time, ingestion time, and query-available time are distinguished.
- [ ] Freshness objectives or batch schedules have clear thresholds and grace periods.
- [ ] Signals exist to detect stale data even when scrapes still succeed.
- [ ] Collection gaps and targets disappearing from inventory are detectable.
- [ ] Appropriate measurements exist for ingestion latency, oldest event age, or consumer lag.
- [ ] No-data cases, legitimately quiet sources, invalid timestamps, and clock skew are handled.
- [ ] Severity is tied to user impact, SLOs, or incident detection capability.
- [ ] Grouping, deduplication, inhibition, and routing have been tested.
- [ ] Runbooks guide stage-by-stage investigation and recovery verification.
- [ ] Scenarios for lost heartbeats, scrape errors, growing backlogs, late batches, and pipeline recovery have been tested.
- [ ] Canaries or end-to-end verification mechanisms are in place where appropriate.

A data quality alert meets expectations when it distinguishes fresh data from stale data, detects stalled sources or pipelines, measures delay to the consumption layer, and delivers information to the right team. When time measurements, freshness objectives, heartbeats, and end-to-end testing are designed consistently, operations teams can place greater trust in decisions made from telemetry.
