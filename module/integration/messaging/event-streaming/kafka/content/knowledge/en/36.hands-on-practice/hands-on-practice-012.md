# Evaluating Solutions with Tests, Dashboards, and Runbooks

A Kafka system is considered production-ready only when it both processes data accurately and meets performance targets while remaining operable during incidents. This hands-on lab guides you through evaluating an event streaming pipeline from producer to consumer using repeatable tests, broker and application observability dashboards, and runbooks for common operational scenarios.

You will define a measurement criteria suite, run baseline load tests, verify data correctness and resilience, interpret dashboard metrics, and rehearse several alerts. Thresholds in this guide are illustrative for structuring experiments; in real deployments, teams must set thresholds based on SLOs, expected load, cluster configuration, and business criticality.

## 1. Objectives and Evaluation Architecture

After completing this lab, you will be able to:

- Write a test plan with clear inputs, test conditions, measurements, and pass criteria.
- Measure throughput, latency, consumer lag, error rates, and data correctness.
- Distinguish producer, broker, consumer, and business application metrics.
- Build dashboards tracking cluster health, processing progress, and service quality.
- Define actionable alerts and write runbooks for each failure scenario.
- Evaluate before/after outcomes when changing partitions, batching, compression, or concurrency.

The sample stream uses topic `orders-evaluation`, a producer emitting order events, consumer group `order-projection-v1` updating a read model, and a monitoring stack collecting metrics from Kafka and the application.

```mermaid
flowchart LR
    P[Load generator / Producer] --> T[(Kafka topic\norders-evaluation)]
    T --> C[Consumer group\norder-projection-v1]
    C --> D[(Read model / DB)]
    P -. producer metrics .-> M[Prometheus]
    T -. broker and topic metrics .-> M
    C -. consumer and app metrics .-> M
    M --> G[Grafana dashboard]
    M --> A[Alert rules]
    A --> R[Runbook / On-call]
```

Layers to evaluate:

| Layer | Question to answer | Example measurements |
| --- | --- | --- |
| Producer | Is it sending enough events at the target rate and reliability? | Records/s, request latency, retries, error rate |
| Broker/topic | Is the cluster accepting and storing data steadily? | Bytes in/out, request handler idle, under-replicated partitions |
| Consumer | Is the group keeping up with the event stream? | Records consumed/s, lag, rebalances, commit latency |
| Target application | Are events processed accurately and promptly? | End-to-end latency, business errors, DB write duration |
| Operations | Are incidents detected and recovered within targets? | Alert duration, time to detect, time to recover |

## 2. Prepare the Environment and Test Data

Use a Kafka cluster dedicated to practice. A single-broker local environment suffices for functional and basic load testing. Replication/failover tests require a multi-broker cluster; replication fault tolerance cannot be concluded from a single broker.

Create a topic with six partitions:

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic orders-evaluation \
  --partitions 6 \
  --replication-factor 1
