# Alerting by Symptom, Cause, and Impact Severity

## Lesson Objectives

A Kafka system can emit thousands of metrics, yet operations teams only need alerts when reliable signals show that a service or data flow is impacted, or is about to cross a safety threshold requiring intervention. Good alerting starts from symptoms experienced by users or pipelines, identifies the scope and severity of impact, and provides signals to find the root cause along with a clear next action.

After this lesson, you will be able to:

- Distinguish symptoms, causes, leading indicators, and actual incidents.
- Design alerts based on SLIs/SLOs, error budgets, and impact severity.
- Choose alert thresholds using baselines, sustained duration, and degradation rate.
- Build an alert suite for Kafka brokers, replication, producers, consumers, Connect, and Streams.
- Write Prometheus alert rules with appropriate labels, descriptions, runbooks, and `for` durations.
- Use Alertmanager to group, route, silence, and inhibit alerts.
- Distinguish alerts requiring immediate paging from alerts suited for tickets or observation.
- Write runbooks enabling on-call responders to assess impact, inspect causes, and restore service.
- Test alerts, reduce false positives, measure alert quality, and improve post-incident.

## 1. Why Alert on Symptoms?

Kafka spans many interconnected components: producers send records, brokers store logs and replicate, consumers read records, consumer groups assign partitions, Kafka Connect integrates external systems, and Kafka Streams processes data. A fault in one component can trigger abnormal metrics across many others.

For instance, slow consumer processing can raise lag, reduce fetch requests, increase in-flight records, grow consumer heap usage, and overload a downstream database. Paging on every single metric floods on-call engineers with dozens of alerts for one incident. Looking only at assumed cause metrics can miss the real symptom: orders are not being processed on time.

Symptom-driven alert design answers three questions upfront:

1. Which service or data flow is being impacted?
2. How severe is the impact and is immediate intervention required?
3. Which signals should on-call inspect to identify the cause and take action?

### 1.1. Symptoms, Causes, and Leading Indicators

| Signal Type | Question | Kafka Examples | How to Use |
|---|---|---|---|
| Symptom | What is broken for the service? | Critical events missed processing SLA; publishes failing; consumer lag high enough to delay data | Prioritize as primary alerts and page based on impact |
| Cause | What might be causing the symptom? | Broker disk nearly full, slow replica fetches, failing consumer handler, long GC pauses | Provide context and diagnostic alerts; page only when clear urgent action exists |
| Leading indicator | What shows risk is approaching? | Rapid disk growth, falling request handler idle, continuous ISR shrinks, rising producer buffer wait | Warn owning teams early while time remains to act before impact |
| Post-incident evidence | What confirms an incident occurred? | Task `FAILED`, broker target `DOWN`, record age breaching SLA, offline replicas | Use for confirmation, scoping, and investigation |

One metric can be a symptom in one system yet merely a cause in another. For example, consumer lag is a symptom for a service needing 30-second event processing, yet a diagnostic signal when evaluating broker health.

### 1.2. An Alert Is Not a Dashboard

Dashboards support exploration and trend monitoring. Alerts must indicate a condition requiring action. A panel showing 70% CPU does not necessarily warrant a page; a CPU alert is meaningful only when sustained CPU saturation degrades request latency or throughput, or when very little headroom remains ahead of a known workload.

A good alert has:

- A data-verifiable condition.
- Clear target and scope: cluster, broker, topic, consumer group, or connector.
- Severity grounded in impact.
- Appropriate confirmation window (`for`) to filter brief spikes.
- Description stating what is happening, since when, and where.
- Links to dashboards and runbooks with concrete verification/action steps.
- An owner or routing target.

If the recipient does not know what to do after reading an alert, that alert is incomplete.

## 2. Design Model: SLI, SLO, and Error Budget

An SLI (Service Level Indicator) measures an aspect of service quality users care about. An SLO (Service Level Objective) sets a target for that SLI over a time window. An error budget is the allowed deviation before the service breaches its SLO.

For event streaming, do not measure only whether brokers are alive. A cluster can answer TCP health checks normally while the pipeline still fails SLAs due to delayed consumers or business-logic failures.

### 2.1. Common SLIs for Kafka Pipelines

| SLI | Suggested Measurement | What Users Perceive |
|---|---|---|
| Publish success ratio | Successful publishes / total requested publishes | Can producers send events successfully? |
| Publish latency | p95/p99 time from application send to broker acknowledgment | Are events accepted promptly? |
| Processing freshness | Event age at processing time or time from publish to processing | Is data fresh enough to use? |
| Processing success ratio | Successfully processed events / total eligible events | Is the pipeline completing its work? |
| Consumer backlog | Unprocessed record count and/or oldest record age | Is there a backlog threatening SLAs? |
| Data correctness | Ratio of valid events neither lost nor duplicated beyond allowed semantics | Are business outcomes accurate? |
| Connector delivery | Ratio of source/sink records delivered successfully | Does data reach external systems? |

Not all SLIs come from broker JMX. Publish success and processing success usually require application-level metrics; processing freshness needs event timestamps or processing timestamps; data correctness may need reconciliation or business metrics.

### 2.2. Choosing Verifiable SLOs

Illustrative example for an orders pipeline:

- 99.9% of `OrderCreated` events are published successfully in every 30-day window.
- 99% of events are processed by consumers within 60 seconds of publish time.
- Permanent processing failure rate is below 0.1% of eligible events.
- Zero event loss on critical data flows, verified by business ID reconciliation.

Numbers must derive from consumer/downstream contracts and measured system capacity. Never copy example numbers as blanket SLAs for every topic.

