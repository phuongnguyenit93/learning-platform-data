# Tracking Broker Request Latency, Error Rate, and Throughput

A Kafka cluster can still pass health checks while serving requests slowly, experiencing rising errors, or failing to reach expected throughput. To spot issues before producer timeouts or consumer lag spike sharply, you need to observe three primary signal groups: **request latency**, **error rate**, and **throughput** for each broker.

These three groups must be read together and broken down by request type. High latency can stem from congested request queues, slow local processing, waiting on replicas, or network response sending. High error rates can stem from authentication errors, quotas, leader changes, or an overloaded broker. Low throughput can result from low traffic, producer throttling, idle consumers, or a single broker becoming a bottleneck. A single cluster-wide aggregate often hides the specific broker or request type in trouble.

## 1. Distinguishing Latency, Error Rate, and Throughput

| Metric | Question to Answer | Common Units |
|---|---|---|
| Request latency | How long does the broker take to process a request? | ms or seconds |
| Error rate | How many requests fail within a time interval? | errors/s or % |
| Throughput | How much data does the broker receive/send and how many requests does it serve? | bytes/s, records/s, requests/s |

Do not conflate the following concepts:

- **Broker request latency** measures request processing time inside the broker, typically broken down by API request type such as `Produce`, `FetchConsumer`, or `FetchFollower`.
- **Client request latency** measures how long the client waits for a broker response, which may include network round-trips, retries, and broker switches.
- **End-to-end processing latency** measures the time from when an event is created until the consumer or target system finishes processing it.

Low broker request latency does not guarantee low end-to-end application latency. Consumers may be stuck behind a backlog, producers may be retrying repeatedly, or a downstream database may be slow.

## 2. Tracking Request Latency by Request Type

Kafka brokers emit metrics under `kafka.network:type=RequestMetrics`. Metrics are typically tagged by request type, such as `Produce`, `FetchConsumer`, `FetchFollower`, `Metadata`, or other request APIs.

Key latency components:

| Metric | Meaning | When Elevated, Check |
|---|---|---|
| `RequestQueueTimeMs` | Time a request waits in the queue before being picked up by a request handler | Request handler thread starvation, busy CPU, traffic bursts |
| `LocalTimeMs` | Time the broker spends doing local request processing | Disk I/O, page cache, CPU, partition leaders, and local workload |
| `RemoteTimeMs` | Time a request waits for work/responses from other brokers in the relevant flow | Replication, slow followers, broker-to-broker network |
| `ResponseQueueTimeMs` | Time a response waits to be sent by a network processor | Busy network processors or growing response queues |
| `ResponseSendTimeMs` | Time to send the response over the socket | Network congestion, slow-reading clients, socket buffers |
| `TotalTimeMs` | Total broker-side request time across Kafka's measured stages | Use as an overall indicator, then drill down into each component |

Metric names and the set of request types may vary across Kafka versions. When building dashboards, check the actual MBeans on your broker version rather than assuming every request type exposes all metrics.

### Mean Is Insufficient for Evaluating Latency

Mean latency can hide a subset of very slow requests. For instance, if 99 requests take 5 ms and one request takes 2 seconds, the average can still look acceptable while users suffer from tail latency.

Observe at least:

- p50: latency of the median request in the distribution.
- p95: 95% of requests have latency at or below this level.
- p99: tail latency affecting the slowest requests.
- Max: useful for catching spikes, though sensitive to a single sample.

Compare p50/p95/p99 across brokers and request types. If `Produce` p99 rises on one broker while other brokers remain steady, check leader partitions, disk, and the request queue on that broker.

## 3. JMX MBeans to Collect

Kafka brokers expose metrics via JMX. The two most commonly used groups for tracking requests and traffic are `RequestMetrics` and `BrokerTopicMetrics`.

### RequestMetrics

Representative MBeans:

```text
kafka.network:type=RequestMetrics,name=TotalTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=RequestQueueTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=LocalTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=RemoteTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=ResponseQueueTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=ResponseSendTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=RequestsPerSec,request=Produce
kafka.network:type=RequestMetrics,name=ErrorsPerSec,request=Produce
```

For timing metrics, JMX usually provides statistical attributes such as `Mean`, `Max`, `50thPercentile`, `95thPercentile`, and `99thPercentile` depending on the metric/version. For meter rates, attributes may include `Count`, `MeanRate`, `OneMinuteRate`, `FiveMinuteRate`, and `FifteenMinuteRate`.

### BrokerTopicMetrics

The `kafka.server:type=BrokerTopicMetrics` group measures broker traffic. Common metrics:

| Metric | Meaning |
|---|---|
| `BytesInPerSec` | Bytes received by the broker per second |
| `BytesOutPerSec` | Bytes sent by the broker per second |
| `MessagesInPerSec` | Messages received by the broker per second |
| `ReplicationBytesInPerSec` | Bytes received from follower/replication traffic |
| `ReplicationBytesOutPerSec` | Bytes sent for follower/replication traffic |
| `TotalProduceRequestsPerSec` | Produce request rate |
| `TotalFetchRequestsPerSec` | Fetch request rate |
| `FailedProduceRequestsPerSec` | Failed Produce request rate |
| `FailedFetchRequestsPerSec` | Failed Fetch request rate |

Some metrics may be exposed at both broker level and topic level. Inspect actual `topic` tags/MBeans before summing to avoid double-counting broker-level and topic-level series.

### Request-Processing Resources

Two idle metrics are often helpful when latency climbs:

```text
kafka.server:type=KafkaRequestHandlerPool,name=RequestHandlerAvgIdlePercent
kafka.network:type=SocketServer,name=NetworkProcessorAvgIdlePercent
```

A sustained drop in idle values shows that request handlers or network processors are busy. This is a contextual signal, not a standalone conclusion about the bottleneck. Combine with queue time, CPU, network, disk, and traffic to pinpoint the cause.

## 4. Error Rate: Measuring Failed Request Ratios

Error rate must be calculated over the same time window and the same request type:

\[
\text{Error Rate (\%)} =
\frac{\text{Failed Requests}}{\text{Total Requests}} \times 100
\]

Example over 5 minutes:

- Broker processes 120,000 Produce requests.
- 240 Produce requests fail.
- Error rate is `240 / 120000 × 100 = 0.2%`.

Track both absolute error counts and error percentages. When traffic is near zero, a few errors can push the percentage very high; conversely, at high traffic, a small percentage can still represent thousands of failed requests.

### Distinguishing Errors by Request and Cause

`ErrorsPerSec` by request type tells you requests are failing, but does not always explain the root cause. Combine with broker logs, client errors, error codes, and related metrics to classify:

- `NOT_LEADER_OR_FOLLOWER`, `NOT_LEADER`, or leader epoch errors: stale metadata, leader election, or partition leadership movement.
- `REQUEST_TIMED_OUT`: broker exceeded processing deadline or client did not receive a response in time.
- `NOT_ENOUGH_REPLICAS` and `NOT_ENOUGH_REPLICAS_AFTER_APPEND`: ISR cannot satisfy replication/`acks` requirements.
- `THROTTLING_QUOTA_EXCEEDED`: client is throttled by quota.
- `SASL_AUTHENTICATION_FAILED` or authorization failures: wrong credentials, mechanism, or ACLs.
- Network timeout/disconnect: routing, firewall, TLS, overloaded broker, or slow-reading client.

Not every error returned to a client is a broker fault. For example, authorization errors may reflect permission configuration; invalid request errors may come from malformed client requests. Dashboards should distinguish broker-side failures, client-side failures, throttling, and configuration errors.

## 5. Throughput: Measuring Bytes, Messages, and Requests

Throughput has multiple perspectives:

- **Bytes in/out per second:** volume of data the broker receives and sends.
- **Messages in per second:** number of records the broker receives.
- **Produce/Fetch requests per second:** number of API requests served.
- **Replication bytes per second:** replication traffic between leaders and followers.

These indicators are not interchangeable. A producer sending large batches may generate few requests but many messages and bytes. A consumer repeatedly performing empty fetches can generate a high request rate while bytes out remain low.

Examples:

| Scenario | Bytes/s | Messages/s | Requests/s | Interpretation |
|---|---:|---:|---:|---|
| Large batches | High | High | Moderate | Batching reduces requests per message |
| Small, unbatched records | Low | Moderate | High | Request overhead can be significant |
| Empty consumer fetches | Low | Low | High | Can be caused by poll/fetch cadence or lack of data |
| Replication backlog | Replication bytes rise/fluctuate | Not necessarily rising | Not necessarily rising | Check followers and ISR |

Display throughput by broker, topic, and traffic direction. Cluster totals show overall scale, while per-broker views catch a single broker hosting too many leader partitions or unbalanced traffic.

## 6. Collecting Metrics with JMX Exporter and Prometheus

Kafka brokers emit JMX metrics inside the JVM. A common deployment pattern is attaching the Prometheus JMX Exporter Java agent to each broker and having Prometheus scrape the exporter's HTTP endpoint.

Example launching a broker with the agent:

```bash
KAFKA_OPTS="-javaagent:/opt/jmx/jmx_prometheus_javaagent.jar=9404:/etc/kafka/jmx-exporter.yml"
```

Example Prometheus scrape config:

```yaml
scrape_configs:
  - job_name: kafka-brokers
    static_configs:
      - targets:
          - broker-1.internal:9404
          - broker-2.internal:9404
          - broker-3.internal:9404
```

Generated Prometheus metric names depend on JMX Exporter rules and exporter version. Do not assume exported metric names always match MBean names. Standardize naming and `cluster`, `broker`, `request`, and `topic` labels in the exporter config; avoid putting high-cardinality labels like client ID or exception messages on every metric.

JMX Exporter can export JMX percentiles as separate gauges. If you only have a `95thPercentile` gauge, do not pass it to `histogram_quantile()` as though it were a histogram. To use `histogram_quantile()`, you need properly instrumented/exported histogram metrics with `_bucket`, `_sum`, and `_count`.

If the cluster already has a metrics platform or Kafka operator, you can use its built-in scraping mechanism. What matters is that each broker has a stable identity and dashboards preserve dimensions by broker and request type.

## 7. PromQL Examples for Rate and Error Percentage

The metric names below are assumed standardized names from a system's JMX Exporter rules, not mandatory names automatically generated by every exporter. Example convention:

- `kafka_request_total{request="Produce"}` is a counter of total requests by type.
- `kafka_request_errors_total{request="Produce"}` is a counter of failed requests.
- `kafka_broker_bytes_in_total` and `kafka_broker_bytes_out_total` are byte counters.
- `kafka_broker_messages_in_total` is a message counter.

Request rate by broker and request type:

```promql
sum by (cluster, broker, request) (
  rate(kafka_request_total[5m])
)
```

Error percentage by request type:

```promql
100 *
sum by (cluster, broker, request) (rate(kafka_request_errors_total[5m]))
/
clamp_min(
  sum by (cluster, broker, request) (rate(kafka_request_total[5m])),
  1e-9
)
```

Broker ingress/egress:

```promql
sum by (cluster, broker) (rate(kafka_broker_bytes_in_total[5m]))
```

```promql
sum by (cluster, broker) (rate(kafka_broker_bytes_out_total[5m]))
```

Message throughput:

```promql
sum by (cluster, broker) (rate(kafka_broker_messages_in_total[5m]))
```

If the exporter emits `ErrorsPerSec` as a meter rate instead of a counter, use the rate provided by the exporter directly and do not apply `rate()` again. Understand the metric type (counter, gauge, or meter) before writing queries to avoid miscalculations.

## 8. Tracking Client-Side Latency