```

With a three-broker cluster, you can create a separate replication test topic with replication factor `3`. With `min.insync.replicas=2`, producers using `acks=all` succeed only when enough replicas remain in the ISR per broker conditions. Verify actual settings via `kafka-configs --describe` and `kafka-topics --describe`; do not apply multi-broker fault-tolerance configurations to a single local broker.

Pick a fixed group ID across all test runs, such as `order-projection-v1`. Record the Kafka broker/client versions, broker count, partition count, replication factor, `min.insync.replicas`, producer/consumer configs, message size, key count, machine specs, and target system state. If runs differ in environment or settings, results become hard to compare.

Generate test data with unique IDs and a realistic key distribution. If every record uses the same key, all records may land on a single partition and skew parallelism results. If business logic requires per-order ordering, use `orderId` as the key and verify ordering per key.

## 3. Build a Test Plan and Pass Criteria

Before running load, state the hypothesis to test. For example: with six partitions and three consumer instances, the system sustains at least the target throughput while p95 end-to-end latency, lag, and error rates stay within SLOs.

Each test run must capture:

1. **Objective:** testing throughput, latency, reliability, scale-out, or recovery.
2. **Conditions:** versions, configs, dataset, warm-up period, and measurement window.
3. **Load:** message count, message size, send rate, key distribution, and run duration.
4. **Observations:** producer, broker, consumer, application, and target system metrics.
5. **Results:** sent/received counts, p50/p95/p99, lag, errors, rebalances, and resource usage.
6. **Conclusion:** pass/fail, root causes, bottlenecks, and next adjustments.

Example criteria table. Replace illustrative figures with your service SLOs before using in production.

| Criterion | Illustrative target | How to verify |
| --- | --- | --- |
| Completeness | Unique events processed equal valid events emitted | Cross-check source IDs against read model or audit logs |
| Deduplication | No duplicate business effects when re-running events | Check unique keys/idempotency and duplicate rows |
| Ordering | Events with the same key maintain required order | Compare sequence numbers per key |
| Throughput | Sustains target load over the measurement window | Producer/consumer records per second |
| End-to-end latency | p95 and p99 below SLO thresholds | Emission timestamp vs. processing completion timestamp |
| Consumer lag | Does not climb continuously; returns to normal after bursts | Per-partition lag and lag drain rate |
| Reliability | No write/read errors beyond allowed thresholds | Producer errors, consumer exceptions, DLT |
| Cluster health | Zero offline partitions; stable ISR | Broker/replica metrics and topic descriptions |

Never draw conclusions from a single run. Warm up first, measure at least three runs under the same configuration, and compare median and variance. Record the worst-case run as well if it is significant to your SLOs.

## 4. Test Producer Throughput and Latency

Kafka ships `kafka-producer-perf-test.sh` to generate load and print performance stats. The example below sends 100,000 records of 512 bytes each. Adjust counts, sizes, and rates to fit your test environment.

```bash
bin/kafka-producer-perf-test.sh \
  --topic orders-evaluation \
  --num-records 100000 \
  --record-size 512 \
  --throughput -1 \
  --producer-props \
    bootstrap.servers=localhost:9092 \
    acks=all \
    linger.ms=5 \
    batch.size=32768 \
    compression.type=lz4 \
  --print-metrics
```

Record records/sec, MB/sec, and the latency percentiles reported by the tool. Repeat with `compression.type=none`, `gzip`, `snappy`, or `zstd` if supported by client/broker. Do not change multiple parameters simultaneously; change one factor at a time to isolate the cause of any difference.

To test bounded load, set `--throughput` to a target records-per-second rate instead of `-1`. Ramp the rate up gradually until latency, errors, or resource usage exceed thresholds. Peak burst throughput in a short run is not sustainable throughput; measure over a long enough interval to surface queue buildup, GC pauses, and target system backpressure.

Factors to test individually:

- `acks=all` paired with appropriate replication settings to evaluate write durability overhead.
- `linger.ms` and `batch.size` to observe how batching trades off throughput and latency.
- Compression to compare bandwidth, CPU, and storage footprint.
- Key distribution to detect hot partitions.
- Record sizes and batch counts matching realistic payloads.

The producer perf test measures the send path to Kafka. It does not prove consumers finished processing or that the target application persisted data successfully. Combine it with consumer tests and business verification in subsequent steps.

## 5. Test Consumer Throughput and Data Correctness

You can use `kafka-consumer-perf-test.sh` to measure read speed:

```bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server localhost:9092 \
  --topic orders-evaluation \
  --messages 100000 \
  --group order-projection-perf
