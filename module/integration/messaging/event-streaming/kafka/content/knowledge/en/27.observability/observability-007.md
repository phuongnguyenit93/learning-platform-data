# Consumer Metrics: Lag, Consumption Rate, Commits, and Rebalances

## Lesson Objectives

A consumer can remain connected to Kafka while processing slowly, committing offsets late, or rebalancing continuously. If you only check whether the process is alive, operations teams will struggle to see which partitions are building backlog, which consumer is bottlenecked, whether commits are slow, or whether the group is unstable.

Kafka provides client-side and broker-side metrics to track consumer behavior. Key indicators include consumer lag, records/bytes consumed rate, fetch latency, poll interval, commit latency, heartbeats, and rebalances. Read these metrics alongside offsets, application processing time, and producer ingress to understand the true state of the pipeline.

This lesson focuses on standard consumer groups in the Kafka Java Consumer API. Share groups use separate record-acknowledgment mechanics and metrics, and do not follow the committed-offset interpretation described here.

After this lesson, you will be able to:

- Explain consumer lag and distinguish current position from committed offset.
- Read `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG` using the Kafka CLI.
- Monitor record/byte consumption rates and fetch requests.
- Distinguish fetch throughput from business processing rate.
- Track poll intervals, heartbeats, and assigned partitions.
- Read commit latency, commit rate, and identify slow commits.
- Track rebalance counts, rates, latencies, and common causes.
- Collect Kafka client/broker metrics via JMX and Prometheus.
- Design dashboards, alerts, and SLOs for consumers.
- Diagnose rising lag, commit failures, rebalance storms, and lost partition assignments.

## 1. Consumer Observability Overview

A consumer pipeline should be observed across three layers:

1. **Kafka client**: record/byte rates, fetch latency, lag, commits, heartbeats, and rebalances.
2. **Kafka broker/group coordinator**: request rates, group states, rebalance rates, coordinator queues, and broker health.
3. **Application**: record processing time, success/failure counts, retries, downstream errors, and time events wait in business workflows.

~~~mermaid
flowchart TB
    P[Producer ingress] --> T[Kafka topic partitions]
    T --> C[Consumer group]
    C --> A[Application processing]
    C -.-> M1[Client metrics]
    T -.-> M2[Broker metrics]
    A -.-> M3[Business metrics]
    M1 --> O[Prometheus / Grafana]
    M2 --> O
    M3 --> O
~~~

No single metric reveals overall consumer health. For instance, `records-consumed-rate` can be high while business processing fails; `records-lag-max` can be low because the consumer fetched records into memory even though the application has not finished processing them. Combine multiple signals.

## 2. What Is Consumer Lag?

Consumer lag represents the distance between where a consumer has read/committed and the latest readable position in a partition. Lag is typically calculated per topic-partition.

For one partition:

~~~text
Lag = Log end offset - Consumer offset
~~~

Example:

| Topic-partition | Current/committed offset | Log end offset | Offset lag |
|---|---:|---:|---:|
| orders-0 | 120 | 150 | 30 |
| orders-1 | 200 | 205 | 5 |
| orders-2 | 80 | 140 | 60 |

In this example, partition `orders-2` has the largest lag. Total group offset lag is 95; max lag on a single partition is 60. Both aggregations are useful but answer different questions.

### 2.1. Offset Lag Is Not Wait Time

A lag of 10,000 records does not by itself tell you whether records have waited 10 seconds or 10 minutes. If the producer writes 100 records/second, 10,000 records equals roughly 100 seconds of ingress; if the producer writes 10,000 records/second, the same lag equals roughly one second.

To measure time delay, add:

- Event timestamp or broker append timestamp.
- Age of the oldest unprocessed record.
- Producer rate and consumer rate over the same time window.
- Application processing latency.

SLOs should generally combine offset lag with event age—for example, setting a per-partition lag threshold and alerting when the age of unprocessed events breaches SLA.

### 2.2. Current Position and Committed Offset Differ

A Kafka consumer involves at least two positions to distinguish:

- **Current position**: the next position the consumer will read in a partition. Position advances as the consumer polls/fetches records.
- **Committed offset**: the checkpoint the group stores on the broker; after a restart/rebalance, consumers usually resume from this position or per the reset policy.

A consumer may have polled records up to offset 500 while only having committed up to offset 450. Current position has moved ahead of committed offset. Looking only at client metrics based on current position can understate the uncommitted workload.

In Kafka 4.4:

- The client metric `records-lag-max` is computed from current offset, not committed offset.
- `kafka-consumer-groups.sh --describe` displays `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG` based on the group's committed state.

Thus, these two lag numbers can differ. When investigating replays after restarts or delayed commits, inspect both client metrics and committed offsets.