### 2.3. Error Budgets and Burn Rate

With a 99.9% availability SLO, the error budget ratio is 0.1% (0.001). If during a measurement window the error ratio is 0.0144 (1.44%), the burn rate is:

\[
\text{burn rate}=\frac{\text{observed error ratio}}{\text{allowed error ratio}}
\]

For instance, a burn rate of 14.4 means the service consumes its error budget 14.4 times faster than allowed. At that pace, the error budget will be exhausted rapidly.

Multi-window alerts combine short and long windows to catch both severe spikes and sustained degradation. Example policy:

| Level | Long Window | Short Window | Example Burn Rate | Purpose |
|---|---|---|---:|---|
| Fast page | 1 hour | 5 minutes | 14.4 | Detect severe ongoing failures |
| Sustained page | 6 hours | 30 minutes | 6 | Detect continuous degradation with smaller spikes |
| Ticket/investigate | 3 days | 6 hours | 1 | Track longer-term budget consumption |

Page only when the paired multi-window conditions both trigger, avoiding noise from one brief short window. Choose windows based on SLO period, event frequency, and team response time.

### 2.4. Measuring Freshness Beats Offset Lag Alone

Offset lag is the difference between log end and the consumer's processed/committed position as defined by the exporter. It does not directly tell you how many seconds an event has waited.

For example:

- Topic A receives 100,000 records/second; a lag of 10,000 records equals roughly 100 ms.
- Topic B receives 1 record/minute; a lag of 10 records equals 10 minutes.

For time-sensitive pipelines, measure the age of the oldest unprocessed record or publish-to-process latency. Combine lag, input rate, processing rate, and event age to assess backlogs.

## 3. Classifying Impact and Severity

Severity reflects business impact and urgency of response, not merely metric magnitude. High broker CPU may be benign if there is zero impact; a 2-minute delay on a critical topic can be critical even with healthy brokers.

### 3.1. Sample Alert Severity Tiers

| Tier | Meaning | Handling Channel | Examples |
|---|---|---|---|
| SEV1 / Critical | Critical service down or vital data lost/severely delayed; immediate response required | Page on-call, incident channel, incident commander | Loss of KRaft quorum, multiple brokers unavailable, widespread critical-path publish/consume failures |
| SEV2 / High | Partial functionality or customer subset clearly impacted; urgent handling within shift | Page owner/on-call, continuous tracking | Sustained under-min-ISR on critical topics, consumer freshness breaching SLA, critical sink connector `FAILED` |
| SEV3 / Warning | Limited-scope risk or degradation; handle during business hours | Ticket/alert chat with owner | Short-lived ISR shrink spike, task retrying heavily with stable backlog |
| SEV4 / Info | Operational information or trend to watch | Dashboard/log, periodic ticket if needed | Scheduled broker restart, maintenance rebalance, baseline shift |

Severity names in Prometheus can be `critical`, `warning`, `info`. Map them consistently to your organization's SEV1–SEV4 workflow; avoid using identical terms with different meanings across tools.

### 3.2. Four Factors Determining Severity

1. **Scope:** one partition, one topic, one consumer group, one broker, or the whole cluster?
2. **Criticality:** is the workload payments, orders, and risk controls, or secondary telemetry?
3. **Duration/trend:** how long has impact lasted, and is it accelerating?
4. **Recoverability:** can failover, retries, replays, or safe manual intervention recover it?

For example, an offline replica on an RF=3 topic may be a warning while leader and min ISR remain healthy. On an RF=1 topic or when an offline replica breaks read/write availability, severity is far higher.

### 3.3. Page, Ticket, or Dashboard?

| Notification Type | When to Use | Requirements |
|---|---|---|
| Page | Impact is occurring or imminent shortly; requires immediate human response | On-call owner, runbook, severity, deduplication |
| Ticket | Needs attention without waking on-call | Owner, deadline, context, and closing criteria |
| Chat notification | Updates or non-urgent alerts; never replaces paging for high SEV | Right team channel, no spam |
| Dashboard only | Trend observation metrics with no immediate action | Clear panel and baseline |

Do not page merely because CPU, heap, or lag crossed a number without proven impact or imminent actionable risk.

## 4. Principles for Writing Alert Rules

### 4.1. Alerts Must State an Actionable Condition

Alert names should state the symptom and subject, for example:

- `KafkaCriticalTopicFreshnessSLOViolation`
- `KafkaUnderMinIsrPartitions`
- `KafkaBrokerExporterUnavailable`
- `KafkaConnectCriticalSinkTaskFailed`
- `KafkaStreamsProcessingLatencyHigh`

Avoid vague names like `KafkaBad`, `HighMetric`, or `SomethingWrong`.

### 4.2. Base Thresholds on Baselines and SLAs

No single threshold suits every cluster. Before setting thresholds:

1. Collect baselines during peak and off-peak hours.
2. Identify the threshold where SLIs begin degrading.
3. Account for normal variance and maintenance schedules.
4. Set `for` duration matching natural recovery windows.
5. Validate thresholds against historical data or staging.
6. Document the rationale and owner for each threshold.

For example, `UnderReplicatedPartitions > 0 for 5m` is a common starting threshold, though clusters with many partitions and frequent rolling maintenance may require different policies. On critical topics, alert earlier when ISR drops below min ISR.

### 4.3. Use `for` to Filter Brief Spikes

`for` requires an expression to remain true for a duration before the alert transitions to firing. It prevents paging on multi-second spikes or single anomalous scrapes.