```

If your Kafka version supports detailed reporting options, use `--show-detailed-stats` and specify a reporting interval to capture throughput per interval. The consumer perf test measures raw client read capacity, but does not fully simulate deserialization logic, database calls, retries, or application transactions.

For end-to-end testing, the business consumer should log at least `eventId`, key, partition, offset, emission timestamp, and processing completion timestamp. After each run, reconcile:

- Total valid events emitted against total events processed successfully.
- Unique `eventId` count against unique business records in the target system.
- Error, retry, and dead-letter counts against expected failure lists.
- Per-key sequences to confirm ordering within the required scope.
- Elapsed time from emission to business completion, not merely when the consumer polled the record.

When a consumer uses at-least-once processing, an event can be re-read if the process fails after writing to the DB but before committing its offset. Tests must verify handler idempotency or appropriate transaction boundaries. Never conclude data loss solely because delivery count exceeds unique event count; distinguish valid retries from duplicate side effects.

Check lag during the run:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-projection-v1
```

Inspect lag per partition. Temporary lag growth during a short spike may be acceptable if the consumer catches up afterward; continuously climbing lag or lag failing to drain after the producer stops indicates the consumer cannot keep up or is hitting errors.

## 6. Test Rebalance and Resilience

Execute the following scenarios in a dedicated environment:

| Scenario | Action | Expected observation |
| --- | --- | --- |
| Consumer scale-out | Increase instances in the same group | New assignment, rebalance duration, and lag during handoff |
| Consumer scale-in | Gracefully stop one instance | Partitions reassigned, no loss of committed progress |
| Consumer crash | Forcefully kill process | Broker detects lost member; another consumer takes partitions after timeout/rebalance |
| Slow downstream | Inject controlled delay into DB write step | Lag increases, processing latency rises; after recovery, lag drains |
| Broker restart | Restart one broker in test cluster | Producer/consumer retry, leader/replicas recover, and ISR stabilizes |
| Replica unavailable | In an RF=3 cluster, stop one broker per scenario | With `acks=all` and `min.insync.replicas=2`, writes continue while ISR suffices |
| Insufficient ISR | In test environment, drop ISR count below min ISR | Producer receives write failure instead of acknowledging a record below durability guarantee |

Never stop production brokers for testing. On a single-broker cluster, restarting the broker tests client reconnection only; it does not prove failover capability. During failure drills, record start/end timestamps, emitted event count, processed event count, outage duration, retry counts, and recovery duration.

After each scenario, verify group state, partition leaders, ISR, under-replicated partitions, producer error rate, consumer lag, and data accuracy. Mark recovery complete only after metrics return to steady state and data reconciliation confirms no missing or corrupted business records.

## 7. Collect Metrics for Dashboards

Kafka brokers expose metrics via JMX. You can use JMX Exporter to translate metrics into Prometheus format; Java/Spring applications can export metrics via Micrometer/Actuator. Consumer lag can be collected via dedicated exporters or your organization's group monitoring tools.

Exported metric names depend on JMX Exporter rules, client versions, and naming normalization. Inspect the exporter's `/metrics` endpoint to verify actual metric names and labels before writing PromQL. The raw JMX names below indicate what to look for, not guaranteed Prometheus metric names after conversion.

| Component | Metrics to track | Operational meaning |
| --- | --- | --- |
| Broker | `MessagesInPerSec`, `BytesInPerSec`, `BytesOutPerSec` | Ingest and egress data rates |
| Broker/replica | `UnderReplicatedPartitions`, `OfflinePartitionsCount` | Replicas falling behind or unavailable partitions |
| Broker/request | `RequestHandlerAvgIdlePercent`, `NetworkProcessorAvgIdlePercent` | Headroom of request-handling and network threads |
| Producer | `record-send-rate`, `record-error-rate`, `request-latency-avg`, `batch-size-avg`, `buffer-available-bytes` | Send throughput, errors, request latency, and buffer pressure |
| Consumer | `records-consumed-rate`, `records-lag-max`, `fetch-latency-avg`, `commit-latency-avg`, `heartbeat-response-time-max` | Consumption rate, lag, fetch, commit, and heartbeat health |
| JVM | Heap used/max, GC pause/count, thread count | Memory pressure and garbage collection |
| Application | Event processing duration, error count, retry, DLT count | End-to-end business processing quality |
| Consumer group | Lag by group/topic/partition, member count, group state | Catch-up ability and membership stability |