Broker metrics cannot tell the full story of how long clients actually wait. Producers and consumers also expose their own metrics.

Producer clients typically provide metrics such as:

- `request-latency-avg` and `request-latency-max`: producer-side request duration.
- `request-rate`: request send rate.
- `record-send-rate`: record send rate.
- `record-error-rate`: failed record send rate.
- `record-retry-rate`: record retry rate.

Consumer clients typically provide:

- `fetch-latency-avg` and `fetch-rate`.
- `records-consumed-rate`.
- `records-lag-max` and per-partition lag metrics when provided by the client.
- `commit-latency-avg` and `commit-rate`.

Combining client and broker metrics helps isolate issues:

- Broker `TotalTimeMs` rises and producer `request-latency-avg` rises: the broker or network path is likely the cause.
- Producer request latency is high but broker request latency is low: check network RTT, retries, metadata refresh, DNS, and TLS.
- Broker Fetch latency is low but consumer processing lag is high: check processing logic, thread pools, and downstream instead of simply adding broker capacity.
- Record retries/errors rise while broker errors stay low: check client timeouts/exceptions, serialization, or sending logic.

## 9. Building Dashboards by Broker and Request Type

An operational dashboard should include these panel rows:

| Dashboard Row | Recommended Panels | Objective |
|---|---|---|
| Request latency | p50/p95/p99 `TotalTimeMs` by Produce/Fetch/Metadata and per broker | Spot tail latency and outlier brokers |
| Latency breakdown | RequestQueue, Local, Remote, ResponseQueue, ResponseSend | Pinpoint the slow stage |
| Error | Request rate, `ErrorsPerSec`, error percentage by request type | Spot rising errors and affected request types |
| Throughput | BytesIn/Out, MessagesIn, Produce/Fetch requests, replication bytes | Monitor traffic and broker utilization |
| Saturation | `RequestHandlerAvgIdlePercent`, `NetworkProcessorAvgIdlePercent`, CPU, disk, network | Identify brokers nearing resource limits |
| Replication | ISR, under-replicated partitions, replication bytes, follower lag | Spot impact on `acks` and durability |
| Client view | Producer latency/retry/error, consumer fetch/lag | Connect broker metrics with application experience |

Each panel should allow filtering by cluster, broker, request type, and topic when metrics support it. Use the same time range to correlate latency, errors, throughput, and saturation.

## 10. SLO- and Baseline-Based Alerting

No single latency or throughput threshold fits every Kafka cluster. Thresholds must reflect SLOs, normal load, storage type, partition count, replication factor, and workload.

Valuable alert conditions:

- p99 Produce or Fetch latency breaches the SLO over multiple consecutive windows.
- Error percentage rises alongside meaningful request rate.
- `RequestQueueTimeMs` rises and `RequestHandlerAvgIdlePercent` stays low.
- `NetworkProcessorAvgIdlePercent` drops while response send time rises.
- `BytesIn`/`BytesOut` or `MessagesIn` drops abruptly compared to baseline while applications are still expected to send traffic.
- One broker shows markedly skewed throughput or latency compared to peers.
- Abnormal replication throughput accompanies ISR shrinks or under-replicated partitions.

Use alerts with a sustained duration (`for` duration) combined with a minimum traffic condition. For example, a 100% error percentage when request rate is near 0 should not automatically trigger the same priority as 100% errors at thousands of requests/second.

## 11. Investigating by Symptom