Do not set `for` too long when incidents demand prompt action. A down broker target might use 1–2 minutes confirmation; event freshness already breaching a 10-minute SLA may need immediate alerting once confirmed.

### 4.4. Hysteresis and Recovery

A metric oscillating around a threshold causes alert flapping (firing/resolved repeatedly). You can:

- Use separate trigger and recovery thresholds where hysteresis is supported.
- Use `for` and appropriate averaging windows.
- Use `keep_firing_for` if supported by your Prometheus version and semantics fit.
- Avoid expressions sensitive to single samples.

Do not delay critical alerts just to reduce noise. Fix the cause of oscillation or choose a steadier signal.

### 4.5. Stable Labels, Useful Annotations

Labels identify and route alerts. Include `service`, `cluster`, `severity`, `team`, `alertname`, and `instance`/`broker_id` when appropriate. Never place high-cardinality values like exception messages, record keys, user IDs, or request IDs in labels.

Annotations should include:

- `summary`: one-sentence symptom description.
- `description`: current metric value, threshold, scope, and timing.
- `runbook_url`: link to the remediation guide.
- `dashboard_url`: linked dashboard.
- `impact`: expected impact or threatened SLO.

Never embed full logs or stack traces in annotations. Link to original data sources to keep alert payloads compact.

## 5. Alerts for Kafka Brokers and Clusters

Broker alerts should cover availability, request handling, host resources, and replication health. A broker losing its metrics endpoint does not necessarily mean the broker itself is down; cross-check Kafka protocol health, process health, and exporter health.

### 5.1. Unable to Scrape Broker Metrics

Symptom: Prometheus cannot scrape the JMX Exporter endpoint. Causes can include a stopped broker, failed exporter startup, network/firewall issues, or misconfigured service discovery.

```yaml
groups:
  - name: kafka-exporter-health
    rules:
      - alert: KafkaBrokerMetricsEndpointDown
        expr: up{job="kafka-brokers"} == 0
        for: 2m
        labels:
          severity: warning
          service: kafka
          team: platform
        annotations:
          summary: "Unable to scrape Kafka broker metrics endpoint"
          description: "Prometheus failed to scrape {{ $labels.instance }} for at least 2 minutes. Verify process, exporter, port, and network."
          runbook_url: "https://runbooks.example.invalid/kafka/exporter-down"
```

This alerts on the telemetry path. If scraping fails, other JMX metrics vanish too; do not automatically conclude the broker stopped serving traffic. Combine with synthetic Kafka clients or broker health probes to verify availability.

`up == 0` detects only targets discovered by Prometheus that fail scrapes. If a broker disappears completely from service discovery, its `up` series disappears rather than reporting 0. To detect vanished brokers, compare active target counts against expected inventory or use an expected broker count/cluster membership metric.

### 5.2. Under-Replicated Partitions

Symptom: partitions lack sufficient synchronized replicas. This reduces redundancy and foreshadows availability loss if additional replicas/brokers fail.

```yaml
      - alert: KafkaUnderReplicatedPartitions
        expr: kafka_server_replica_manager_underreplicatedpartitions > 0
        for: 5m
        labels:
          severity: warning
          service: kafka
          team: platform
        annotations:
          summary: "Kafka has partitions with insufficient synchronized replicas"
          description: "Broker {{ $labels.instance }} reports {{ $value }} under-replicated partitions. Check ISR, replica fetchers, disk, and network."
          runbook_url: "https://runbooks.example.invalid/kafka/under-replicated"
```

Custom metric names must match JMX Exporter rules. If metrics are emitted per broker reporting local counts, avoid `sum` which can double-count; use `max` or per-broker/cluster queries aligned with semantics.

### 5.3. Partitions Below Min ISR

Symptom: ISR count falls below `min.insync.replicas`. Producers using `acks=all` cannot write records while ISR fails the threshold.

```yaml
      - alert: KafkaUnderMinIsrPartitions
        expr: kafka_server_replica_manager_underminisrpartitioncount > 0
        for: 1m
        labels:
          severity: critical
          service: kafka
          team: platform
        annotations:
          summary: "Kafka partitions fell below min ISR"
          description: "Broker {{ $labels.instance }} reports {{ $value }} partitions below min ISR. Check write availability and replica health."
          runbook_url: "https://runbooks.example.invalid/kafka/under-min-isr"
```

The name `kafka_server_replica_manager_underminisrpartitioncount` is an example based on a custom JMX Exporter rule. Confirm the exact name in `/metrics` before deploying to production. This condition is generally more urgent than ordinary under-replication.

### 5.4. Rising Broker Request Latency

Symptom: Produce/Fetch request latency climbs, driving up producer send latency and consumer fetch latency. Causes include disk I/O, network, request queues, GC, or broker saturation.

```yaml
      - alert: KafkaProduceRequestP99High
        expr: kafka_network_request_total_time_ms_p99{request="Produce"} > 500
        for: 5m
        labels:
          severity: warning
          service: kafka
          team: platform
        annotations:
          summary: "Produce request p99 latency is elevated"
          description: "Produce p99 on {{ $labels.instance }} is {{ $value }} ms. Check request queues, disk, network, and GC."
          runbook_url: "https://runbooks.example.invalid/kafka/request-latency"
```

The 500 ms threshold is an example. If p99 is calculated per broker, do not average broker p99 values to compute a cluster-wide percentile.

### 5.5. Request Handlers or Network Processors Near Saturation

Sustained low idle ratios indicate saturation. Page only when request queues/latency or throughput are also impacted, unless baselines prove low idleness alone represents imminent risk.