### 2.3. Offset Distance Does Not Always Equal Actual Record Count

Offsets are monotonically increasing positions in the log, not a contiguous count of readable records. Compacted topics, records deleted by retention, transactional control records, and non-existent offset gaps can make offset distance differ from the actual number of records a consumer receives.

Lag remains useful for tracking trends, but should not always be interpreted as an exact business event count.

## 3. Reading Lag with the Kafka CLI

### 3.1. List All Consumer Groups

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
~~~

### 3.2. Inspect Offsets and Lag of a Group

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-service
~~~

Example output:

~~~text
GROUP          TOPIC   PARTITION  CURRENT-OFFSET  LOG-END-OFFSET  LAG  CONSUMER-ID
orders-service orders  0          120             150             30   consumer-a
orders-service orders  1          200             205             5    consumer-b
orders-service orders  2          80              140             60   consumer-c
~~~

Reading the columns:

- `CURRENT-OFFSET`: committed offset of the group.
- `LOG-END-OFFSET`: end of the log as reported by the broker.
- `LAG`: distance between log end and committed offset.
- `CONSUMER-ID`: member currently assigned the partition if the group is active.

If `CURRENT-OFFSET` shows a dash or no value, the group may not have committed offsets for that partition yet. In that case, lag may not be computed as a normal number.

### 3.3. Inspect Members and Assignments

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-service \
  --members \
  --verbose
~~~

This command identifies which consumer owns which partitions, hosts/client IDs, and assignments. If a group has many members while only a few hold partitions, inspect partition count, subscriptions, and rebalance state.

### 3.4. Inspect Group State

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-service \
  --state
~~~

`Stable` indicates the group has completed assignment at observation time. `PreparingRebalance`, `CompletingRebalance`, or equivalent states indicate the group is transitioning. State names may differ between the classic group protocol and the new consumer group protocol.

### 3.5. Caveats When Reading Output

- The CLI provides a point-in-time snapshot, not a time series.
- Re-run periodically to see whether lag is growing, shrinking, or stalled.
- Compare per partition; total lag can mask one hot partition.
- If a consumer just restarted, offsets may not yet be committed or assignments settled.
- With `read_committed`, open transactions can restrict what data consumers see.

With `isolation.level=read_committed`, consumers do not read past the partition's Last Stable Offset (LSO). If a producer transaction stays open, the log end offset can advance while records behind that transaction remain invisible to `read_committed` consumers. When lag appears stuck despite healthy consumer fetching, check open transactions and LSO rather than looking only at log end offset.

## 4. Consumption Rate and Fetch Metrics

Kafka Java consumers emit metrics via JMX. The metrics below come from Consumer Fetch Metrics in Kafka 4.4; exact names or sets may differ by client version.

| Metric | Meaning | Usage |
|---|---|---|
| `records-consumed-rate` | Records received by consumer per second | Track record throughput |
| `records-consumed-total` | Total records received | Compute rates across scrapes |
| `bytes-consumed-rate` | Bytes received per second | Track data throughput |
| `bytes-consumed-total` | Total bytes received | Analyze load trends |
| `fetch-rate` | Fetch requests per second | Monitor broker read activity |
| `fetch-total` | Total fetch requests | Compute rates or investigate anomalies |
| `fetch-size-avg` | Average fetch size | Evaluate batching |
| `fetch-size-max` | Maximum fetch size | Spot large batches |
| `records-per-request-avg` | Average records per request | Evaluate fetch efficiency |
| `fetch-latency-avg` | Average fetch duration | Spot slow brokers/networks |
| `fetch-latency-max` | Maximum fetch duration | Find latency spikes |
| `fetch-throttle-time-avg` | Average fetch quota throttle time | Detect consumer bandwidth throttling |
| `fetch-throttle-time-max` | Maximum throttle time | Investigate throttle spikes |

### 4.1. `records-consumed-rate` vs. Business Processing Rate

`records-consumed-rate` is a Kafka consumer client metric. It shows how fast the client receives records; it does not prove business logic succeeded for every record.

For example:

- Consumer receives 8,000 records/second.
- Business handler completes only 5,000 records/second.
- The remainder may be sitting in batches, internal queues, retries, or failing.

Applications should additionally record:

- `records-processed-rate`: records successfully processed by business logic per second.
- `records-processing-error-rate`: processing errors per second.
- `processing-duration`: histogram/timer of processing time.
- `retry-rate`: records retried.

Never merge fetched rate and processed rate into one metric because the two stages can diverge.

### 4.2. `bytes-consumed-rate`

Two consumers with the same `records-consumed-rate` but different payload sizes generate very different network and disk loads. Tracking both record rate and byte rate helps detect:

- Growing payload sizes.
- Compression changes.
- Specific topics with unusually large records.
- Fetch throughput capped by network or brokers.