Do not watch total lag alone. One hot partition can be masked by low aggregate lag. Dashboards should show max lag, per-partition lag, and lag trends over time. Where possible, add the age of the oldest unprocessed event because offset lag does not accurately reflect wait time when publish rates fluctuate.

## 8. Design the Grafana Dashboard

Create a dashboard with template variables for `cluster`, `topic`, and `consumer group`. Organize rows so on-call engineers can drill down from high-level service health to root causes.

**Row 1 — Service overview**

- Producer records/s and consumer records/s.
- End-to-end p50, p95, and p99 latency.
- Total lag and max lag across partitions.
- Success, error, retry, and DLT rates.

**Row 2 — Broker health**

- Bytes in/out and messages in per broker.
- Offline partitions and under-replicated partitions.
- Request handler/network processor idle percentages.
- CPU, heap, GC, disk usage, disk I/O, and network.
- Leader/ISR distribution to spot unbalanced brokers or partitions.

**Row 3 — Producer and consumer**

- Producer request latency, error rate, retry rate, batch size, and available buffer.
- Consumer records consumed rate, max lag, fetch latency, and commit latency.
- Rebalance counts, member counts, poll intervals, and deserialization errors.
- Target system write latency and active connection/pool counts.

**Row 4 — Data correctness and operations**

- Events emitted vs. events processed successfully.
- Duplicate event IDs and idempotency errors.
- Retry topic/DLT rate.
- Alert history, deployments, and configuration changes near incident timestamps.

Example PromQL for `kafka_exporter` providing metric `kafka_consumergroup_lag` with `consumergroup` and `topic` labels. Check actual labels in Prometheus before use:

```promql
sum by (consumergroup, topic) (
  kafka_consumergroup_lag{consumergroup="order-projection-v1"}
)
```

Maximum lag across partitions:

```promql
max by (consumergroup, topic) (
  kafka_consumergroup_lag{consumergroup="order-projection-v1"}
)
```

Lag delta over 10 minutes, if the exporter provides a steadily scraped gauge:

```promql
delta(kafka_consumergroup_lag{consumergroup="order-projection-v1"}[10m])
```

`delta()` expresses the gauge change over the interval, not events/second rate. Use `deriv()` or slope calculations when a trend rate is needed; always interpret alongside producer and consumer rates. If your metric or label names differ from the example, adapt expressions to your actual exporter schema.

Dashboards must display clear units, legends identifying the relevant broker/topic/partition or group, sensible default time ranges, and links to runbooks. Avoid aggregating every panel so heavily that on-call engineers cannot pinpoint which broker or partition is degraded.

## 9. Design Actionable Alerts

Alerts should specify the symptom, severity, affected target, and first diagnostic step. Avoid paging solely on a transient multi-second spike if normal traffic fluctuates.

Example alert matrix:

| Alert | Illustrative condition | Severity | First action |
| --- | --- | --- | --- |
| Offline partition | `OfflinePartitionsCount > 0` | Critical | Check brokers, controller, leader election, and topic read/write availability |
| Under-replicated partition | Value greater than 0 sustained for 5 minutes | Warning/Critical by scope | Check disconnected brokers, disk, network, and ISR |
| Consumer lag rising | Lag above SLO threshold and rising continuously for 10 minutes | Warning | Compare producer rate, consumer rate, hot partitions, and downstream errors |
| Consumer stalled | High lag and offset unchanged within monitoring window | Critical if service is stuck | Check members, polls, exceptions, rebalances, and dependencies |
| Producer error rate | Error rate exceeds SLO over continuous window | Critical by business impact | Check broker availability, authorization, timeouts, quotas, and ISR |
| End-to-end latency | p99 exceeds SLO for defined duration | Warning/Critical | Isolate whether delay is in Kafka or downstream processing |
| DLT/retry spike | Business error rate exceeds threshold | Warning | Group exceptions, schemas, poison messages, and dependencies |
| Disk capacity | Projected usage hits safety threshold | Warning | Check retention, log segments, volumes, and expansion plan |

