# Alerting Replication Lag Based on Data Freshness Requirements

In the **DEVOPS_ALERTING_STRATEGY** module, replication lag alerting helps operations teams detect when data arrives at a target system slower than the commitment required by applications or users. A pipeline may still be running, workers still active, and queues still consuming records, while data at the destination has grown too stale for queries, reports, or business decisions. This lesson explains how to turn data freshness requirements into SLIs, alert thresholds, grouping/inhibition rules, routing, and actionable runbooks.

## 1. Start from data consumption requirements

There is no single replication lag threshold that works for every pipeline. A balance update or payment status stream may need near-real-time data; a data warehouse serving daily reports may tolerate hours of delay. Before writing alert rules, determine who uses the data, what they use it for, and when it must be ready.

For each dataset and consumer, document these requirements:

- **Dataset and scope:** replicated table, topic, stream, collection, or partition group; identify source and target.
- **Consumer:** application, service, dashboard, feature, or analytics group reading data at the target.
- **Freshness objective:** maximum lag tolerated by the consumer, such as 30 seconds, 5 minutes, or before report runtime.
- **Criticality:** consequences if data is stale, number of impacted users or transactions, and dependent business processes.
- **Operating schedule:** continuous, hourly, daily, or specific windows; define when having no new data is normal.
- **Recovery capability:** allowed catch-up window after disruption, acceptable load increase, and ordering or consistency requirements.
- **Ownership:** teams responsible for source, pipeline, data platform, and consumer; identify which on-call team gets paged.

Write requirements as a testable data contract. For example: "Order records committed at the source must be readable at the serving store within 60 seconds for at least 99.9% of monthly evaluation windows; the checkout consumer is a critical flow and pages on sustained violations." The contract must specify how it is measured, applicable schedules, and maintenance exceptions.

## 2. Distinguishing replication lag, backlog, and data freshness

Three related concepts are not interchangeable:

- **Time-based replication lag:** time elapsed from when a change commits at the source until it is applied and readable at the target.
- **Offset- or count-based backlog:** amount of records not yet processed by the consumer, typically measured as the difference between source offset and applied/committed offset per partition.
- **Data freshness:** how recent the data actually seen by the consumer is, relative to business time or source commit time.

For a single record, end-to-end lag can be defined as:

\[
L_{replication} = t_{visible\_at\_target} - t_{committed\_at\_source}
\]

Both timestamps must share the same reference clock and use reliable time measurements. If client- or device-generated event timestamps are used, client clocks can skew or events can arrive late; the measurement then reflects event generation delay rather than replication delay alone. Prefer source commit timestamps and the time when the record actually becomes readable at the target.

Offset lag tells you how many records remain to process, but does not by itself tell you how many seconds catch-up will take. A 10,000-record backlog can clear in seconds at high throughput, or take hours if the consumer is slow. When processing rate and incoming data rate are relatively steady, estimated catch-up time is:

\[
T_{catchup} = \frac{N_{backlog}}{R_{process} - R_{incoming}}
\]

This formula is meaningful only when processing rate exceeds incoming rate. If `R_process` is less than or equal to `R_incoming`, the consumer cannot shrink the backlog under current conditions. Use this estimate as a diagnostic aid, not a replacement for measuring the age of the oldest pending record.

For low-volume sources, "no new records" does not necessarily mean lag. A heartbeat or test marker traveling the same replication path is needed to distinguish a quiet source from a stuck pipeline. Measuring only `now - last_record_timestamp` will trigger false alerts on a dataset with legitimately zero changes.

## 3. Choosing signals and measurement points

Do not rely on a single metric. Observe progress at the source, consumer, target, and what the consumer actually reads.

| Signal | Meaning | Operational question answered |
|---|---|---|
| End-to-end replication delay | Time from source commit to readability at target | Is data arriving on time? |
| Oldest pending event age | Age of the oldest unapplied record | How long has the pipeline been stuck? |
| Per-partition offset lag | Unprocessed offset delta | Which partition holds the backlog? |
| Consumer throughput | Records processed per second | Is the consumer processing fast enough? |
| Incoming throughput | Rate of new data arrival | Is backlog growing due to source load or a slow consumer? |
| Last applied checkpoint | Time of the latest applied checkpoint | Has progress stopped updating? |
| Source/target heartbeat | Latest marker passing through the pipeline | Is the source quiet or is the replication path broken? |
| Retry and dead-letter count | Processing errors, records routed to error queues | Are poison records or schema errors blocking progress? |
| Target query freshness | Age of data actually queried by the consumer | Is user-facing data still fresh? |