### 4.3. Fetch Latency and Fetch Size

If `fetch-latency` rises while `fetch-size` drops, the consumer may be waiting for data, the broker may be responding slowly, or the network may have issues. If `fetch-throttle-time` rises, check user/client ID quotas and brokers.

Too small `fetch-size-avg` with high `fetch-rate` can indicate inefficient request batching. However, `fetch.min.bytes` and `fetch.max.wait.ms` trade throughput against latency; larger batches can make consumers wait longer before receiving data.

### 4.4. Metrics by Topic and Partition

Kafka emits some metrics per topic and per topic-partition. Retain analytical dimensions:

- `client.id` to know which instance is reading.
- `topic` to see which workload has issues.
- `partition` to locate hot or stalled partitions.

MBean names may contain topic/partition tags. When scraping with JMX Exporter, inspect rules to ensure dots in topic names do not create duplicate metrics; Kafka 4.4 recommends using actual topic names instead of the deprecated underscore-for-dot metric alias.

## 5. Poll Interval and Application Processing Time

A consumer can fetch quickly yet process slowly due to business handlers, databases, or HTTP dependencies.

Consumer metrics to observe:

| Metric | Meaning | Signs to Watch |
|---|---|---|
| `time-between-poll-avg` | Average interval between two polls | Rising compared to baseline |
| `time-between-poll-max` | Maximum interval between two polls | Approaching `max.poll.interval.ms` |
| `last-poll-seconds-ago` | Seconds since the last poll | Rising abnormally |
| `poll-idle-ratio-avg` | Fraction of time poll spends idle | Too high or too low must be read in load context |

High `poll-idle-ratio-avg` can simply mean the consumer is waiting for records on a quiet topic; it does not automatically prove a consumer fault. Low values can mean application threads spend significant time processing records between polls.

### 5.1. `max.poll.interval.ms`

`max.poll.interval.ms` caps the maximum time between `poll()` calls after the consumer receives records. If the application spends too long processing one batch without polling again, the consumer can be considered stalled and leave the group, triggering a rebalance.

Example:

~~~properties
group.protocol=classic
max.poll.records=200
max.poll.interval.ms=300000
session.timeout.ms=45000
heartbeat.interval.ms=15000
~~~

This is an illustrative configuration for the classic group protocol, not a universal recommendation. With `group.protocol=consumer`, heartbeat interval and session timeout are controlled via broker configs `group.consumer.heartbeat.interval.ms` and `group.consumer.session.timeout.ms`; the two client configs `heartbeat.interval.ms` and `session.timeout.ms` are not supported in that protocol. Size `max.poll.records` based on p95/p99 processing time and set `max.poll.interval.ms` large enough for controlled batch processing time.

`max.poll.records` only limits how many records a single `poll()` returns; it does not limit how much data the consumer fetches from brokers. The consumer can cache fetched records and return them across successive polls.

### 5.2. Do Not Raise `max.poll.interval.ms` to Mask Slow Processing

If batch processing takes several minutes, simply increasing `max.poll.interval.ms` delays detecting hung consumers. First measure processing time, shrink batches, optimize downstream calls, or design a bounded worker queue.

If offloading work to an executor:

- The consumer thread must still poll regularly.
- Commit offsets only after corresponding workers finish processing.
- Bound the queue to avoid fetching excessive unprocessed records.
- Handle partition revocation and shutdown properly so wrong offsets are never committed.
- Make side effects idempotent because records may be redelivered.

## 6. Commit Metrics

Offset commits tell the broker where the consumer group has confirmed processing. Committing too frequently increases request/coordinator load; committing too infrequently increases how many records must be re-read after a crash.

Kafka 4.4 consumer coordinator metrics include:

| Metric | Meaning |
|---|---|
| `commit-latency-avg` | Average duration of commit requests |
| `commit-latency-max` | Maximum commit duration |
| `commit-rate` | Commit calls per second |
| `commit-total` | Total commit calls |

Kafka also provides `committed-time-ns-total` and `commit-sync-time-ns-total` in consumer metrics on supported clients/versions. These metrics help evaluate how much time the client spends on commit operations.

### 6.1. Synchronous Commits

`commitSync()` waits for the broker response. It is straightforward and suits pipelines needing a checkpoint after finishing a batch, though it blocks the consumer thread if the coordinator or network is slow.

~~~java
ConsumerRecords<String, String> records =
    consumer.poll(Duration.ofMillis(1000));

for (ConsumerRecord<String, String> record : records) {
    orderService.process(record.value());
}

consumer.commitSync();
~~~

This snippet is only suitable for synchronous processing where every record in the batch finishes before committing. If `process` throws an exception mid-batch, do not commit the entire batch as though all records succeeded.