Example Prometheus alert rule for an exporter metric mapped to `kafka_server_replicamanager_underreplicatedpartitions`. Confirm exact metric names from your Prometheus/JMX Exporter endpoint:

```yaml
groups:
  - name: kafka-cluster
    rules:
      - alert: KafkaUnderReplicatedPartitions
        expr: kafka_server_replicamanager_underreplicatedpartitions > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Kafka has partitions without full replica synchronization
          description: Inspect brokers, ISR, disk, and network; consult the Kafka replication runbook.
```

This is a rule template. If your exporter uses different names, update `expr` to match actual metrics. For `OfflinePartitionsCount`, assign critical severity and a short hold duration matching your service's outage tolerance. Lag alerts should combine high lag with positive lag growth or event age exceeding SLO; high lag that is actively draining after a burst does not necessarily warrant an immediate page.

## 10. Write Incident Response Runbooks

A runbook guides on-call responders toward consistent execution. Each entry should state symptoms, impact, diagnostic steps, safe mitigations, recovery verification criteria, and escalation triggers.

### 10.1 Continuously Rising Consumer Lag

**Symptoms:** lag or unprocessed event age rising, end-to-end latency exceeding SLO.

**Checks:**

1. Verify cluster, topic, and group; inspect group state, members, and assignments via `kafka-consumer-groups --describe --group ... --members --verbose` if supported.
2. Compare producer records/s against consumer records/s; check per-partition lag to find hot partitions.
3. Inspect consumer logs, retries, DLT, deserialization errors, handler durations, and downstream database/API latency.
4. Check for frequent rebalances, `max.poll.interval.ms`, heartbeats, GC pauses, and CPU/memory pressure.

**Mitigation:** fix slow dependencies or exceptions first; scale consumers only when unassigned partitions are available and downstream systems have headroom. If partition count is the bottleneck, plan a partition increase as an architectural change because it impacts key ordering and data distribution. Never reset offsets merely to make displayed lag drop.

**Verify recovery:** consumer rate exceeds producer rate during catch-up, lag declines steadily, event age returns within SLO, and successful processing counts match audits.

### 10.2 Under-Replicated or Offline Partitions

**Symptoms:** `UnderReplicatedPartitions` > 0 or `OfflinePartitionsCount` > 0; possibly accompanied by producer timeouts and metadata errors.

**Checks:**

1. Run `kafka-topics --describe --topic ...` to inspect leader, replicas, and ISR.
2. Identify disconnected brokers or brokers with disk/network anomalies; inspect broker logs, disk free space, and controller health.
3. Check whether replicas are catching up or ISR is repeatedly shrinking; correlate with recent deployments or infrastructure changes.

**Mitigation:** restore the broker or underlying infrastructure following platform team procedures; preserve enough replicas and avoid manual partition reassignments without assessing impact. If producers use `acks=all`, check `min.insync.replicas` and communicate clearly when the cluster cannot satisfy write durability rules. Never lower min ISR in production solely to clear producer errors without evaluating data-loss risk.

**Verify recovery:** partitions have valid leaders, ISR satisfies requirements, offline partitions equal 0, under-replicated partitions return to 0, and producer error rates normalize.

### 10.3 Producer Errors or Elevated Latency

**Checks:** distinguish timeouts, not-leader errors, authorization, quotas, serialization failures, and insufficient ISR errors. Inspect request latency, retry rate, available buffer, batch size, broker request queues, and network.

**Mitigation:** verify broker health and permissions before adjusting timeouts; inspect schemas/serializers if errors affect only one payload type. When buffers fill up, check whether brokers are slow to accept requests or callbacks block too long. Never set infinite retries recklessly, as it can prolong incidents and exhaust memory.

**Verify recovery:** error rates and request latencies return to target, acknowledged send counts match audits, and producer buffers show no abnormal backlog.

### 10.4 Frequent Consumer Rebalances