```promql
kafka_server_request_handler_avg_idle_ratio < 0.1
```

Pair with `kafka_network_processor_avg_idle_ratio`, request queue time, and CPU. If handler idle is low while request latency remains healthy, the workload may simply be utilizing resources efficiently without impact.

### 5.6. Disk Nearly Full

Disk usage usually comes from node exporter or platform agents rather than Kafka JMX alone. Alert on projected time-to-fill, not solely current percentage.

```promql
100 *
  (node_filesystem_size_bytes{mountpoint="/var/lib/kafka"}
   - node_filesystem_avail_bytes{mountpoint="/var/lib/kafka"})
  / node_filesystem_size_bytes{mountpoint="/var/lib/kafka"} > 85
```

An early alert can use disk growth rate to estimate time until full. Ensure queries filter to actual Kafka data filesystems, exclude virtual filesystems, and normalize mount labels.

### 5.7. JVM Heap and GC Pressure

Persistently high heap usage, rising GC time, and climbing request latency occurring together form a stronger signal than heap usage alone.

```promql
100 * jvm_memory_heap_used_bytes / jvm_memory_heap_max_bytes > 85
```

Use a 10-minute `for` duration as an example. Base thresholds on heap sizing, GC collector, workload, and container limits. Check GC logs, process RSS, direct/native memory, and page cache before increasing heap.

### 5.8. KRaft Quorum and Controller Health

In KRaft mode, the controller quorum governs metadata. Losing quorum or prolonged controller leader elections can disrupt metadata updates, partition leadership, and cluster operations.

JMX/Raft metrics vary by Kafka version and node role. Use the quorum/controller metrics exposed by your version alongside `kafka-metadata-quorum.sh` to verify leader, voters, and lag. Never copy ZooKeeper-mode rules to KRaft.

Alerts should detect:

- Missing quorum leader beyond threshold duration.
- Rising voter lag or failure to keep up with the high watermark.
- Repeated leader elections.
- Unresponsive controller processes.

Confirm alerts in this group using JMX, CLI, and controller logs; one metric alone is insufficient to conclude quorum loss.

## 6. Alerts for Producers

Producers can fail even when brokers are healthy: serialization errors, authorization errors, stale metadata, timeouts, buffer exhaustion, or unstable downstream networks.

### 6.1. Publish Error Ratio

Prefer application-layer metrics: successful vs. failed sends per topic or business flow. Broker `FailedProduceRequestsPerSec` shows only broker request failures and misses serialization failures before requests ever leave the client.

Example expression when the application emits counters:

```promql
sum by (service, topic) (rate(app_kafka_producer_send_errors_total[5m]))
/
clamp_min(
  sum by (service, topic) (
    rate(app_kafka_producer_send_errors_total[5m])
    + rate(app_kafka_producer_send_success_total[5m])
  ),
  1
)
```

Alert on error ratio only with sufficient request volume. At low traffic, a single error can spike the ratio to 100%; combine with absolute error counts, SLO, and event criticality.

### 6.2. Producer Retries and Request Latency

Rising retries can signal slow brokers/networks or transient errors. Retries do not automatically mean publish failure; producers can retry and succeed. Alerts should combine:

- Continuously rising retry rate.
- Send latency p95/p99 breaching SLO.
- Rising error ratio or timeouts.
- Rising bufferpool wait ratio/time.

If only retries increase while publish success and latency remain within SLO, issue a warning/ticket instead of paging.

### 6.3. Producer Buffer Exhaustion

Producers waiting long on buffers experience rising callback/send latency and eventual timeouts if buffers fail to free up. Monitor `bufferpool-wait-time`, `buffer-available-bytes`, and `bufferpool-wait-ratio` depending on client version. Distinguish a producer slowed by heavy serialization from one experiencing broker/network backpressure.

### 6.4. Schema/Serialization Errors

If a producer fails to serialize records due to schema incompatibility or bad data, brokers may observe zero failed requests. This is an application-level alert. Route these failures to schema/data contract owners rather than paging the broker team.

## 7. Alerts for Consumers and Consumer Groups

Consumer alerts must combine backlog, event age, processing rate, error rate, and rebalances. A few minutes of rising lag can be normal during traffic bursts if consumers are catching up.

### 7.1. Rising Consumer Lag

```promql
max by (cluster, group, topic) (kafka_consumergroup_lag) > 10000
```

Metric names depend on the exporter; this example is not a standard built-in JMX metric on every Kafka client. Select a reliable lag source and document whether it measures committed offsets or another position.

To avoid false alerts:

- Alert only on groups/topics belonging to monitored workloads.
- Verify the group has active consumers and valid subscriptions.
- Pair lag with input rate and processing rate.
- Use event age to measure time-based SLAs.
- Use `for` to ignore self-recovering burst backlogs.

### 7.2. Event Age Exceeding SLA

Applications can emit a gauge `app_kafka_oldest_unprocessed_event_age_seconds` or a publish-to-process latency histogram. Example:

```yaml
      - alert: KafkaCriticalConsumerFreshnessSLOViolation
        expr: app_kafka_oldest_unprocessed_event_age_seconds{criticality="high"} > 60
        for: 2m
        labels:
          severity: critical
          service: kafka-consumer
          team: orders
        annotations:
          summary: "Critical events are being processed late"
          description: "Unprocessed event age for {{ $labels.consumer_group }} on {{ $labels.topic }} exceeded 60 seconds. Check lag, processing rate, and handler errors."
          runbook_url: "https://runbooks.example.invalid/kafka/consumer-freshness"
```