### 6.2. Asynchronous Commits

`commitAsync()` does not block the thread waiting for a response like `commitSync()`. Check the callback to catch commit failures:

~~~java
consumer.commitAsync((offsets, exception) -> {
    if (exception != null) {
        log.error("Kafka offset commit failed: {}", offsets, exception);
        commitFailureCounter.increment();
    }
});
~~~

Never ignore exceptions in the callback. If a commit fails, records can be reprocessed after a restart or rebalance. Side effects must be idempotent.

### 6.3. Explicit Offset Commits

When committing up to a specific offset, pass the next offset to read:

~~~java
import java.util.Map;

import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

TopicPartition partition = new TopicPartition("orders", 0);
long lastProcessedOffset = 149L;

Map<TopicPartition, OffsetAndMetadata> offsets = Map.of(
    partition,
    new OffsetAndMetadata(lastProcessedOffset + 1)
);

consumer.commitSync(offsets);
~~~

Kafka stores the next offset to read, so after processing offset 149, the committed offset is 150.

### 6.4. Enable Auto Commit

`enable.auto.commit=true` lets the client commit offsets automatically every `auto.commit.interval.ms`. While simple, it has no awareness of whether business processing finished. If the application processes records slowly or asynchronously, auto-commit can advance offsets before side effects complete.

For pipelines requiring processing guarantees, `enable.auto.commit=false` with commits after successful processing is standard. Pair this configuration with error-handling and rebalance logic.

### 6.5. What to Check When Commit Latency Rises?

- Network round-trip from client to coordinator.
- Coordinator under load or undergoing leader change.
- Group rebalancing continuously.
- Congested broker request queue or group coordinator queue.
- Committing too frequently across many partitions.
- Application thread blocked by `commitSync()`.
- Authentication/authorization or coordinator errors.

High commit latency does not automatically mean slow broker disks. Offset commits flow through the group coordinator and internal offsets topic; check broker/coordinator metrics.

## 7. Rebalance Metrics

Rebalancing is how Kafka redistributes partitions among consumer group members. Rebalances trigger when membership, subscriptions, or partition topology change.

Consumer coordinator metrics in Kafka 4.4:

| Metric | Meaning |
|---|---|
| `rebalance-latency-avg` | Average rebalance duration |
| `rebalance-latency-max` | Maximum rebalance duration |
| `rebalance-latency-total` | Total time spent rebalancing |
| `rebalance-total` | Total rebalances |
| `rebalance-rate-per-hour` | Rebalances per hour |
| `failed-rebalance-total` | Total failed rebalances |
| `failed-rebalance-rate-per-hour` | Failed rebalance rate |
| `last-rebalance-seconds-ago` | Seconds since the last rebalance |
| `partitions-revoked-latency-avg/max` | Duration of partition revocation callbacks |
| `partitions-assigned-latency-avg/max` | Duration of partition assignment callbacks |
| `partitions-lost-latency-avg/max` | Duration of partition lost callbacks |

Combine these with `assigned-partitions`, `heartbeat-rate`, `heartbeat-response-time-max`, `join-time-avg/max`, and `sync-time-avg/max` to pinpoint which step consumes time during group coordination.

### 7.1. Common Causes of Rebalances

- A new consumer instance joins the group.
- A consumer leaves the group or its process is killed.
- Heartbeats fail to reach the coordinator within session timeout.
- The application fails to call `poll()` within `max.poll.interval.ms`.
- Partitions are added to or removed from a topic.
- Consumer subscriptions change.
- Deployments restart multiple instances simultaneously.
- Consumers take too long inside rebalance callbacks.
- Coordinator or broker fails or loses connectivity.

Occasional rebalances are normal. Continuous rebalances cut into productive processing time and drive up lag.

### 7.2. `ConsumerRebalanceListener`

Log assignments/revocations to correlate with metrics:

~~~java
import java.util.Collection;
import java.util.List;

import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.common.TopicPartition;

consumer.subscribe(
    List.of("orders"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
                Collection<TopicPartition> partitions) {
            log.info("Partitions revoked: {}", partitions);
            commitProcessedOffsets(partitions);
        }

        @Override
        public void onPartitionsAssigned(
                Collection<TopicPartition> partitions) {
            log.info("Partitions assigned: {}", partitions);
        }

        @Override
        public void onPartitionsLost(
                Collection<TopicPartition> partitions) {
            log.warn("Partitions lost: {}", partitions);
            discardUncommittedLocalState(partitions);
        }
    }
);
~~~

`commitProcessedOffsets` and `discardUncommittedLocalState` are illustrative application methods. Callbacks must finish quickly; avoid HTTP calls or slow operations inside callbacks. Only commit offsets that were successfully processed and are still owned by the consumer.