**Checks:** inspect revoked/assigned logs, group state, member counts, heartbeats, `session.timeout.ms`, `max.poll.interval.ms`, GC pauses, and processing duration between polls.

**Mitigation:** reduce per-poll processing time or lower `max.poll.records` if batches are too large; offload slow work to bounded worker pools only while preserving proper commit/ordering semantics. Check network stability and deployment crash/restart loops. Switch assignors only after verifying client/broker compatibility and a rollout plan.

**Verify recovery:** rebalance rate returns to baseline, assignments stabilize, lag shrinks, and no duplicate side effects occur beyond application policy.

### 10.5 Rising Retries or Dead-Letter Volume

**Checks:** group errors by exception, topic, schema version, and dependency. Distinguish transient faults from unprocessable poison messages.

**Mitigation:** resolve root causes before replaying; preserve original events, keys, headers, exceptions, and correlation IDs. Replay in bounded batches while monitoring duplicates/idempotency. Never purge the DLT or ignore messages simply to turn a dashboard green.

**Verify recovery:** error rates drop, DLT records are handled per business decision, successful event counts are reconciled, and no duplicate side effects occur.

## 11. Rehearse Runbooks and Measure Recovery Time

Pick at least two scenarios in the test environment: consumer crash and slow downstream. One participant injects the scripted fault while another monitors the dashboard and executes the runbook. Record:

- `T_detect`: when the alert fires.
- `T_ack`: when the on-call engineer acknowledges the alert.
- `T_mitigate`: when service impact is contained or reduced.
- `T_recover`: when metrics and business verification checks return to normal.

From these timestamps, compute Mean Time to Detect (MTTD) and Mean Time to Recover (MTTR) per your team's definitions. Do not measure only when dashboard alerts clear; verify that event flow and target data are accurate. After the drill, document missing runbook steps, noisy alerts, missing metrics, and needed access permissions.

## 12. Compare Configurations and Make Decisions

Build a comparison table pitting the baseline against single-variable changes. For example:

| Run | Single change | Throughput | p95 latency | Max lag | Error rate | CPU/heap |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Baseline | Current configuration | Record result | Record result | Record result | Record result | Record result |
| A | Increase `linger.ms` | Record result | Record result | Record result | Record result | Record result |
| B | Enable compression | Record result | Record result | Record result | Record result | Record result |
| C | Increase consumer concurrency | Record result | Record result | Record result | Record result | Record result |
| D | Change partition count in test env | Record result | Record result | Record result | Record result | Record result |

Evaluate trade-offs instead of blindly picking the configuration with peak throughput. For instance, compression saves network/disk bandwidth at the expense of CPU; batching boosts throughput while raising low-load latency; increasing concurrency does not help if partitions are scarce or the database is already saturated. Every change must pass corresponding correctness and failure tests.

## 13. Checklist and Deliverables

- [ ] Test plan specifying objectives, load, configuration, warm-up window, measurement window, and pass criteria.
- [ ] Executed producer perf tests at least three times and recorded throughput/latency.
- [ ] Executed consumer perf tests and measured per-partition consumer lag.
- [ ] Reconciled unique event counts, duplicates, ordering, and target system outcomes.
- [ ] Tested at least one scale/rebalance scenario and one failure/recovery scenario.
- [ ] Dashboard includes producer, broker, consumer, application, JVM, and consumer group metrics.
- [ ] Alerts configured for offline partitions, under-replicated partitions, rising lag, and application errors.
- [ ] Runbooks detail diagnostic checks, safe mitigations, and recovery verification criteria.
- [ ] Rehearsed runbooks, recorded MTTD/MTTR, and updated missing steps.
- [ ] Compared baseline against configuration changes under identical measurement conditions.

Deliverables include the test plan, measurement logs/results, dashboard screenshots, alert definitions, runbooks, and configuration decision matrix. Conclusions must state which SLOs the system meets, remaining limitations, tested conditions, and untested scenarios. A Kafka solution can only be deemed reliable when performance numbers are paired with data-correctness evidence and rehearsed recovery procedures.