Anchor timestamps to synchronized clocks. A metric measuring only the age of the last processed event is not equivalent to the oldest pending record's age; define metrics unambiguously.

### 7.3. Processing Errors and Retry Loops

Track failed records, retry counts, DLT/DLQ counts, and processing success ratios. Alert per topic/group and normalized error category. A handler repeatedly failing on a permanently invalid payload can stall a partition under unbounded retries.

Do not alert on total exception counts if exceptions represent expected, handled business rejections. Use error classification and outcome labels like `success`, `retryable`, and `permanent_failure`.

### 7.4. Abnormal Rebalance Increases

Continuous rebalances disrupt consumption and drive up lag. Causes include member restarts, heartbeat/session timeouts, `max.poll.interval.ms` breaches, network instability, or deployments.

Pair rebalance rate with:

- Active member count and partition assignments.
- Consumer process restart count.
- Time between polls / max poll interval.
- Processing duration and GC pauses.
- Lag/event age.

A rebalance during a rolling deployment is not automatically an incident. Alert when frequency exceeds baseline and impacts freshness/throughput.

### 7.5. Consumer Stopped Processing Records

If input rate > 0 while processing success rate = 0 for a sustained period, that is a strong symptom. Handle zero-traffic periods properly: `rate()` can legitimately be 0. Use heartbeat/last-successful-process timestamps and expected traffic windows.

## 8. Alerts for Kafka Connect

Connect comprises workers, connectors, and tasks. A worker can stay alive while a task enters `FAILED`, halting source/sink delivery for part of the data.

### 8.1. Task `FAILED`

Symptom: connector/task enters `FAILED` state. Connect's REST API reports detailed statuses; JMX metrics can supplement error rates, record rates, and task counts. Exact metrics depend on runtime/plugin/version.

Task failure alerts should carry `connector`, `task`, `worker`, and connector owner. Never put stack traces or exception messages into labels.

### 8.2. Source Connector Not Polling or Sink Connector Not Writing

Source connector: poll rate is 0 while the source system holds data and polling schedule expects activity. Sink connector: records consumed rise while records sent/committed stall, or task errors rise.

A source connector with genuinely empty source data is not an incident. Use expected input metrics or source heartbeats to distinguish valid idle periods from hung tasks.

### 8.3. Rising Dead-Letter Queue Volume

Rising DLQ rates indicate schema mismatches, invalid payloads, or downstream rejections. Severity depends on ratio, absolute volume, and data criticality. A DLQ spike on payments requires different handling than non-critical telemetry.

### 8.4. Worker Imbalance and Restart Loops

Track worker count, connector/task placement, task restarts, and rebalances. A task caught in a restart loop can deliver near-zero throughput while periodically showing `RUNNING`. Alerts should catch restart rates and cumulative non-active time.

## 9. Alerts for Kafka Streams

Kafka Streams requires monitoring both processing and state restoration. A live application process does not guarantee every task is processing normally.

### 9.1. Threads/Tasks Not in `RUNNING` State

Monitor application thread states, task assignments, and task migrations. Alert when threads die or tasks remain unassigned beyond normal rebalance windows.

### 9.2. Processing Latency and Throughput

Alert when process latency p95/p99 breaches SLO or input rate persistently exceeds output rate, driving up event age. Never rely solely on low throughput since inputs may simply be idle.

### 9.3. Slow State Restoration

When instances restart or tasks migrate, state stores may need to restore from changelogs. Slow restoration delays when tasks resume serving traffic. Monitor restore rate, restore latency, standby lag, and duration tasks remain in `RESTORING`.

### 9.4. Punctuation / Stream-Time and Late Records

For event-time topologies, stalled watermarks/stream-time or rising late records can skew windowed aggregations. Emit business metrics tracking event lateness and records dropped/side-output per policy. Do not treat all late events as errors; compare against grace periods and data contracts.

## 10. Correlation: Linking Alerts to Avoid Multiple Pages per Incident

A single full broker disk can simultaneously cause:

- High disk usage.
- High Produce request latency.
- Under-replicated partitions.
- Rising consumer lag.
- Breached processing freshness.

This is one root incident manifesting across multiple symptoms. Alertmanager grouping/inhibition and incident workflows should present responders with the impact and diagnostic context rather than flooding them with independent pages.

### 10.1. Parent Symptoms and Diagnostic Alerts

| Parent Alert | Potentially Related Diagnostic Alerts |
|---|---|
| Consumer freshness SLO violation | Consumer lag, rebalances, processing errors, broker fetch latency |
| Publish success SLO violation | Produce request failures, broker unavailable, producer buffer wait, auth/schema errors |
| Replication safety degraded | Under-replicated, under-min-ISR, disk/network saturation, broker down |
| Connect delivery stopped | Task `FAILED`, source poll stalled, sink retries/errors, REST API unavailable |
| Streams processing stalled | Thread/task not running, slow state restore, RocksDB/GC pressure |

Parent alerts typically page based on impact. Diagnostic alerts can be grouped into the same notification or routed solely to the infrastructure team.

### 10.2. Alertmanager Grouping

Minimal example configuration:

```yaml
route:
  receiver: platform-chat
  group_by: [alertname, cluster, service]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: platform-pager
      group_wait: 10s
      repeat_interval: 30m
      continue: true
    - matchers:
        - team="orders"
      receiver: orders-oncall

receivers:
  - name: platform-chat
  - name: platform-pager
  - name: orders-oncall
```

Receiver names are placeholders; real configurations integrate contact points, webhooks, or paging services. Verify route ordering, `continue`, and matchers against your Alertmanager version.