### Choosing the right measurement points

Place timestamps where data actually commits and where data becomes readable. For CDC systems, record source commit timestamps, consumer applied offsets, and target committed checkpoints. For database replicas, track WAL/LSN replay progress alongside corresponding commit timestamps. For batch replication, measure when a partition or batch completes and becomes ready for consumers.

For partitioned streams, a single lagging partition can be masked by an average. Track per-partition lag when operators can act per partition, while also maintaining aggregated metrics by pipeline, dataset, and consumer to evaluate data commitments. Never rely solely on averages if one stuck partition can drop critical data.

Verify clock synchronization across components. Negative timestamps, sudden jumps, or erratic spikes can indicate clock skew, offset resets, or checkpoint changes. Label metrics with explicit units—seconds, records, bytes, or offsets—and never add or compare quantities with different units.

## 4. Designing data freshness SLIs and SLOs

An SLI must precisely define what is measured, the evaluation window, and what counts as good. Two common approaches exist:

1. **Record-based:** fraction of eligible records readable at the target within the freshness objective.
2. **Window-based:** fraction of time windows where dataset lag or heartbeat stays within the allowed threshold.

Example record-based SLI:

\[
SLI_{fresh} =
\frac{\text{records reaching target within objective}}
{\text{total eligible records requiring replication}}
\]

Shorthand `SLI_fresh`; numerator and denominator must cover the same dataset, consumer, and evaluation period. Exclude records rejected under contract only when exclusion rules are published and tracked separately. Never silently drop failed records from the denominator to make the SLI look better.

For example: a consumer serving the order screen requires 99.9% of records to be readable at the target within 60 seconds over a 30-day window. A daily reporting consumer may have a separate objective requiring data completion before 06:00. Two consumers can share the same source while holding different freshness contracts.

For rarely changing data, a record-based SLI may fail to detect a stopped pipeline. Complement it with heartbeat freshness or periodic check windows. For scheduled data, evaluate only during windows when the pipeline is expected to run; a daily job should not be considered late before its scheduled run time.

Do not set an SLO merely because a metric is measurable. SLOs should align with consumer needs, impact severity, and operational controllability. If one dataset has multiple consumers with different requirements, set SLOs per consumer or data product instead of forcing a single threshold on everyone.

## 5. Setting alert thresholds from requirements

Page thresholds must trigger early enough for the on-call team to recover before consumers breach their commitments. Consider at least:

- **Freshness objective:** maximum allowed data staleness.
- **Detection and recovery time:** how long the pipeline usually takes to investigate, scale capacity, or replay.
- **Backlog and trend:** whether the backlog is growing, flat, or shrinking; whether processing rate exceeds incoming rate.
- **Impact scope:** one partition, one consumer, or the entire dataset; whether critical business flows are affected.
- **Schedule and traffic:** whether data follows seasonality, peak hours, or batch schedules.
- **Measurement reliability:** whether heartbeats, timestamps, and checkpoints are updating properly.

Alerts can be tiered:

| Level | Illustrative condition | Action |
|---|---|---|
| Warning | Lag exceeds 50% of freshness objective over several consecutive windows or backlog grows fast | Notify owning team, inspect dashboards and trends |
| Page | Lag hits freshness objective, or forecast shows breach before required recovery time | Wake on-call team, open runbook, and assess consumer impact |
| Critical | Lag far exceeds objective on a critical dataset, or multiple consumers cannot use data | High-priority incident response coordinating source, pipeline, and consumer teams |

The ratios and durations in the table are examples illustrating tiering. Replace them with values taken from actual data contracts and operational schedules. For batch jobs, thresholds should count from expected completion time plus a grace period; never apply a blanket 60-second threshold to every pipeline type.

When sufficient data exists, use SLO freshness burn-rate alerts across short and long windows. Short windows catch sudden lag spikes; long windows confirm the violation is large enough to threaten the reliability budget. For low-traffic systems, prefer oldest pending age and heartbeats over error ratios with tiny denominators.

### Illustrative Prometheus queries

The examples below assume the pipeline exports the age of the oldest pending record by dataset and consumer. Adjust metric names, labels, and zero-backlog handling to match actual instrumentation:

```promql
max by (pipeline, dataset, consumer) (
  replication_oldest_pending_event_age_seconds
) > 60
```

