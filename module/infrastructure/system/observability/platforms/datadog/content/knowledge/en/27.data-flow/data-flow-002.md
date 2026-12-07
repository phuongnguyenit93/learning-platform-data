# Distinguishing Broker Metrics, Consumer Lag, and End-to-End Latency

A pipeline whose brokers are operating normally can still deliver data slowly. Consumer lag dropping near 0 also does not prove invoices were written successfully or that customers received notifications. These three signals observe three different parts of the system: the serving capacity of the messaging platform, the progress position of the consumer, and the time it takes data to reach a defined destination.

In the Data Flow chapter of the Datadog module, this lesson uses Kafka as the primary example to build skills in reading metrics, correlating logs and APM traces, choosing charts, and configuring alerts. The calculations, service names, thresholds, and scenario figures below are learning examples; replace them with your actual scope and objectives when applying them.

## 1. Three Questions to Answer Separately

Suppose an order processing system has the following flow:

```mermaid
flowchart LR
    A[orders-api] --> B[Kafka: orders.created]
    B --> C[billing-worker]
    C --> D[Invoices Database]
    C --> E[Kafka: invoices.created]
    E --> F[notification-worker]
    F --> G[Notification Provider]
```

For this pipeline:

| Signal group | Operational question | Example conclusion | What else to measure |
| --- | --- | --- | --- |
| Broker metrics | Is Kafka receiving, storing, replicating, and serving data stably? | A broker is short on disk or a partition lost availability | Which consumers are affected and how delayed delivery is |
| Consumer lag | How far is the consumer group behind the partition's reference offset? | The billing group is falling behind on partition 2 | Whether business tasks completed and why it fell behind |
| End-to-end latency | How long does an event take to reach the chosen endpoint? | Orders take 90 seconds to produce a saved invoice | Where time is spent: queue, processing, retry, or target system |

Give measurements a specific title: "From API order acceptance to durable invoice storage." If a dashboard panel only says "latency," an on-call responder can mistake the processing latency of a single function for the duration of the entire chain.

A useful counterexample: the producer fails before sending to Kafka. The broker is not overloaded and lag can be 0, yet no new orders reach the worker. Therefore, healthy platform and queue states must be paired with evidence that the source is producing data and the destination is producing outcomes.

## 2. Broker Metrics Describe Messaging Platform Health