`onPartitionsLost` indicates partition ownership was already lost; do not assume the consumer can still safely commit for those partitions.

Callbacks execute on the user thread during `poll()`. If a callback throws an exception, it propagates out of the `poll()` call executing the callback. Keep callbacks brief and avoid waiting on external services. In this example, `onPartitionsLost` is overridden separately to discard local state; if not overridden, the default implementation invokes `onPartitionsRevoked`.

### 7.3. Broker-Side Rebalance Metrics

Kafka 4.4 group coordinator metrics on the broker:

| Metric | Meaning |
|---|---|
| `consumer-group-rebalance-rate` | Consumer group rebalance rate |
| `consumer-group-rebalance-count` | Total rebalances |
| `consumer-group-count` by state | Group count across `Empty`, `Assigning`, `Reconciling`, `Stable`, or `Dead` |
| `event-queue-size` | Events queued for coordinator processing |
| `event-queue-time-ms-p95/p99` | Time events wait in coordinator queue |
| `event-processing-time-ms-p95/p99` | Time coordinator spends processing events |

Client metrics tell you what a specific consumer experiences. Broker metrics tell you how loaded the coordinator is and whether multiple groups are affected simultaneously.

## 8. JMX and Prometheus

Kafka brokers and Java clients expose metrics via JMX. Clients maintain their own metric registry; brokers use the server-side metrics registry. Inspect them with JConsole or collect them using JMX Exporter / metrics reporters.

### 8.0. Finding the Right JMX MBeans

Common MBean groups in Kafka 4.4:

| MBean ObjectName | Representative Metrics |
|---|---|
| `kafka.consumer:type=consumer-metrics,client-id={client-id}` | `time-between-poll-avg/max`, `last-poll-seconds-ago`, `poll-idle-ratio-avg` |
| `kafka.consumer:type=consumer-coordinator-metrics,client-id={client-id}` | `commit-latency`, `heartbeat`, `assigned-partitions`, `rebalance`, and join/sync metrics |
| `kafka.consumer:type=consumer-fetch-manager-metrics,client-id={client-id}` | `records-consumed-rate`, `bytes-consumed-rate`, `fetch-latency`, `records-lag-max` |
| `kafka.consumer:type=consumer-fetch-manager-metrics,client-id={client-id},topic={topic},partition={partition}` | `records-lag`, `records-lag-avg/max`, and `records-lead` |
| `kafka.server:type=group-coordinator-metrics,name=consumer-group-rebalance-rate` | Broker-side rebalance rate |
| `kafka.server:type=group-coordinator-metrics,name=consumer-group-rebalance-count` | Broker-side total rebalances |

MBean ObjectNames can change by Kafka version and metric recording level. When scraping, give each consumer instance a distinct, stable `client.id` to differentiate metrics. Attach `group`, `service`, and `environment` as static labels in exporter config; never create dynamic per-event labels.

### 8.1. Checking Metrics with JConsole

In a local environment:

1. Start the Kafka broker or Java consumer.
2. Launch `jconsole`.
3. Connect to the target Java process.
4. Browse MBeans starting with `kafka.consumer`.
5. Expand `consumer-metrics`, `consumer-coordinator-metrics`, and `consumer-fetch-manager-metrics`.
6. Note metric names and `client-id` to correlate with logs.

Remote JMX is disabled by default in Kafka. If enabled, configure authentication, authorization/network boundaries, and TLS per operational policy; never expose unprotected JMX ports to public networks.

### 8.2. Collecting with JMX Exporter

A common architecture:

~~~text
Kafka broker / Java consumer
          |
          v
         JMX
          |
          v
  Prometheus JMX Exporter
          |
          v
     Prometheus
          |
          v
       Grafana
~~~

The exporter can run as an in-process Java agent or a standalone service depending on deployment. Example running the agent:

~~~bash
java \
  -javaagent:/opt/jmx_prometheus_javaagent.jar=9404:/etc/kafka/jmx-exporter.yml \
  -jar consumer-service.jar
~~~

This is an illustrative example; paths, ports, and rules must fit your environment. JMX Exporter rules dictate how MBean attributes translate into Prometheus metric names/labels, so final Prometheus names may differ from raw Kafka attribute names.

### 8.3. Spring Boot and Micrometer

With Spring Boot, use Actuator and the Prometheus registry to emit application metrics:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Native Kafka client metrics can still be collected via JMX Exporter. Use Micrometer to add business-layer metrics such as processing duration, records processed, handler errors, and retry counts.

Example timing single-record processing:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.apache.kafka.clients.consumer.ConsumerRecord;

public class OrderRecordHandler {

    private final MeterRegistry meterRegistry;
    private final OrderService orderService;