If the pending age metric is meaningful only when records are waiting, combine it with pending count:

```promql
(
  max by (pipeline, dataset, consumer) (
    replication_oldest_pending_event_age_seconds
  ) > 60
)
and on (pipeline, dataset, consumer)
sum by (pipeline, dataset, consumer) (
  replication_pending_records
) > 0
```

To detect a stalled pipeline even when source volume is low, track heartbeats separately:

```promql
max by (pipeline, dataset, consumer) (
  time() - replication_last_end_to_end_heartbeat_timestamp_seconds
) > 180
```

Heartbeats must be generated at the source and recorded as complete only after the marker traverses the same pipeline and is readable at the target. If a heartbeat only checks worker liveness, it does not prove data is being replicated. Add alerts for missing metrics or stale telemetry; a disappearing time series does not mean zero lag.

Never alert on offset lag using a single static number across all topics. If using `source_offset - applied_offset`, preserve partition granularity, handle resets/rebalances, and calibrate thresholds to data rate. Offset lag measures backlog, whereas age/freshness shows how long users wait.

## 6. Segmenting signals and controlling cardinality

Choose segmentation dimensions that allow isolation and action:

- `pipeline`: replication pipeline or job name.
- `dataset`: table, topic, or data product with a managed set of values.
- `consumer`: consumer group or data consumption contract.
- `source` and `target`: source and target systems when multiple pairs share a pipeline.
- `region`: deployment or data region when operationally meaningful.
- `partition`: include only when partition count is bounded and on-call can act per partition.

Do not label metrics with event IDs, record keys, request IDs, emails, user IDs, or arbitrary payload values. High-cardinality labels drive up storage and query cost and can destabilize monitoring systems. Use logs or traces to investigate individual records; keep metrics to required aggregate dimensions.

On dashboards, show both overall views and slices: max lag, p95/p99, backlog, throughput, latest heartbeat, and consumer status. A pipeline that looks healthy overall can still have a critical partition or consumer lagging behind.

## 7. Grouping, inhibition, and alert routing

When an alert fires, its content should tell the on-call engineer which data is delayed, which consumers are affected, and which freshness deadline is breached. Include `pipeline`, `dataset`, `consumer`, `source`, `target`, `region`, `severity`, current lag value, objective, dashboard, and runbook link.

### Grouping

Grouping consolidates related alerts into a single notification. You can group by `alertname`, `pipeline`, `dataset`, and `consumer`. Grouping only by pipeline may merge two consumers with different freshness commitments and obscure the breaching one. Grouping by individual records or high-variance labels floods responders with notifications. Pick dimensions representing units that can be handled as one incident.

### Inhibition

Inhibition can suppress child alerts when a parent alert already describes the shared root cause. For example, if a source system loses connectivity completely in a region and a source-unavailable alert fires, lag alerts for datasets depending on that same source and region can be temporarily inhibited.

Inhibition scope must match exact labels such as `source`, `region`, and `environment`. Never let a "pipeline running" or "cluster healthy" alert inhibit a dataset's freshness alert; active workers do not guarantee data reached the target. Nor should you inhibit alerts for consumers on other sources or regions merely because they share a large pipeline umbrella.

### Routing

Route by ownership and required action. Connector or replication engine errors can go to the data platform team; source write failures can go to the database owner; schema incompatibilities may require the producer team; unreadable target data may require the serving or consumer team. For multi-team incidents, the runbook should specify the coordinator and how teams collaborate.

Page when on-call intervention is needed quickly to protect data contracts. Warnings can go to monitoring channels or create tickets. Alerts should clarify whether consumers are reading stale data, missing data, or inconsistent data to prevent wrong actions.

## 8. Investigation and recovery runbook

When paged for replication lag, proceed in order:

1. **Confirm the breached contract:** read dataset, consumer, freshness objective, operating schedule, and criticality in the alert payload.
2. **Verify measurements:** confirm timestamps, heartbeats, checkpoints, and metrics are updating; rule out clock skew or missing telemetry.
3. **Determine scope:** check whether lag affects the whole pipeline, one topic, partition, region, or a single consumer; compare with other consumers sharing the source.
4. **Compare rates:** check incoming throughput, processing throughput, pending records, and oldest pending age; determine whether the backlog is growing or shrinking.
5. **Check pipeline state:** inspect workers, connectors, consumer groups, rebalances, retries, dead-letter queues, checkpoints, and schema errors.
6. **Check source and target:** verify source load, connection limits, WAL/binlog retention, network, quotas, target capacity, locks, and query latency.
7. **Check recent changes:** deployments, schema changes, permissions, batch sizes, parallelism, partition assignments, or schedules.
8. **Choose mitigation:** restore connectivity, fix configuration, scale consumer capacity safely, handle bad records, or switch the consumer to a safe mode per runbook.
9. **Catch up and verify:** monitor backlog shrinking, checkpoints advancing, heartbeats reaching the target, and data becoming readable by consumers on time.
10. **Close the incident:** confirm freshness has recovered over a sufficient observation window, and document impact scope, breach duration, and root cause.