For self-managed Kafka, the Datadog Kafka Broker integration collects JMX metrics via JMXFetch; verify that `kafka` appears in the JMXFetch section of Agent status. This integration and the Kafka Consumer integration have different collection purposes. For Amazon MSK, use the appropriate MSK integration instead of applying a Kafka Broker configuration directly. [Kafka Broker documentation](https://docs.datadoghq.com/integrations/kafka/).

### 2.1. Reading by Throughput, Errors, and Availability

The broker view can be organized into four clusters of signals:

| Observation cluster | Evidence to place side by side | Investigation questions |
| --- | --- | --- |
| Throughput | Messages in, bytes in/out, changes by topic | Is there a traffic spike, a silent producer, or a payload size change? |
| Durability and availability | Offline partitions, replica status, broker state changes | Are reads/writes disrupted or is fault tolerance degraded? |
| Resource capacity | Disk space, I/O, CPU, memory, and GC | Which resource approached its limit before latency rose? |
| Request execution | Request latency, request queues, errors, and throttling | Is the broker serving slowly or is the application sending/receiving slowly? |

Datadog provides metrics such as `kafka.messages_in.rate`, `kafka.net.bytes_in.rate`, and `kafka.log.partition.size`; verify actual units and tags before combining charts. Apache Kafka publishes broker and client metric groups separately; an MBean name containing the word consumer does not mean that metric is emitted by the broker. [Kafka Broker metrics catalog](https://docs.datadoghq.com/integrations/kafka/), [Apache Kafka: Monitoring](https://kafka.apache.org/41/operations/monitoring/).

In a learning scenario, the broker receives 15,000 messages/second, resources are normal, and there are no serving errors. One consumer group advances at only about 10,000 offsets/second. This suggests inspecting the group and target system before scaling up the brokers. That is an investigative hypothesis; verify per-partition rates and what offset progress represents.

In another scenario, multiple groups simultaneously show rising lag right after a broker disk error event. Cross-group evidence strengthens a platform-issue hypothesis. Even so, correlate the partitions served by that broker rather than concluding the entire cluster is down from a single CPU chart.

### 2.2. Common Misinterpretations

- Low broker CPU does not prove every read/write operation is fast; inspect I/O, network, errors, and request latency.
- A drop in incoming message rate does not prove user demand dropped; the producer or metrics collection path may have stopped.
- The number of messages retained in a topic does not equal the number of unprocessed messages for a consumer group.
- Replica lag and consumer lag belong to two different relationships: replication between replicas versus consumption progress of an application.
- KRaft metadata changes are not a measure of order completion time.

In practice: when a broker chart has a line whose name contains `lag`, open the metric description, emitter, and tags before placing it in a panel labeled "pending orders."

## 3. Consumer Lag Requires an Offset Reference and a Consumer Group

### 3.1. Formulas Must Use a Consistent Convention

For a simple Kafka example, use:

```text
H(p)    = broker-side reference offset of partition p
C(g,p)  = committed offset of group g on partition p
L(g,p)  = H(p) - C(g,p)
```

Here both `H` and `C` use the next-position convention rather than taking the last message offset on one side and the next position on the other. The Datadog Kafka Consumer check reads stored consumer offsets and broker high-water offsets to compute `kafka.consumer_lag`; this is a gauge, not a monotonically increasing counter. [Kafka Consumer documentation](https://docs.datadoghq.com/integrations/kafka-consumer/).

For example, a partition with contiguous messages from offset 0 to 999:

```text
H = 1,000
C = 920

Lag by committed offset = 1,000 - 920 = 80 offsets
```

If the workflow only commits after processing finishes, position 920 indicates recovery will resume at 920. Do not assume "message 920 has already finished processing" and arbitrarily add or subtract one message.

Apache Kafka distinguishes `position`, which advances automatically when `poll()` returns records, from the committed position used on recovery. Offsets can also be non-contiguous, for example due to compaction or transactions. Therefore, offset difference is not always the exact count of pending business messages. [KafkaConsumer: Offsets and Consumer Position](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

### 3.2. Read Position Differs from Committed Position

Add `P(g,p)`: the client's current read position.

```text
H = 1,000
P = 990
C = 920

Distance by read position      = 10
Distance by committed position = 80
```

Both numbers can be valid. If the consumer has fetched records into memory but has not finished the batch yet, the distance by read position is smaller than the distance by committed offset.

The Kafka client metric `records-lag-max` is based on the current offset, not the committed offset. When comparing this metric with an external commit-based measurement, explicitly note the difference in reference point. [Apache Kafka: Consumer monitoring](https://kafka.apache.org/41/operations/monitoring/).

From the example above, three possibilities must be distinguished:

1. The worker has processed 70 messages fine and is waiting for the commit interval; business results may already be done.
2. The worker has only read 70 messages and is waiting to write to the database; the work is still inside the application.
3. The worker commits early and hands work off to an internal queue; commit-based lag drops while business backlog keeps growing.

Thus, a dashboard may need offset lag, in-flight task count, and successfully persisted outcomes. No single reading applies to every framework without knowing when the application commits.

### 3.3. A Topic Does Not Have a Single Lag for All Consumers

One topic can serve groups `billing`, `analytics`, and `fraud-check`. Each group has independent progress; the analytics group being slow does not prove the billing group is slow.

In the standard consumer group model, partitions are assigned across members within the same group. Therefore, adding consumers does not necessarily make a hot partition process faster; you need to understand the processing mechanism and key distribution. [KafkaConsumer: Consumer Groups](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

A useful investigation key tuple for this example is:

```text
environment + cluster + topic + consumer_group + partition
```

If two clusters both have a topic `orders.created`, filtering only by topic can mix two unrelated incidents. Cluster identifier tags must be consistent across broker charts, lag charts, and runbooks.

## 4. Total Lag, Slowest Partition, and Rate of Change

### 4.1. An Average Can Hide a Hot Partition

Suppose group `billing` has the following data:

| Partition | Reference offset | Committed offset | Lag |
| --- | ---: | ---: | ---: |
| 0 | 100,000 | 99,990 | 10 |
| 1 | 100,000 | 99,990 | 10 |
| 2 | 500,000 | 410,000 | 90,000 |
| 3 | 100,000 | 99,990 | 10 |

Derived values:

```text
Total lag         = 90,030 offsets
Max partition lag = 90,000 offsets
Average lag       = 22,507.5 offsets
```

If the system had 96 more partitions with almost zero lag, the average across 100 partitions would drop to roughly 900 offsets, while one partition remained stuck with 90,000 offsets. Therefore, look at both the group total and the maximum partition simultaneously.

Summing across partitions within the same group represents the volume of positions behind the reference offset. Summing across multiple groups represents multiple independent reading obligations; it can count the same message multiple times. Label it "total lag of selected groups" if you truly need that sum.

Do not sum a lag gauge across sample timestamps and call it "failed messages per day." A message waiting 10 minutes appears repeatedly across multiple samples. The area under a backlog curve may have specific analytical meaning, but its unit is offset-time, not unique messages.

### 4.2. Whether Lag Is Rising or Falling Matters More Than a Snapshot

For the same partition/group scope over a stable interval:

```text
Approximate lag slope
  = broker reference advance rate - consumer offset advance rate
```

Example:

```text
Incoming rate     = 6,000 offsets/second
Commit rate       = 5,000 offsets/second
Approximate slope = +1,000 offsets/second

After 60 seconds, lag grows by about 60,000 offsets
```

This is a simple model for contiguous data without topic resets or recreation. The commit advance rate is the milestone advance rate, not automatically equal to the number of successful business outcomes. Batch commits can also give the lag curve a sawtooth shape.

If incoming traffic stops, a stalled worker can keep lag flat instead of growing further. An alert relying solely on positive slope will miss this case. Monitor backlog level, data age, and signs of consumer progress together.

### 4.3. Draining a Backlog Requires Spare Capacity

Suppose lag is 120,000 offsets with contiguous data:

```text
Incoming rate                = 6,000 offsets/second
Sustainable processing rate  = 8,000 offsets/second
Spare capacity               = 2,000 offsets/second

Approximate backlog drain time
  = 120,000 / 2,000
  = 60 seconds
```

Dividing `120,000 / 8,000 = 15 seconds` ignores new data continuing to arrive. If the incoming rate equals or exceeds the processing rate, the spare-capacity formula yields no finite recovery time.

To use this estimate in an investigation, record the assumptions: unchanged configuration, reasonably steady rates, no severe partition skew, no retries creating extra work, and a target system able to sustain that rate. A forecast without assumptions easily leads operations teams to wait for a recovery that will not occur.

## 5. Offset Lag Does Not Automatically Convert to Latency in Seconds

### 5.1. Same Count, Different Data Age

Two groups are both behind by 10,000 offsets:

| Hypothetical scenario | Stream characteristics | Interpretation |
| --- | --- | --- |
| Stream A | Just received a burst of 20,000 events in one second | Backlog may be very fresh |
| Stream B | Received one event per second over many hours | Part of the backlog may be very old |
| Stream C | One failing message blocks a partition from advancing | A small count can still delay one customer for a long time |
| Stream D | Consumer already read records; thousands of internal tasks remain | Offset lag can be low even though work is unfinished |

Dividing `lag / incoming rate` only yields an assumption-bound estimate; it does not reconstruct per-message timestamp history. When the incoming rate is 0, the division is undefined; nor can the result serve as p95 or the age of the oldest message.

For example, 6,000 messages arrive in 2 seconds and then the producer pauses for 10 minutes. Using only the incoming rate from the most recent minute puts 0 in the denominator. The backlog is still real and continues aging.

### 5.2. Distinguish Three Time Quantities

- **Age of unfinished message:** current time minus the chosen start time of a still-pending event.
- **Latency of message reaching a measurement point:** recorded time at the measurement point minus that message's start time.
- **Estimated backlog drain time:** forecast from remaining volume and spare processing capacity.

The three quantities answer three different questions: how old the waiting data is, how slow passed data was, and when the system might catch up.

Datadog publishes `kafka.estimated_consumer_lag` in seconds via Data Streams Monitoring. The `data_streams.kafka.lag_seconds` and `data_streams.kafka.lag_messages` metric families describe the gap between tracked produce and consume activity. Do not combine metric families into one series without checking their source and measurement points. [Kafka Consumer metrics](https://docs.datadoghq.com/integrations/kafka-consumer/), [DSM Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Name widgets with clear units and sources, such as "Committed Lag — offsets" and "Time Lag — DSM." Avoid relabeling offsets as seconds just by changing axis formatting.

## 6. End-to-End Latency Must Be Anchored to Start and End Points

### 6.1. Establish a Measurement Contract Before Choosing Metrics

For the invoicing problem, milestones can be defined as:

```text
t0: API accepts valid request
t1: producer starts sending event
t2: consumer receives event
t3: invoice result is durably written
t4: notification is acknowledged by provider
```

From there:

```text
Send-to-receive latency      = t2 - t1
Invoice processing time      = t3 - t2
Invoice business latency     = t3 - t0
Latency to notification ack  = t4 - t0
```

A measurement stopping at `t2` excludes database write time. An acknowledgment at `t4` is also not necessarily when the user reads the notification. Boundaries must accurately reflect what the system observes.

A minimal "measurement contract" should record:

| Attribute | Lesson example |
| --- | --- |
| Event population | Orders accepted by the API requiring invoice creation |
| Start | Time the API confirms acceptance |
| Successful end | Invoice result durably stored |
| Unit | Seconds |
| Processing attempt | One final outcome per logical event |
| Retries | Retain the original start time to measure total wait time |
| Replays | Categorize separately from live traffic |
| Failures / unfinished | Tracked with supplemental counts and waiting age |

These definitions are design choices for the example, not built-in tags or boundaries of every integration.

### 6.2. DSM Measures the Tracked Path Segment

In `data_streams.latency`, `pathway_type:full` measures from the data source to the tracked endpoint; `edge` describes the segment between two services; `partial_edge` has one unknown side; `internal` describes the interval from consume to the next produce within a service. The `start` and `end` tags define the scope. [DSM Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

If a pathway ends when `billing-worker` receives the message, do not label it "invoice saved." For the business requirement at `t3`, verify the actual checkpoint and consider adding an application metric where write success is confirmed.

Data Streams Monitoring relies on client instrumentation and has compatible SDK requirements; broker metrics alone do not provide cross-pipeline latency measurements. DSM documentation also notes that some multi-threaded workflows require manual instrumentation for accurate measurements. [DSM Overview and Limitations](https://docs.datadoghq.com/data_streams/).

An APM span for a database query helps explain a slow processing step, but that span's duration does not include the time the message waited in the queue before the consumer received it. During an investigation, use traces to identify time spent inside instrumented code, then correlate with queue and pathway metrics.

### 6.3. Clocks, Retries, and Processing Branches Can Change Measurement Meaning

If you measure manually using timestamps passed across multiple machines, clocks must be synchronized. Wall-clock subtraction between two machines with clock skew can yield wrong or even negative values. Monotonic clocks are suitable for measuring intervals within the same process, not for sending a monotonic value from machine A to machine B and subtracting directly.

Do not assume a Kafka record's timestamp is the business origination time. Know which field represents event creation and which represents replay or broker append time. Kafka has configurable message timestamp types; inspect topic configuration instead of guessing from field names. [Apache Kafka: Topic configuration](https://kafka.apache.org/41/configuration/topic-configs/).

With retries, if each retry resets the start timestamp, charts may show only the final attempt's duration. For example, an order waits 10 minutes before a retry succeeds in 100 ms: the customer waited over 10 minutes, even though a per-attempt metric reports 100 ms.

When an event splits into two branches, explicitly define whether the end milestone is one specific branch or both branches completing. Measuring only a fast email branch cannot back a guarantee on the slower accounting-ledger branch.

## 7. Percentiles Must Be Paired with Progress and Counts

### 7.1. Fast Completions Do Not Represent Stuck Messages

Suppose in one minute:

```text
9,900 events complete in 0.2 seconds
100 events are still pending, already over 5 minutes
```

If metrics are emitted only upon completion, the 100 unfinished events have not contributed final latency samples. The p95 of the completed set can still look great. This is a consequence of sample selection, not proof that those 100 events meet the objective.

Therefore, latency tracking should be accompanied by:

- Number of events accepted at the source.
- Number of successful completions.
- Number of final failures or messages routed to error streams.
- Unfinished backlog volume and waiting age, if the application can measure them.
- Instrumentation status and telemetry data presence.

Reconciling counts requires matching event populations and deduplication policies. In a system with filtering, aggregation, or splitting, inbound message counts do not have to equal outbound message counts. Write down the expected relationship before turning a difference into an alert.

### 7.2. Do Not Add or Average p95 Values

Consider two consecutive segments A and B. The slowest events in A are not necessarily the slowest events in B. Therefore:

```text
p95(A + B) cannot be derived as p95(A) + p95(B)
```

Similarly, averaging each worker's p95 does not yield the p95 of the whole event population. A worker processing 10 samples and a worker processing 100,000 samples do not have equal weight.

Datadog distribution metrics support computing percentiles over aggregated samples, and percentile calculation must be enabled for the relevant metric. For custom metrics, emit latency samples as distributions rather than emitting pre-computed "p95" values and averaging them on a dashboard. [Distribution metrics](https://docs.datadoghq.com/metrics/distributions/).

For a goal such as "99% of orders have invoices created in under 30 seconds," p99 latency is one perspective. To evaluate completely, define failed events, overdue unfinished events, and the objective's denominator; a percentile of successful completions alone does not capture those cases.

## 8. Collecting the Three Signal Layers in Datadog

### 8.1. Scoped Lag Configuration for the Lab Exercise

Example configuration for a Kafka lab environment with a Datadog Agent:

```yaml
# conf.d/kafka_consumer.d/conf.yaml
init_config: {}

instances:
  - kafka_connect_str:
      - kafka-1.lab.internal:9092
      - kafka-2.lab.internal:9092
    consumer_groups:
      billing:
        orders.created: []
    tags:
      - env:lab
      - kafka_cluster:orders-lab
      - team:commerce
```

This is a lab example using a pre-configured listener and does not include SASL/TLS settings. `kafka_cluster` here is a custom convention tag, not a guarantee that every source emits this tag. In secured environments, add compatible authentication and properly scoped observation permissions; never weaken security just to make an example run.

In the official example configuration, an empty partition list collects partitions for the chosen topic; `tags` attaches tags to instance data. Check the sample config matching your installed integration version. [Official Kafka Consumer configuration](https://raw.githubusercontent.com/DataDog/integrations-core/master/kafka_consumer/datadog_checks/kafka_consumer/data/conf.yaml.example).

After loading the configuration per your Agent workflow, verify:

```bash
sudo datadog-agent status
```

Look for `kafka_consumer`, check for connection/permission errors, and confirm `kafka.consumer_lag` appears for the right group. Avoid having multiple Agents collect the same group configuration unintentionally; in Kubernetes, cluster checks can be organized according to deployment architecture. [Verify Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

This lab needs only one collector collecting lag for this scope. If two collectors emit the same measurement with two different host tags, a `sum` can double-count. Do not fix duplication by arbitrarily switching every chart to `max`; clarify collection ownership first.

### 8.2. Instrument Producer and Consumer When DSM Is Needed

Example for a Java service with a managed tracer and available Agent:

```bash
export DD_SERVICE=billing-worker
export DD_ENV=lab
export DD_VERSION=lab-01
export DD_DATA_STREAMS_ENABLED=true
export DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true

java -javaagent:/opt/datadog/dd-java-agent.jar -jar billing-worker.jar
```

Enable this on the producing/consuming services you want to observe, not only on brokers. This is a lab launch pattern; JAR paths and how variables are passed depend on your platform. The Java documentation lists minimum Agent, tracer, and library versions per technology. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

For Kafka, DSM propagates context via headers. Documentation currently notes that `kafka-clients` 3.7.x has lag-generation limitations; Java Kafka Streams also has partial support. Therefore, "having traces" is not enough to assume every DSM metric must appear. Check the compatibility matrix against your actual library and version. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

If an application creates a new message while dropping required headers or passing work through unsupported async constructs, verify pathway continuity. Data appearing on only one segment should be labeled as covering that segment.

Kafka Console is an additional capability with its own deployment requirements; do not treat enabling console flags as proof that applications are instrumented for cross-stream latency. Consult current requirements before enabling in real environments. [Kafka Console setup](https://docs.datadoghq.com/data_streams/kafka/setup/).

### 8.3. Add Business Measurements When Boundaries Extend Further

If the target ends at the database, you can design an application metric:

```text
Name: commerce.invoice.completion_latency_seconds
Type: distribution
Sample: durable_completion_time - original_accepted_time
Bounded tags: env, service, pipeline, outcome
```

Emit samples only after a completion signal matching the application's persistence mechanism. Set `original_accepted_time` according to the measurement contract; replays and invalid timestamps must be classified, never silently set to 0.

A DogStatsD datagram illustrating a distribution sample:

```text
commerce.invoice.completion_latency_seconds:12.4|d|#env:lab,service:billing-worker,pipeline:orders-to-invoice,outcome:success
```

`d` is the distribution type in the DogStatsD protocol. This example only illustrates the payload; real applications should use an appropriate client library and verify delivery to the Agent. [DogStatsD datagram format](https://docs.datadoghq.com/extend/dogstatsd/datagram_shell/).

Do not send individual order IDs as metric tags. IDs are useful for finding a specific event in logs/traces or business systems; aggregated metrics should use stable dimensions with controlled cardinality.

## 9. Queries Must Preserve Scope and Aggregation Semantics

The following queries use the lab tags declared above. Check available tags in Metrics Explorer; do not assume a metric from DSM, a cloud integration, and the Agent all carry the same tag set.

### 9.1. Total Lag Within a Group

```text
sum:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic}
```

Purpose: observe total lag by topic for the selected group, assuming no duplicate collection. Results preserve offset/message lag units per the metric source, not the count of unique orders.

### 9.2. Slowest Partition

```text
max:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic}
```

Purpose: see the largest lag across partitions within each topic. To pinpoint the culprit, open a breakdown chart:

```text
max:kafka.consumer_lag{env:lab,kafka_cluster:orders-lab,consumer_group:billing} by {topic,partition}
```

The first chart stays compact for operations; the second helps isolate the bottleneck. If you change the group or cluster in a filter, check the scope across all related widgets.

### 9.3. Latency by Pathway

When the metric exists and percentiles are supported/enabled for the scope in use:

```text
p95:data_streams.latency{env:lab,start:orders-api,end:billing-worker,pathway_type:full}
```

This example measures the segment recorded by DSM up to `billing-worker`. Widget notes must state the exact endpoint. If `orders-api` is not actually the origin of the instrumented pathway, the query may return no data; do not tweak filters just to get a green line while ignoring its meaning.

To observe the custom business metric from earlier:

```text
p95:commerce.invoice.completion_latency_seconds{env:lab,pipeline:orders-to-invoice,outcome:success}
```

The two lines can differ because they have different boundaries and sample populations. Do not subtract two percentiles to claim "database time"; use direct measurements or appropriate traces for that segment.

### 9.4. Two Aggregations to Read Separately

In a metric monitor, spatial aggregation across series and temporal aggregation across the evaluation window are two separate choices. Choosing `max by partition` and `avg over last 5 minutes` does not mean "every point in 5 minutes exceeded the threshold." [Metric monitor](https://docs.datadoghq.com/monitors/types/metric/).

For example, five per-minute values are `0, 0, 0, 0, 100,000`. The average is 20,000, while the maximum is 100,000. Both are accurate, but one emphasizes sustained levels and the other emphasizes peaks.

Do not use `rate()` or `as_rate()` to turn any lag gauge into a processing rate. Studying backlog slope requires understanding transformations, sampling intervals, resets, and commit noise; the resulting label must also be rate of change in lag over time.

## 10. Dashboards and Alerts Aligned with Operational Purpose

### 10.1. A Layout Sufficient for Investigation

| Area | Contents | Usage |
| --- | --- | --- |
| Impact | Latency to business destination, completions, failures, waiting age | Identify affected customers or data |
| Progress | Group total lag, partition max, incoming rate, consumer advance | Distinguish fresh backlog, long-lived backlog, and partition skew |
| Platform | Broker resources, partition availability, replicas, and errors | Find platform limits that may explain the incident |
| Application | Workers, GC, pools, DB/API calls, retries | Find which processing step causes slowness |
| Context | Version deployments, rebalances, schema/config changes | Identify coincident events to verify |

Keep all charts on the same time range and time zone. Always display units (`ms` or `s`); 5,000 ms and 5 s are equal, but a threshold entered in the wrong unit can be off by 1,000x.

On a lab dashboard, you might set an example target of invoice completion under 30 seconds. Offset-based lag thresholds must reflect actual rates and distributions; there is no fixed rule that "1,000 offsets always equals 30 seconds."

### 10.2. Use Multiple Purpose-Built Alert Types

| Alert goal | Illustrative condition | Primary handling team |
| --- | --- | --- |
| Broker availability degradation | Partition unable to serve | Kafka platform team |
| Consumer group falling behind | Sustained high lag or a stalled partition | Consumer-owning team |
| Business impact | End-destination latency exceeds objective | Pipeline-owning team |
| Few stuck messages | Waiting age exceeds limit despite small total lag | Application/business team |
| Loss of observability | Expected metrics stop arriving | Collection team and related services |
| Loss of source traffic | No events when business schedule expects traffic | Producer team |

Datadog provides templates for time-based consumer lag, offline partitions, and lag approaching retention. Treat templates as starting points, then define windows, scope, and recipients for your system. [Kafka monitors and automation](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

When lag approaches retention limits, evaluate the risk of losing unread data, not just latency SLO breaches. Do not reset offsets or purge backlog just to make charts drop; those actions alter data semantics and can discard work that must be processed.

### 10.3. Missing Data Must Be Interpreted Separately

Three situations can occur:

1. A healthy producer emits no events because it is outside business hours.
2. A consumer stops emitting data because its process or instrumentation failed.
3. The Agent or telemetry pipeline is disrupted.

All three can create gaps on a chart, yet they require different responses. For metrics expected to always exist, configure explicit missing-data behavior. Datadog notes that a monitor that has never seen data for a new scope will not automatically detect every unappeared source. [No data configuration](https://docs.datadoghq.com/monitors/configuration/).

Do not replace missing latency with 0 to mean "no slow messages." When there are no completion samples, check throughput, progress, and health before concluding. Also do not apply a 24/7 no-traffic alert to a topic used only on a daily schedule without accounting for that schedule.

## 11. Lab Exercise: Creating Three Delay Patterns in a Lab Environment

The goal of this exercise is to read signals and explain differences—not to tune brokers or alter production data.

### 11.1. Preparation

Use a lab pipeline containing:

- A topic `orders.created` and group `billing`.
- A producer generating controlled load, e.g., 100 messages/second.
- A consumer whose processing delay can be tuned via lab configuration.
- A clearly defined invoice completion point.
- Datadog collecting broker metrics, lag, and appropriate latency measurements.
- Logs containing event correlation IDs in an approved format.

Record before testing: partition count, worker count, commit policy, timestamp source, application version, and metric collection interval. You do not need to read sensitive message payloads to compare backlogs.

A results recording table:

| Test | Broker | Group/partition lag | Latency to destination | Completion count | Explanation |
| --- | --- | --- | --- | --- | --- |
| Normal | Record value | Record value | Record value | Record value | Record hypothesis |
| Pause consumer | Record value | Record value | Record value | Record value | Record hypothesis |
| Slow down processing | Record value | Record value | Record value | Record value | Record hypothesis |
| Delay after read point | Record value | Record value | Record value | Record value | Record hypothesis |

### 11.2. Test A: Stop Consumer, Keep Producer Running

Pause the consumer using the lab environment's management mechanism. Keep the producer sending 100 messages/second for 60 seconds, provided the environment has sufficient resources and no errors occur.

Simple-model expectation: lag increases by about 6,000 offsets across monitored partitions. The broker may remain normal. Completion metrics drop or stop, while completion percentiles may have no new samples.

Restart the consumer and observe lag and completion rate. If the consumer processes 150 messages/second while the producer continues emitting 100, spare capacity is 50; draining 6,000 messages is expected to take about 120 seconds, under the stated assumptions.

Record differences between expected and observed values: batch commits, startup time, rebalances, partition skew, or telemetry delay can make actual curves differ from the simple model.

### 11.3. Test B: Increase Consumer Processing Time

In the lab configuration, add a controlled wait before writing the result. Keep the producer rate unchanged.

If commits occur after completion, committed lag can rise. If the consumer prefetches records, read-position lag may stay lower. Broker metrics do not necessarily change significantly.

Open available APM traces or logs to identify which worker step holds the time. Looking only at the broker makes it hard to explain why completion time increased.

After the test, restore processing time to baseline. Verify that the backlog is draining and business outcomes continue to be produced—not just that the process restarted.

### 11.4. Test C: Work Continues After the Read/Commit Point

Use a pre-designed lab mode: the worker reads and hands work to an internal asynchronous step; the result-writing step is slowed down. Do not alter production commit policies to create this test.

Observe the three groups:

```text
Broker: may remain normal
Offset lag: may stay small
Internal work and latency to destination: increase
```

Explain which measurement points have been crossed and which have not. If the DSM pathway stops at message receipt, that measurement does not include the subsequent write step. Cross-check against the business completion metric.

The exercise succeeds when the learner can explain the discrepancy using measurement boundaries rather than calling one set of metrics wrong simply because it differs from another.

### 11.5. Concluding the Lab

Stop the test load, restore lab settings, and verify group progress. Record successful outcomes, errors, remaining backlog, and completion times. Tag replays or test data so future dashboard viewers do not mistake them for real traffic.

The learning deliverable is a snapshot or note with scope, time range, units, and assumptions, plus a conclusion such as: "Broker shows no clear bottleneck; partition 2 of group billing is not advancing while the worker waits on the database." This conclusion guides the next investigative step without overclaiming from the data.

## 12. A Short Investigation Workflow When an Alert Fires

### Step 1: Verify the Telemetry Is Trustworthy

Check time range, scope, units, latest data timestamp, and post-deploy tag changes. A line disappearing right after changing `service` may be an identity change rather than recovery.

### Step 2: Determine Impact and Boundaries

Ask how far data is delayed: unread in Kafka, read but unpersisted, or persisted but not yet forwarded to the next system? Compare outcome counts and waiting age against defined targets.

### Step 3: Isolate Group and Partition

Compare total lag, partition max, and trend. Check worker assignments, rebalances, repeated errors, and changes in key distribution. If one partition is hot, adding replicas will not automatically fix it.

### Step 4: Correlate Broker, Application, and Target System

| Evidence pattern | Hypothesis to verify | Next check |
| --- | --- | --- |
| Multiple groups delayed, broker shows serving errors | Shared platform or network issue | Affected partitions/brokers, error logs, and resources |
| One group delayed, broker stable | Worker or downstream target of that group | Pools, GC, queries/APIs, and retries |
| One partition markedly delayed | Key skew or blocking message | Data distribution, error logs by partition |
| Low lag, high business latency | Work occurring after read/commit milestone | Internal queues and completion steps |
| Lag drops sharply after config change | Catch-up or offset/scope change | Actual outcomes, change history, and offset positions |
| Good latency but no new outcomes | Sample set misses stalled messages | Source traffic, backlog, and collection health |

### Step 5: Choose an Evidence-Backed Action

You may need to fix slow queries, tune downstream limits, change key distribution, or increase worker capacity. Evaluate the impact on the target system: more workers can overload the database.

Do not use an offset reset as an "alert-clearing" operation. If data needs to be skipped or replayed, that is a data-processing decision with its own scope, owner, and outcome reconciliation plan.

### Step 6: Confirm Recovery Across All Three Layers

A solid recovery shows the serving platform is stable, the group continues advancing, and outcomes reach the destination on target. If lag dropped only because the producer stopped accepting new orders, the pipeline is not fulfilling its intended function.

## 13. Tags, Collection Volume, and Cost

Use dimensions that genuinely serve operational questions:

| Dimension | Usage |
| --- | --- |
| `env` | Separate lab, staging, and production |
| Cluster identifier | Avoid mixing identically named topics across clusters |
| `topic`, `consumer_group` | Locate consumption obligations and owning teams |
| `partition` | Investigate load skew and stall points |
| `service`, `version` | Correlate application changes where tags are present |
| `pipeline` | Bounded label for custom business metrics |

Pick a topic, group, and partition set deliberately before enabling full auto-discovery everywhere. Keep overview charts concise for on-call responders, and use partition detail for isolation.

Custom metrics are identified by name and tag value combinations, including host. Putting `order_id`, `message_id`, or unique timestamps into tags can make series counts explode rapidly. [Custom metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

For example, a metric with 2 environments, 3 pipelines, and 2 outcomes has at most 12 combinations if dimensions are independent and all occur. Adding a tag with millions of IDs changes the scale completely. Actual counts also depend on additional tags and collection methods; use this calculation for estimation, not as a billing invoice.

For logs, prioritize necessary diagnostic fields: group name, topic, partition, error type, processing duration, and approved correlation IDs. Do not log full payloads just in case a message needs searching; define content policies and retention based on investigation needs.

DSM and Kafka Console capabilities carry separate product and deployment prerequisites. When expanding, check entitlements, metric sources, supported scope, and newly generated data volume; do not assume every advanced metric is included in a basic Agent configuration.

## 14. Self-Check

1. **Do low broker CPU and rising lag contradict each other?**  
   No. The consumer or downstream system may be processing slowly; check partition scope and application evidence.

2. **Can two charts reporting lag 10 and lag 80 both be right?**  
   Yes, if they use different read-position and committed-position references. Also check scope and sample timestamps.

3. **How many seconds does 10,000 offset lag correspond to?**  
   Not enough information to know. You need timestamps or appropriate time measurements; rate-based estimates require assumptions.

4. **Does lag equal to 0 prove invoices were saved?**  
   Only if the progress milestone and application design support that conclusion, backed by outcome evidence. Reading/committing alone does not prove downstream steps finished.

5. **Does p95 of successfully completed events prove no events are stuck?**  
   No. Unfinished events may not have emitted samples yet; check progress, counts, and waiting age.

6. **Should you sum per-segment p95s to get pipeline-wide p95?**  
   No. Measure or aggregate over data representing the full path and event population.

7. **After scaling workers, lag drops but database errors rise—has the system recovered?**  
   No. Recovery must include outcomes reaching the destination and stability of related components.

When using Datadog for data flows, keep three questions in parallel: can the broker serve, how far has the consumer progressed, and has data reached its destination on time? Answers become actionable when every chart line clearly states its source, scope, unit, and measurement boundaries.