    public OrderRecordHandler(
            MeterRegistry meterRegistry,
            OrderService orderService) {
        this.meterRegistry = meterRegistry;
        this.orderService = orderService;
    }

    public void handle(ConsumerRecord<String, String> record) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String result = "success";

        try {
            orderService.process(record.value());
        } catch (RuntimeException ex) {
            result = "error";
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("app.kafka.consumer.processing")
                    .description("Business processing duration per record")
                    .tag("topic", record.topic())
                    .tag("result", result)
                    .register(meterRegistry)
            );
        }
    }
}
~~~

`OrderService` is an illustrative business service. Metric tags must stay low-cardinality; `topic` and `result` are typically stable. Never put `orderId`, `customerId`, key, offset, or exception messages in tags, as each unique value spawns a new time series.

### 8.4. Securing Metrics

- Expose metrics endpoints only on management networks.
- Enable authentication/TLS when scraping over untrusted networks.
- Never expose unauthenticated remote JMX.
- Limit metric labels to prevent leaking business data.
- Never put payloads or personal data in logs/metrics.
- Separate dashboard read permissions from Kafka admin permissions.

## 9. Dashboard for a Consumer Group

A practical dashboard should include these panel groups:

| Group | Panel | Purpose |
|---|---|---|
| Lag | Max lag per partition | Locate stalled partitions |
| Lag | Total lag per group | Monitor overall group backlog |
| Lag | Oldest event age | Measure wait time against SLA |
| Throughput | `records-consumed-rate` | Record receive rate |
| Throughput | `bytes-consumed-rate` | Data rate |
| Throughput | `records-processed-rate` | Business processing rate |
| Fetch | `fetch-latency` and `fetch-size` | Spot broker/network/batching issues |
| Commit | `commit-latency-avg/max` | Monitor checkpointing |
| Commit | `commit-rate` and commit failures | Detect excessive commits or failures |
| Rebalance | `rebalance-rate` and latency | Spot unstable groups |
| Assignment | `assigned-partitions` per client | Spot consumers without partitions |
| Liveness | `last-poll-seconds-ago` | Detect stalled consumer polls |
| Health | `heartbeat-response-time-max` | Spot slow coordinator/network |
| Application | processing duration/error/retry | Separate fetch from business processing |

### 9.1. Analytical Dimensions

Include filters for:

- cluster.
- consumer group.
- client ID or instance.
- topic.
- partition.
- environment.

Do not put event ID or customer ID in dashboard metric labels. Use structured logs or distributed traces when investigating a specific event.

### 9.2. Comparing Producer Ingress and Consumer Throughput

Place producer `record-send-rate` next to consumer `records-consumed-rate` and application processed rate. If producer ingress persistently exceeds consumer processing, backlog grows. If fetch rate is low while producer ingress is also low, the topic may simply be quiet rather than bottlenecked.

If fetched rate is high while processed rate is low, check internal queues, batch processing, downstream databases, retries, and thread utilization.

## 10. Alerts and SLOs

No single lag threshold fits every topic. Payment topics may require low lag within seconds; batch analytics topics can tolerate far greater lag.

### 10.1. Recommended Alerts

| Alert | Suggested Condition | Meaning |
|---|---|---|
| Consumer lag high | Max lag exceeds threshold continuously for 5 minutes | Consumer falling behind |
| Lag growth | Lag grows continuously over multiple windows | Producer ingress exceeds processing |
| Oldest event age | Event age breaches SLO | Users/business experiencing delay |
| No consumption | Producer ingress > 0 while `records-consumed-rate` near 0 | Consumer down, lost assignment, or fetch failing |
| Processing gap | Fetched rate high while processed rate low | Application handler/queue bottlenecked |
| Commit latency high | `commit-latency-max` breaches budget | Slow coordinator/network/commit path |
| Commit failure | Application commit error counter rises | Offsets may not be saved |
| Rebalance storm | `rebalance-rate` climbs continuously | Unstable group membership or poll loop |
| No assignment | `assigned-partitions = 0` outside deployments | Consumer failed to join group or wrong subscription |
| Poll stalled | `last-poll-seconds-ago` approaching `max.poll.interval.ms` | Consumer processing too slowly or hung |
| Fetch throttled | `fetch-throttle-time` climbs continuously | Consumer limited by quota |

### 10.2. Avoiding False Alerts

- Use time windows and require sustained conditions instead of alerting on single spikes.
- Exclude planned deployment/rebalance windows or apply time-bounded silences.
- Distinguish low-traffic topics from inactive consumers.
- Alert on per-partition max to catch hot partitions, not only group totals.
- Pair lag with event age to reflect business impact.
- Never apply one offset lag threshold across all topics.

### 10.3. Defining SLOs

Example SLO for an order flow:

- 99% of events are processed within 10 seconds of broker append.
- No partition sustains lag above 5,000 records for more than 5 minutes.
- Commit failure rate equals 0 under normal operating conditions.
- Unintentional rebalances stay below an hourly threshold.

These are examples only. Set thresholds based on traffic, retention, business deadlines, and downstream processing capacity.

## 11. Diagnosing Common Scenarios

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Lag climbs steadily | Consumer throughput lower than producer ingress | Compare producer rate, consumed rate, and processed rate |
| Lag high on one partition | Hot key, partition skew, or slow consumer | Inspect per-partition lag, key distribution, and assigned member |
| Client `records-lag` low but CLI lag high | Consumer fetched records without committing yet | Compare current position against committed offset |
| `records-consumed-rate` high but business slow | Internal queue or slow handler | Measure processing duration, queue depth, and downstream latency |
| Fetch latency high | Broker, network, throttling, or fetch config | Inspect fetch latency, throttle time, and broker request metrics |
| Commit latency high | Slow coordinator/network or overly frequent commits | Check commit rate, coordinator queue, and network |
| Continuous rebalances | Slow poll, member restarts, heartbeat timeout, or subscription changes | Inspect rebalance rate, poll interval, heartbeats, and deployments |
| `assigned-partitions` equals 0 | Consumer hasn't joined, wrong subscription, or group rebalancing | Check group state, members, and topic metadata |
| One consumer has much higher lag | Skewed partition workload or weak instance | Compare assignments, CPU, processing time, and throughput |
| Commit failure after rebalance | Committing offsets for partitions whose ownership was lost | Check revoked/lost callbacks and offset maps |
| Lag grows only during traffic spikes | Insufficient capacity for peaks or slow autoscaling | Load test, add consumers/partitions if parallelism permits |
| Consumer idle despite remaining lag | Fetch/auth error, unassigned partitions, or blocked handler | Check logs, assignments, fetch errors, and poll state |

## 12. Procedure for Investigating Rising Lag

Follow in order to isolate quickly:

1. Run `kafka-consumer-groups.sh --describe` to find the group, topic, and partitions with high lag.
2. Check `--members` and `--state` to see which consumer owns those partitions.
3. Compare producer ingress, `records-consumed-rate`, and application processed rate.
4. Check client `records-lag-max` and CLI committed lag.
5. Inspect fetch latency, fetch throttling, and `bytes-consumed-rate`.
6. Check processing duration, queue depth, and downstream errors.
7. Inspect commit latency/rate and commit failure logs.
8. Check rebalance rate, last poll, and heartbeats.
9. Verify broker request latency, coordinator queues, and broker health.
10. Take targeted action and confirm lag shrinks sustainably.

Do not scale up consumer count immediately if partition count already caps concurrency or downstream is bottlenecked. Adding consumers can increase rebalances and connection load without raising throughput.

## 13. Tuning Based on Metrics

### 13.1. If Consumer Processing Is Slow

- Measure handler duration at p50/p95/p99.
- Reduce `max.poll.records` if batches are too large.
- Optimize database queries and remote calls.
- Use batch writes if business logic permits.
- Bound concurrency and internal queues.
- Offload heavy work to worker pools while managing polls/commits properly.

### 13.2. If Fetch Throughput Is Low

- Check `fetch-size-avg` and `records-per-request-avg`.
- Review `fetch.min.bytes` and `fetch.max.wait.ms`.
- Check `fetch-throttle-time`.
- Inspect broker network processor/request handler idle ratios.
- Verify the consumer holds sufficient partition assignments.

### 13.3. If Commits Are Slow

- Avoid committing after every single record unless necessary.
- Commit per successfully processed batch.
- Use `commitAsync` with callbacks where appropriate.
- Never ignore commit errors.
- Check coordinator and offsets topic health.

### 13.4. If Rebalancing Continuously

- Keep batch processing time below `max.poll.interval.ms`.
- Tune `max.poll.records` to processing latency.
- Use graceful shutdown during deployments.
- Avoid restarting all members simultaneously.
- Keep subscriptions stable.
- Consider static membership with `group.instance.id` if suitable and you understand the dead-member detection trade-off. Static membership reduces rebalances on brief restarts, though a dead member retains assignments until session timeout expires.
- Choose a partition assignment strategy aligned with partition movement and rebalance duration needs.

### 13.5. When to Scale Up Consumers?

Add consumers only when:

- Group lag is rising and processing capacity is the bottleneck.
- The topic has enough partitions to assign to additional consumers.
- Downstream has headroom.
- Current assignments show consumers are busy.
- Rebalance and network overhead remain within budget.

If a topic has 6 partitions and a group has 20 consumers, at most 6 consumers can be assigned partitions in a traditional consumer group. The remaining 14 consumers add zero read throughput for that topic.