| Symptom | First Metrics to Inspect | Next Investigation Direction |
|---|---|---|
| Produce latency rises | Produce `TotalTimeMs`, `RequestQueueTimeMs`, `LocalTimeMs` | Disk, leader distribution, `acks`, ISR, replication, and request handler idle |
| Fetch latency rises | FetchConsumer `TotalTimeMs`, `RemoteTimeMs`, `ResponseSendTimeMs` | Follower/leader, network, disk reads, consumer fetch patterns |
| Queue time rises | `RequestQueueTimeMs`, request handler idle | CPU, handler thread pool, traffic bursts, and request size |
| Remote time rises | `RemoteTimeMs`, replication bytes, ISR | Broker-to-broker network, follower lag, replication fetchers |
| Response send time rises | `ResponseSendTimeMs`, network processor idle | Network egress, socket buffers, and slow-reading clients |
| Error rate rises | `ErrorsPerSec` by request, broker/client logs | Error codes, quotas, auth/ACL, leader elections, and timeouts |
| Throughput drops on one broker | BytesIn/Out, MessagesIn, per-broker request rate | Partition leader imbalance, offline broker, client routing |
| Cluster-wide throughput drops | BytesIn/Out and client send/fetch rates | Producer traffic, consumer demand, upstream/downstream, and quotas |

Do not increase threads or quotas immediately when latency rises. First determine whether the latency sits in the queue, local processing, remote wait, or response send. Adding threads when disk or network is the bottleneck can worsen contention.

## 12. Practical Investigation Workflow

When receiving an alert for rising p99 Produce latency:

1. Select the specific broker and request type; confirm the alert has sufficient request volume.
2. Compare Produce p50/p95/p99 `TotalTimeMs` across brokers.
3. Inspect the breakdown: queue time, local time, remote time, response queue, and send time.
4. Correlate `RequestHandlerAvgIdlePercent`, `NetworkProcessorAvgIdlePercent`, CPU, disk latency, and network.
5. Check `BytesInPerSec`, `MessagesInPerSec`, replication bytes, ISR, and partition leader distribution.
6. Compare producer `request-latency-avg`, retry rate, and record error rate to distinguish client vs. broker issues.
7. Inspect broker logs around the spike timestamp for error codes/leader changes/quota events.
8. After making changes, verify p99, error rate, and throughput return to baseline; do not rely solely on the alert clearing.

## 13. Common Metric-Reading Mistakes

- **Viewing only cluster averages:** can hide a hot broker or a slow request type.
- **Viewing only mean latency:** tail latency can cause timeouts even with a low mean.
- **Confusing byte throughput with message throughput:** varying record and batch sizes make these two metrics diverge.
- **Confusing request rate with record rate:** a single request can carry many records or zero records.
- **Summing broker-level and topic-level metrics:** can count the same traffic twice.
- **Applying `rate()` to gauges or meter rates:** produces incorrect results because it mismatches the metric type.
- **Running histogram queries on percentile gauges:** `histogram_quantile()` is only valid on histogram buckets.
- **Ignoring client metrics:** broker request latency does not represent total network/retry/end-to-end latency.
- **Alerting on percentages without considering volume:** generates noisy alerts during low traffic.

## 14. Kafka Broker Observability Checklist

- Collect `RequestMetrics` by broker and request type.
- Monitor p50/p95/p99 `TotalTimeMs` and per-stage breakdowns.
- Collect `RequestsPerSec`, `ErrorsPerSec`, and calculate error percentage matching metric types.
- Monitor `BytesInPerSec`, `BytesOutPerSec`, `MessagesInPerSec`, and replication throughput.
- Monitor request handler idle and network processor idle.
- Collect producer/consumer client metrics to measure application experience.
- Keep cluster, broker, request type, and topic labels at manageable cardinality.
- Distinguish counters, gauges, meters, and histograms before writing PromQL.
- Design per-broker and per-request dashboards and compare across brokers.
- Base alerts on SLOs/baselines, request volume, and sustained duration.
- When investigating, inspect the latency breakdown before scaling resources or changing configurations.

Effective monitoring of request latency, error rate, and throughput requires examining brokers, request types, and clients together. `RequestMetrics` breaks down processing time; `BrokerTopicMetrics` reveals byte/message/request traffic; client metrics reveal how long applications actually wait. Combining these signals with host resources and replication lets operations teams detect skewed brokers, locate bottlenecks, and resolve incidents based on evidence rather than a single average.