Never delete offsets, skip partitions, or blindly increase parallelism. Before replaying or backfilling, check idempotency, event ordering, duplicate-write risk, and added load on source/target. If source WAL or logs have finite retention, assess the risk of falling behind retention before catch-up completes.

## 9. Testing the alerting pipeline

Test in staging or a controlled environment to verify both detection and actionability:

- **Controlled lag injection:** slow down the consumer or raise synthetic data rate to cross warning and then page; confirm age and backlog metrics reflect accurately.
- **Stopped consumer:** verify end-to-end heartbeat stops advancing and telemetry/pipeline alerts trigger after the expected delay.
- **Single stuck partition:** ensure only the necessary slice alerts and dashboards pinpoint the affected partition.
- **Quiet source:** keep the pipeline active while emitting zero records; heartbeats must distinguish a legitimately quiet source from a dead pipeline.
- **Bad records or incompatible schema:** verify retries/dead-lettering are observed and alerts reach the team able to fix them.
- **Recovery and catch-up:** verify backlog drains, freshness recovers, alerts resolve, and no duplicates are introduced.
- **Routing and inhibition:** verify pages hit the right on-call rotation, grouping covers the right scope, and inhibition suppresses only child alerts sharing the same cause.

Measure the time from lag injection to alert firing and notification delivery. Check that alerts resolve only when data is genuinely fresh again, not simply when a metric vanishes. Record results, tested thresholds, and dashboard links so subsequent tests are repeatable.

## 10. Common design mistakes

- **Equating offset lag with time lag:** a large backlog does not always mean stale data; a small backlog can still hold one stuck critical record.
- **Using unreliable event timestamps:** clock skew or late-arriving events distort replication measurements.
- **Omitting heartbeats:** quiet-dataset pipelines get marked as lagging, or dead pipelines get mistaken for quiet sources.
- **Measuring only averages:** slow partitions or critical consumers get masked.
- **Using the same thresholds for batch and streaming:** fires continuously when a pipeline is outside its scheduled window.
- **Not monitoring missing telemetry:** disappearing metrics prevent alert evaluation while dashboards may still appear normal.
- **Overly broad grouping:** consumers with different freshness objectives get merged into a single hard-to-act-on alert.
- **Wrong inhibition scope:** generic infrastructure alerts hide individual data violations.
- **Uncontrolled replay:** catch-up generates duplicates, out-of-order records, or overloads the source system.

## 11. Pre-production alerting checklist

- [ ] Dataset, source, target, and consumers are clearly identified.
- [ ] Freshness objective reflects business requirements and operating schedule.
- [ ] Measurement start/end points reflect source commit time and target readability.
- [ ] Offset lag, oldest pending age, heartbeats, and throughput are clearly distinguished.
- [ ] Low-volume sources and missing metrics/telemetry are explicitly handled.
- [ ] Warning/page thresholds leave enough time for on-call response and recovery.
- [ ] Alerts include scope labels, current value, objective, dashboard, and runbook.
- [ ] Grouping keeps consumers or datasets requiring independent action separate.
- [ ] Inhibition applies only when the parent alert covers the exact source, region, and environment.
- [ ] Notification routes point to the right owning team and on-call schedule.
- [ ] Runbooks address retention, replay, idempotency, backfill, and freshness verification.
- [ ] Tested lag, stopped consumer, stuck partition, quiet source, recovery, and alert resolution.

## Conclusion

Replication lag alerting is valuable when it measures the freshness consumers actually need, pinpoints the affected data scope, and helps on-call engineers recover before contracts break. Start from freshness objectives, measure from source commit to target readability, pair pending record age with offsets, throughput, and heartbeats, and tailor thresholds to schedules and criticality. Grouping, inhibition, routing, and runbooks must keep the troubled dataset and consumer clear so alerts lead to the right action.