## 14. Broker Metrics That Aid Consumer Diagnosis

Client metrics show the consumer's experience. Broker metrics determine whether the issue resides in the broker or coordinator.

| Broker Metric | Meaning | Signal |
|---|---|---|
| `RequestMetrics` `ErrorsPerSec` | Error rate by request/error | Fetch/commit errors rising |
| `RequestQueueTimeMs` | Time requests wait in queue | Broker overloaded |
| `LocalTimeMs` | Broker processing time | Broker running slowly |
| `ResponseQueueTimeMs` | Time waiting in response queue | Network processor/queue congested |
| `NetworkProcessorAvgIdlePercent` | Network processor idle ratio | Too low may indicate overload |
| `RequestHandlerAvgIdlePercent` | Request handler idle ratio | Too low may indicate overload |
| `consumer-group-rebalance-rate` | Cluster-wide rebalance rate | Multiple groups unstable simultaneously |
| `event-queue-time-ms-p95/p99` | Time group coordinator events wait | Coordinator queue congested |
| `partition-load-time-max` | Time to load group metadata/offset partition | Group coordinator recovering slowly |

Do not conclude a broker is overloaded from one metric alone. Correlate CPU, disk I/O, network, request queues, and replica health.

## 15. Hands-On Exercises

### Exercise 1: Reading Consumer Lag

1. Create an `orders` topic with three partitions.
2. Run a consumer group and send 1,000 records.
3. Use `kafka-consumer-groups.sh --describe` to read `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG`.
4. Pause the consumer, continue sending records, and watch lag grow.
5. Restart the consumer and watch lag drain.

### Exercise 2: Comparing Current Position with Committed Offset

1. Disable auto commit.
2. Poll a batch of records.
3. Pause before processing or committing.
4. Compare `records-lag-max` with CLI lag.
5. Commit offsets after processing and observe the two numbers converge.

### Exercise 3: Monitoring Consumption Rate

1. Send records at a steady rate.
2. Collect `records-consumed-rate` and `bytes-consumed-rate`.
3. Vary payload sizes.
4. Compare `fetch-size-avg`, `records-per-request-avg`, and `fetch-latency-avg`.
5. Add an application processing timer to distinguish fetching from business processing.

### Exercise 4: Monitoring Commits

1. Try `commitSync` after every record.
2. Try `commitSync` after every batch.
3. Try `commitAsync` and handle the callback.
4. Compare `commit-rate` and `commit-latency`.
5. Simulate a commit failure in a lab environment and verify replay/idempotency.

### Exercise 5: Triggering Intentional Rebalances

1. Run two consumers in the same group.
2. Add a third consumer.
3. Stop one consumer.
4. Observe `rebalance-total`, `rebalance-latency-max`, and `assigned-partitions`.
5. Intentionally process a batch slow enough to approach `max.poll.interval.ms`.
6. Fix the poll/processing strategy and verify rebalances decrease.

### Exercise 6: Dashboards and Alerts

1. Enable JMX metrics for consumers in a lab environment.
2. Scrape with Prometheus/JMX Exporter.
3. Build a dashboard for lag, throughput, commits, and rebalances.
4. Create alerts for continuously rising lag and no-consumption.
5. Inject a traffic spike and verify alerts accurately reflect system state.

## 16. Self-Check Questions

1. From which offsets is consumer lag calculated?
2. How does current position differ from committed offset?
3. Why can `records-lag-max` be low while CLI lag remains high?
4. Why does offset distance not always equal the actual record count?
5. How does `records-consumed-rate` differ from `records-processed-rate`?
6. What issues does `bytes-consumed-rate` help detect?
7. What do `fetch-latency` and `fetch-throttle-time` reflect?
8. Does a high `poll-idle-ratio-avg` always indicate an error?
9. How does `max.poll.interval.ms` affect rebalances?
10. How do `commitSync` and `commitAsync` differ?
11. Why must the committed offset be the next offset after the processed record?
12. What causes continuous rebalances?
13. What can `assigned-partitions` equal to 0 indicate?
14. How do client rebalance metrics and broker coordinator metrics complement each other?
15. Why track both offset lag and event age?
16. When does increasing consumer count fail to raise throughput?
17. Why must remote JMX be secured?

## References

- [Apache Kafka 4.4 – Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 – Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – Basic Kafka Operations](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [Apache Kafka 4.4 – Consumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.4 – ConsumerRebalanceListener Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/ConsumerRebalanceListener.html)

Consumer metrics must be read as a chain: producers push data in, consumers fetch records, applications process them, and groups commit offsets. Lag shows offset distance; throughput shows receive rate; processing metrics show business completion speed; commit and rebalance metrics show whether the group maintains steady progress.