Subsequent `- alert:` snippets in this lesson are additional rule entries under `groups[].rules[]`; when deploying, merge them into a complete rules file rather than placing them at the YAML root.

### 10.3. Inhibition

Inhibition suppresses lower-severity notifications when a higher-severity alert in the same scope is already firing. For example, a broker-down alert can inhibit secondary request latency alerts for that exact broker.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="KafkaBrokerUnavailable"
      - severity="critical"
    target_matchers:
      - service="kafka"
      - severity="warning"
    equal: [cluster, instance]
```

Inhibition rules must specify tight `equal` labels to suppress alerts only for the same subject. Overly broad scopes risk hiding alerts from another healthy broker.

### 10.4. Silences Are Not a Fix for Bad Alerts

Silences fit time-bounded maintenance, active incidents, or alerts intentionally muted for a finite window. Every silence needs an owner, reason, and expiration. Never create indefinite silences to hide false positives; fix the rule or underlying metric instead.

## 11. Runbooks for Kafka Alerts

Runbooks turn alerts into repeatable procedures. Each runbook should specify:

1. Alert meaning and firing condition.
2. Potential impact on producers, consumers, and data.
3. Dashboards, metrics, logs, and CLI commands to open.
4. Steps to determine scope.
5. Common causes and how to distinguish them.
6. Safe mitigation actions.
7. Recovery verification criteria.
8. When to escalate and which team owns escalation.
9. Restricted actions or actions requiring approval.

### 11.1. Runbook: Under-Replicated Partitions

**Goal:** restore redundancy and determine why replicas fell behind.

**Step 1 — Scope the impact**

- Check under-replicated counts by broker and cluster.
- Identify affected topics/partitions using Kafka admin tools.
- Check leaders, replica assignments, ISR, and min ISR.
- Check whether planned maintenance or rolling restarts are underway.

**Step 2 — Check causes**

- Are replica brokers running and reachable?
- Are disks full, high-latency, or experiencing I/O errors?
- Is inter-broker networking suffering packet loss or bandwidth saturation?
- Are replica fetchers congested or throttled?
- Are GC pauses or CPU starving fetch progress?
- Is there partition skew or an overloaded broker?

**Step 3 — Mitigate**

- Recover failed brokers or disks/networks per infrastructure runbooks.
- Shed non-essential load if brokers are saturated.
- Confirm replicas can catch up and ISR expands.
- Never lower replication factor or min ISR arbitrarily just to clear the alert.

**Step 4 — Verify recovery**

- Under-replicated and under-min-ISR return to 0.
- ISR remains steady over an observation window.
- Produce success/latency and consumer freshness return to SLO.
- No new offline replicas appear.

### 11.2. Runbook: Consumer Freshness / Lag

**Goal:** restore event processing times and ensure backlogs stop growing.

**Step 1 — Scope the impact**

- Identify affected group, topic, partitions, and criticality.
- Check oldest event age, lag, input rate, and processing rate.
- Check member count, assignments, and recent rebalances.
- Verify whether consumers are active or sitting without partition assignments.

**Step 2 — Locate bottlenecks**

- Are handlers hitting exceptions, retry loops, or rising DLT volume?
- Are downstream databases/APIs showing high latency or rate limits?
- Are consumer CPU, GC, heap, or threads saturated?
- Are hot keys or uneven partition key distributions present?
- Are broker fetch latency or network degraded?
- Were there recent deployments, rebalances, or config changes near onset?

**Step 3 — Mitigate**

- Recover downstream dependencies or adjust rate limits with their owners.
- Fix handler bugs and poison messages per policy.
- Scale consumer instances only if partition parallelism, downstream capacity, and ordering permit.
- Increase partition counts only after evaluating key ordering, storage, broker capacity, and migration impact.
- Never reset offsets to `latest` just to zero out lag without an approved business decision to skip data.

**Step 4 — Verify recovery**

- Processing rate stays above input rate long enough for backlog to shrink.
- Oldest event age returns within SLA.
- Error/retry/DLQ rates return to baseline.
- Consumer group stays stable without continuous rebalances.
- Reconcile business events if duplicates or missing records are possible.

### 11.3. Runbook: Producer Publish Failures

- Identify affected service/topic and actual error rate.
- Classify errors: serialization, authorization, timeout, broker unavailable, quota, or schema.
- Compare producer send latency/retries/buffer wait against broker Produce request latency.
- Check metadata, DNS, TLS/SASL, and ACLs.
- Verify producer callback/error handling; never assume a timeout guarantees the record was not written.
- Resume publishing with idempotency keys and check for duplicates if replaying.
- Verify publish success ratio and end-to-end freshness return to SLO.

### 11.4. Runbook: Connect Task `FAILED`

- Call the Connect REST API for connector/task status and hosting worker.
- Inspect task trace/logs, connector plugin version, and recent config changes.
- Verify source/sink credentials, schemas, network, and downstream quotas.
- Check retries/DLQ and record errors per policy.
- Restart the task only after identifying the cause or following approved procedures.
- Confirm task is `RUNNING`, throughput recovers, and sink/source offsets advance.

## 12. Incident Handling Workflow

### 12.1. Initial Triage

Upon receiving a page:

1. Confirm the alert is firing and note when it started.
2. Identify the service, cluster, topic/group/connector, and owner.
3. Assess impact: publish, consume, freshness, data correctness, or availability.
4. Assess scope: one partition/broker or the entire pipeline.
5. Check concurrent parent and diagnostic alerts.
6. Open linked runbooks and dashboards.
7. Log timeline, decisions, and who executes actions.

### 12.2. Mitigate First, Root Cause Second

During user-impacting incidents, prioritize restoring SLIs via safe, runbook-documented actions. Avoid wide-impact data or config mutations solely to silence alerts.

Examples:

- If a sink database is slow, coordinate with database owners and throttle ingress; never skip offsets arbitrarily.
- If a broker disk fails, follow broker/disk runbooks and verify replication; never shrink RF to make the cluster look green.
- If poison messages stall a partition, apply designed DLT/retry policies while preserving data for inspection.

### 12.3. Verify Recovery

An alert resolving does not automatically prove the service recovered. Verify SLIs, event age, backlogs, error rates, replication, and business outcomes. For data incidents, perform controlled reconciliation or replay.

### 12.4. Post-Incident Review

After the incident, document:

- Timeline and impact scope.
- Breached SLIs/SLOs and error budget consumed.
- Initial trigger and verified root cause.
- Which alerts caught the issue accurately, fired falsely, or fired too late.
- Whether mitigation steps worked effectively.
- Gaps in monitoring, runbooks, or ownership.
- Action items, owners, and deadlines.

Reviews focus on improving systems and processes, not blaming on-call responders.

## 13. Reducing False Positives and Alert Fatigue

### 13.1. Causes of False Positives

- Arbitrary thresholds rather than baseline-backed values.
- Alerts lacking `for` firing on brief spikes.
- Counter resets on process restarts mishandled by rules.
- Queries aggregating wrong labels or double-counting brokers/partitions.
- Failing to exclude known maintenance windows or deployments.
- Idle consumer groups flagged as broken when lag/throughput is 0.
- Using offset lag instead of event age across workloads with vastly different throughput.
- Individual alerts firing per partition/client generating hundreds of notifications.

### 13.2. Reducing Noise Without Hiding Incidents

- Alert on symptom metrics tied to SLOs.
- Tune `for` durations and rate windows appropriately.
- Group by cluster/service/alertname.
- Inhibit secondary alerts when a parent incident is firing.
- Use allowlists for critical topics/groups.
- Apply time-bounded maintenance silences.
- Separate warning/ticket alerts from critical pages.
- Validate queries against historical data.

### 13.3. Measuring Alert Quality

Track alert operational metrics:

| Indicator | Meaning |
|---|---|
| Actionable alert ratio | Fraction of alerts leading to a useful action |
| False positive rate | Fraction of alerts firing with no actionable condition |
| Duplicate notification rate | Redundant notifications for the same incident |
| MTTD | Mean Time to Detect |
| MTTA | Mean Time to Acknowledge |
| MTTR | Mean Time to Recover |
| Alert-to-incident ratio | Fraction of alerts escalating to real incidents |
| Toil per week | Engineering time spent handling recurring alerts |

The goal is not minimizing alert counts at all costs. The goal is minimizing non-actionable alerts while catching impactful incidents early.

## 14. Testing Alerts Before Production

### 14.1. Testing Prometheus Rules

Validate syntax and rule evaluation with `promtool`:

```bash
promtool check rules kafka-alerts.yml
promtool test rules kafka-alerts-test.yml
```

Rule tests need sample fixtures for normal traffic, threshold breaches, counter resets, missing series, and varied labels. Verify transitions across pending, firing, and resolved states.

### 14.2. Testing Alertmanager Configuration

```bash
amtool check-config alertmanager.yml
```

Verify routes/matchers, receivers, grouping, inhibition, and templates. Use a test environment or mock receiver to confirm notifications reach the intended team.

### 14.3. Staging Scenario Tests

| Scenario | Expected Outcome |
|---|---|
| Stop one exporter endpoint | Telemetry alert fires; do not misclassify whole broker as down if other probes stay healthy |
| Induce controlled replica lag | Under-replicated alert fires after `for` |
| Simulate slow consumer | Lag/event age rises; alert fires per criticality and SLO |
| Inject retryable handler errors | Retry/error metrics climb; DLQ policy behaves properly |
| Stop a Connect task | Task-failed alert routes to connector owner |
| Increase Streams processing latency | Processing latency/freshness alert fires |
| Restart a broker in maintenance | Alerts group/silence properly without unexpected noise |
| Recover all components | Alerts resolve and SLIs return to baseline |

Run fault injection only in staging or approved test environments. Never drop brokers, disks, or partitions in production just to test alerts.

### 14.4. Verifying End-to-End Notification Delivery

Do not stop once Prometheus shows an alert firing. Verify:

- Alertmanager receives the alert.
- Routing selects the right receiver.
- Grouping/inhibition behave as expected.
- Notifications contain summary, scope, severity, and runbook.
- On-call responders can open linked dashboards/runbooks.
- Recovery notifications are sent or tickets close properly.

## 15. Team Alert Governance Conventions

### 15.1. Ownership

Every alert needs an owning team. Typically, the Kafka platform team owns brokers/quorum/replication; application teams own producer/consumer SLIs and business processing; the integration team owns Connect connectors; the data platform team may own schemas/data contracts.

When an alert spans teams, designate one primary owner to coordinate and dependency owners to support.

### 15.2. Version Control

Store Prometheus rules, Alertmanager routes, and runbooks in Git. Each change should include:

- Rationale and affected SLIs/impact.
- New query/threshold and supporting baseline.
- Owner, severity, and route.
- Test fixtures or test results.
- Dashboard/runbook links.
- Rollback plan.

### 15.3. Periodic Reviews

After each incident and periodically (e.g., monthly/quarterly):

- Review alerts that never fired over long spans to confirm they are still needed.
- Review alerts that fired repeatedly with no action taken.
- Verify runbooks still match current Kafka/Prometheus versions.
- Verify owners and receivers remain active.
- Re-evaluate SLOs/thresholds as workloads evolve.
- Remove or merge redundant alerts once confirmed no coverage is lost.

## 16. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Approach |
|---|---|---|
| Page on every metric crossing a threshold | Alert fatigue, missed critical incidents | Page on symptoms/SLOs; keep cause metrics as context |
| Alert only on broker UP/DOWN | Blind to pipeline delays or event errors while brokers stay up | Add publish, processing freshness, and correctness SLIs |
| Treat consumer lag as event age | Wrong thresholds across different throughput workloads | Measure oldest event age / publish-to-process latency |
| Page on CPU/heap spikes alone | High false-positive rate | Correlate saturation with latency/throughput/GC impact |
| Set `for` too short | Brief spikes trigger pages | Match duration to SLOs and natural recovery |
| Set `for` too long | Delayed incident detection | Use multi-window alerts and impact-based severity |
| `sum` under-replicated metrics across all brokers | Can double-count partitions | Understand metric scope and aggregate properly |
| Labels with exceptions, record keys, or request IDs | Cardinality explosion and data leaks | Restrict labels to bounded sets |
| Alerts without owner/runbook | Responders don't know who owns or how to act | Require owner, runbook, and dashboard links |
| Indefinite silences | Masks recurring outages | Require reason, owner, and expiry on silences |
| Reset consumer offsets to clear lag | Can silently skip business data | Fix bottlenecks; replay via approved workflow |
| Repeatedly restart tasks/brokers to clear alerts | Triggers extra rebalances, duplicates, or outages | Find root cause, mitigate safely, and verify recovery |
| Test only Prometheus expressions | Notifications may miss intended recipients | Test Alertmanager routing and end-to-end delivery |
| Close incidents as soon as alert resolves | Data may still remain unprocessed or inconsistent | Verify SLIs, backlog drain, and business reconciliation |

## 17. Production Checklist

- Primary alerts tie to SLIs/SLOs or clearly actionable risks.
- Every alert distinguishes symptom, cause, and leading indicator.
- Severity reflects impact, scope, duration, and recoverability.
- Thresholds are grounded in baselines/SLAs and documented.
- `for`/multi-window timing fits response requirements.
- Metrics and PromQL respect counter/gauge semantics, units, and labels.
- Consumer freshness does not rely solely on offset lag.
- Broker/replication/quorum alerts distinguish telemetry outages from service outages.
- Producer/consumer/Connect/Streams have application-impact alerts.
- Labels are stable with bounded cardinality.
- Annotations include summary, description, runbook, and dashboard.
- Every alert has an owner/team and route.
- Alertmanager grouping/inhibition scopes tightly without hiding peer broker issues.
- Silences carry owner, reason, and expiry.
- Runbooks cover triage, mitigation, recovery, and escalation.
- Prometheus rules pass `promtool` validation.
- Alertmanager configs pass `amtool` validation.
- Scenario tests verify pending/firing/resolved states and notification delivery.
- Process exists for reviewing false positives and alert fatigue.
- Incidents close only after SLIs and business data are verified healthy.

## 18. Self-Check Questions

1. How do symptoms, causes, and leading indicators differ?
2. Why does broker `UP` not prove an event pipeline meets its SLA?
3. How do SLIs, SLOs, and error budgets relate to alerting?
4. Burn rate equals observed error ratio divided by what quantity?
5. Why is consumer lag not synonymous with event age?
6. Which four factors should determine alert severity?
7. When should you page, file a ticket, or only display on a dashboard?
8. How does `for` reduce noise, and when can it delay detection?
9. Why does an alert need an owner, runbook, and dashboard link?
10. How do under-replicated and under-min-ISR differ in impact?
11. Why distinguish exporter `DOWN` from broker `DOWN`?
12. Do rising producer retries always mean publish failures?
13. How do you detect when consumer backlog threatens freshness SLOs?
14. Why does Connect worker `RUNNING` not guarantee every task is working?
15. How do Alertmanager grouping and inhibition differ?
16. When are silences appropriate and why must they expire?
17. What steps belong in an under-replicated partition runbook?
18. Why is an alert resolving insufficient to close a data incident?
19. What do `promtool test rules` and `amtool check-config` validate?
20. How do you measure alert quality and reduce alert fatigue?

## 19. References

- Prometheus — [Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- Prometheus — [Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- Prometheus — [Unit testing rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- Prometheus — [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- Prometheus — [Alerting overview](https://prometheus.io/docs/alerting/latest/overview/)
- Google SRE Workbook — [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- Google SRE Book — [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- Apache Kafka — [Monitoring](https://kafka.apache.org/documentation/#monitoring)
- Apache Kafka — [Operations and basic Kafka tools](https://kafka.apache.org/documentation/#operations)

## Conclusion

Effective alerting begins from the impact felt by producers, consumers, or end users; cause metrics help responders localize and recover. Define SLIs/SLOs for publishing, processing freshness, success, and correctness; assign severity by scope, criticality, duration, and recoverability. Prometheus rules need baseline-backed thresholds, `for` windows, stable labels, annotations, and runbooks. Alertmanager grouping/inhibition consolidates symptoms of a shared incident, while silences remain strictly time-bounded. Test both rules and notification paths, track false positives/actionability, and verify both SLIs and business data recovery before closing incidents.
