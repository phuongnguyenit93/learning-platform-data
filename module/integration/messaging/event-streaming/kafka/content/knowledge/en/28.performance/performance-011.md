# Identifying Bottlenecks with Metrics Before Changing Configurations

Kafka can slow down for many distinct reasons: producers generate records faster than brokers can ingest, brokers wait on disk or network, followers lag behind leaders, consumers fetch insufficient data, business processing takes too long, or a few partitions run hot. All of these causes can yield identical surface symptoms: falling throughput, rising latency, and growing consumer lag.

Effective performance tuning starts with measurement. Establish a baseline for the workload, pinpoint which metrics shift together when issues occur, isolate the congested component, and test your hypothesis with one controlled change. Raising threads, buffers, partitions, or batch sizes before identifying the bottleneck often just relocates queues elsewhere, inflating memory usage, tail latency, or durability risks.

## 1. Performance Encompasses Multiple Objectives

No single metric represents Kafka performance. Distinguish:

| Objective | How Measured | Question to Answer |
|---|---|---|
| Throughput | records/s, messages/s, bytes/s | How much data does the system process per second? |
| Latency | p50, p95, p99, max | How long must a record/request wait? |
| Backlog | Consumer lag, queue depth, pending records | Where is work piling up? |
| Availability | Error rate, offline partitions, timeouts | Are requests served reliably? |
| Durability | ISR, `acks`, replication, transaction errors | Do write acknowledgements meet requirements? |
| Resource efficiency | CPU, memory, disk I/O, network | Which resources are saturated or underutilized? |
| Fairness | Per-partition throughput, skew | Is one partition or broker carrying uneven load? |

A system with high throughput yet excessive p99 latency still fails its SLO. Conversely, cutting latency by weakening `acks` or replication compromises durability. Before tuning, define business targets and non-negotiable guardrails.

## 2. Path of a Record and Potential Bottlenecks

A producer → broker → consumer pipeline crosses multiple queues and processing stages:

~~~mermaid
flowchart LR
    A[Application] --> B[Producer accumulator]
    B --> C[Network request]
    C --> D[Broker request queue]
    D --> E[Broker processing]
    E --> F[Partition log / disk]
    F --> G[Replication to followers]
    E --> H[Produce response]
    G --> I[Consumer fetch]
    I --> J[Consumer application]
    J --> K[Database / downstream]
~~~

| Location | Symptom | Metrics to Inspect |
|---|---|---|
| Application/producer | Records wait before sending | `record-queue-time`, `bufferpool-wait-time`, `buffer-available-bytes` |
| Producer network | Slow or failing requests | `request-latency`, `request-rate`, `retry-rate`, `error-rate` |
| Broker queue | Requests wait before execution | `RequestQueueTimeMs`, request queue size, network processor idle |
| Broker processing | Broker CPU busy or slow processing | `LocalTimeMs`, request handler idle, CPU |
| Disk/log | Slow appends or fetches | Disk latency, IOPS, utilization, log flush metrics |
| Replication | Followers fall behind | ISR, replication bytes, follower fetch latency |
| Consumer fetch | Insufficient data retrieved | Fetch latency, fetch rate, bytes consumed |
| Consumer processing | Records polled yet slow to process | `records-consumed-rate`, processing duration, application queues |
| Downstream | Slow DB/API stalls consumers | DB pool wait, HTTP latency, retry/error rates |

Do not assume large consumer lag always means consumers need more instances. Lag can stem from sudden producer spikes, slow broker fetches, partition skew, or consumers waiting on a downstream database.

## 3. Establishing a Baseline Before Changing Configs

A baseline captures the system when workload and configuration are in a known normal state. Without a baseline, you cannot tell whether a metric is anomalous or simply characteristic of the workload.

Record at minimum:

- Kafka broker/client versions and key configs.
- Broker count, partition count, replication factor, and leader placement.
- Producer count, consumer count, consumer groups, and subscriptions.
- Average record size, size distribution, and key distribution.
- Produce/consume throughput in records/s and bytes/s.
- p50/p95/p99 producer latency, consumer processing latency, and end-to-end latency.
- Per-partition consumer lag and age of the oldest unprocessed record.
- CPU, heap, GC, disk latency/throughput/free space, and network throughput.
- ISR, under-replicated partitions, offline partitions, and producer error rates.
- Timestamps of deployments, rebalances, reassignments, backups, or batch jobs.

Measure across a span representing peaks, off-peaks, and batch cycles. Record using consistent timezones and synchronized host clocks to align timelines.

### Baselines Must Tie to Workloads

Two benchmarks are comparable only under equivalent conditions:

- Identical broker and partition counts.
- Identical replication factor, `acks`, and compression.
- Identical record sizes, key distribution, and schemas.
- Identical producer/consumer counts and concurrency.
- Identical retention, transaction, and security settings.
- Identical storage/network classes and background load.

When workloads differ, latency shifts may reflect data shape changes rather than configuration changes.

## 4. Use p95/p99 Instead of Relying on Averages

Averages conceal small groups of very slow requests. For example, 99 requests at 5 ms and one request at 500 ms average roughly 10 ms, yet users hit 500 ms tail latency.

| Percentile | Interpretation | Operational Value |
|---|---|---|
| p50 | Half of requests are faster than this | Typical latency |
| p95 | 95% of requests are faster than this | Common tail latency |
| p99 | 99% of requests are faster than this | More severe tail latency |
| max | Slowest request in the window | Easily dominated by single outliers |

Always inspect latency alongside throughput and error rates. Rising p99 paired with falling throughput points to saturation; rising p99 paired with rising throughput may reflect load-induced queueing. Looking at latency alone cannot distinguish the two.

Do not add per-stage percentiles to infer end-to-end percentiles. The p99 of producer requests, broker queues, and database queries can belong to entirely different events. Measure end-to-end p99 directly via traces or timestamps with correlation/event IDs.

## 5. Producer Metrics: Client or Broker Bottleneck?

Producers batch records inside the accumulator before transmitting. When brokers slow down or the network saturates, buffers fill; `send()` begins blocking for buffer space and application-side latency rises.

Common producer metrics to inspect:

| Metric | Meaning | Anomaly Signs |
|---|---|---|
| `record-send-rate` | Records sent per second | Drops while application keeps generating events |
| `byte-rate` | Outbound byte rate | Fails to scale with record rate |
| `request-rate` | Requests sent to brokers per second | Very high with tiny batches |
| `request-latency-avg`/`max` | Time to broker and back | Rises alongside broker queue/local/remote times |
| `record-queue-time-avg`/`max` | Time records wait in accumulator before send | Rises under heavy batching or slow brokers/network |
| `batch-size-avg` | Average batch size | Too small, inflating request overhead |
| `compression-rate-avg` | Compression efficiency | Poor ratio or excessive compression CPU |
| `buffer-available-bytes` | Remaining free buffer | Sustained near zero |
| `bufferpool-wait-time` | Wait time for buffer memory | Rising values signal producer backpressure |
| `record-retry-rate` | Record retry rate | Spikes may indicate timeouts or broker errors |
| `record-error-rate` | Record failure rate | Rising values signal unstable delivery |
| `produce-throttle-time-avg`/`max` | Broker throttling time on producer | Spikes when quotas trigger |

Exact JMX/client metric names and export formats depend on Kafka client version. Verify against your version's metric catalog before building dashboards.

### Reading Producer Metric Combinations

| Observation | Hypothesis to Verify |
|---|---|
| Low `buffer-available-bytes`, rising `bufferpool-wait-time` | Producer buffer undersized or brokers/network not draining batches fast enough |
| Rising `record-queue-time`, flat `request-latency` | Batching/linger or producer scheduling holding records |
| `request-latency` rises with broker `RequestQueueTimeMs` | Broker overloaded or request queues backing up |
| Small `batch-size`, high `request-rate` | Small records, low linger, or wide partition spread |
| Rising `retry-rate` and `error-rate` | Broker/network instability, timeouts, or ISR issues |
| Rising `produce-throttle-time` | Quotas capping the producer |

Do not increase `buffer.memory` simply because buffer wait rises. If brokers cannot keep up, larger buffers simply retain backlogs in heap longer and extend recovery time.

## 6. Broker Request Metrics: Queue or Actual Processing?

Kafka brokers divide request handling into stages: queuing, local processing, remote wait, and response sending. JMX `RequestMetrics` report timings per request type, such as `Produce`, `FetchConsumer`, and `FetchFollower`.

Common metrics:

| Metric | Meaning |
|---|---|
| `RequestQueueTimeMs` | Time request waits in the request queue |
| `LocalTimeMs` | Time broker spends on local processing |
| `RemoteTimeMs` | Time waiting on required remote operations, e.g., replication/remote responses |
| `ResponseQueueTimeMs` | Time response waits before transmission |
| `ResponseSendTimeMs` | Time sending response over the network |
| `TotalTimeMs` | Total request duration per broker metric definition |

Metrics are exported by request name and percentile, e.g., `Produce` or `FetchConsumer`. Exact ObjectNames and attributes depend on release and exporter.

### Decomposing Latency

~~~text
Request latency =
  queue time
  + local processing time
  + remote wait time
  + response queue time
  + response send time
~~~

This is a stage-breakdown view; do not sum independent stage percentiles to compute total percentiles. Inspect histograms/percentiles per stage to locate which stage shifted at the same timestamp.

| Rising Metric | Areas to Check |
|---|---|
| `RequestQueueTimeMs` | Request handler/thread capacity, CPU, queued requests |
| `LocalTimeMs` | CPU, disk append/read, lock contention, request types |
| Produce `RemoteTimeMs` | Follower replication, ISR, inter-broker network |
| `ResponseQueueTimeMs` | Network processor/response queue pressure |
| `ResponseSendTimeMs` | Network bandwidth, client receive rate, socket backpressure |

## 7. Broker Throughput and Request Rates

`BrokerTopicMetrics` indicate how much data brokers ingest and serve:

| Common Metric | Meaning |
|---|---|
| `BytesInPerSec` | Bytes produced into broker |
| `BytesOutPerSec` | Bytes fetched from broker |
| `MessagesInPerSec` | Incoming message/record count |
| `TotalProduceRequestsPerSec` | Produce request rate |
| `TotalFetchRequestsPerSec` | Fetch request rate |
| `FailedProduceRequestsPerSec` | Failed produce requests |
| `FailedFetchRequestsPerSec` | Failed fetch requests |
| `ReplicationBytesInPerSec` | Replication bytes received by broker |
| `ReplicationBytesOutPerSec` | Replication bytes sent by broker |
| `BytesRejectedPerSec` | Bytes rejected per metric/broker semantics |

Do not compare records/s while ignoring bytes/s. 10,000 100-byte records differ vastly from 10,000 1 MB records. Compression also separates wire bytes from uncompressed bytes.

Break down by broker and topic when exporter labels allow. Cluster aggregates can mask one hot broker or one high-throughput topic.

## 8. Request Handlers and Network Processors

Two metrics commonly viewed together:

- `RequestHandlerAvgIdlePercent`: fraction of time request handler threads are idle.
- `NetworkProcessorAvgIdlePercent`: fraction of time network processor threads are idle.

Sustained low values indicate the corresponding pool is busy. However, never increase thread counts from a single gauge alone.

| Sign | Possibility | Next Step |
|---|---|---|
| Low handler idle, rising `RequestQueueTime` | Request handlers falling behind | Check CPU, local time, request count, and thread pools |
| Low network processor idle, rising response queue/send time | Network processing or sockets congested | Check NIC, bandwidth, connection count, and response sizes |
| Both idle metrics low | Overall broker saturation | Identify CPU/network/disk and request mix |
| High idle yet high latency | Bottleneck in disk/remote dependencies or client side | Inspect stage metrics, OS, and clients |

`num.network.threads` and `num.io.threads` influence broker concurrency. Increasing them helps only after proving thread pools are the bottleneck and verifying spare CPU/memory for extra threads. More threads do not make disks or NICs faster.

## 9. Disk and Log I/O

Kafka writes logs sequentially per partition, though disk performance also depends on partition count, segment rolls, page cache, replication fetches, compaction, and retention deletion.

OS/disk metrics to watch:

| Metric | Meaning |
|---|---|
| Disk read/write throughput | Data read/written per second |
| IOPS | I/O operations per second |
| `await` / average I/O latency | Wait time per operation |
| Utilization | Device busy percentage |
| Queue depth | Pending I/O requests |
| Free space | Remaining disk capacity |
| Filesystem errors | Mount/I/O errors |

Do not conclude a disk bottleneck solely from 100% utilization; NVMe drives can sustain high throughput at 100% utilization. Compare latency, queue depth, throughput, and device specs.

Kafka metrics add log flush rate/time, log directory errors, and replica fetch throughput. On cloud volumes, also verify provisioned IOPS/throughput caps and burst credits.

### Signs of a Disk Bottleneck

- Produce `LocalTimeMs` climbs concurrently with disk write latency.
- Fetch latency climbs alongside disk read latency, especially on page-cache misses.
- Broker CPU stays low while requests wait on I/O.
- Follower replica fetch lag grows on a broker with slow disks.
- Disk queue depth and `await` spike during peaks.

Never enable per-message flushing or alter log flush policies to cure latency without understanding durability and filesystem semantics. Kafka relies heavily on the OS page cache and replication; forcing `fsync` frequently can severely degrade throughput.

## 10. Network Bottlenecks and Replication Traffic

Kafka shares the network across client produce/fetch, follower replication, controller traffic, and inter-broker operations. When client traffic and replication contend on the same NIC, throughput drops on both paths.

Monitor:

- Bytes/s and packets/s per NIC.
- Network utilization vs. line rate.
- Packet drops, errors, and TCP resets.
- RTT across brokers and between brokers/clients.
- Connection count and connection creation rate.
- `ReplicationBytesInPerSec`/`ReplicationBytesOutPerSec`.
- `ResponseSendTimeMs` and network processor idle.

When leader brokers push heavy replication to multiple followers, network egress can hit limits. When consumers sit far from the cluster, `BytesOutPerSec` and cross-zone transfers raise both cost and latency.

Do not diagnose networking solely from throughput approaching line rate; inspect retransmissions, RTT, and request stage latencies. A low-utilization link can still suffer packet loss or unstable routing.

## 11. Replication and Durability Metrics

`acks=all` producer performance depends on ISR replicas confirming writes per protocol. When followers lag, produce latency rises or producers fail if ISR drops below `min.insync.replicas`.

Monitor together:

- `UnderReplicatedPartitions`.
- `UnderMinIsrPartitionCount` if exported by your broker/version.
- `IsrShrinksPerSec` and `IsrExpandsPerSec`.
- `ReplicationBytesInPerSec` and `ReplicationBytesOutPerSec`.
- Follower fetch latency/rate.
- Producer `NotEnoughReplicas` and `NotEnoughReplicasAfterAppend`.
- Produce `RemoteTimeMs`.

If URP climbs alongside remote wait time, follower replication is likely part of the bottleneck. If URP is 0 while producer latency stays high, check broker local time, request queues, disk, and network.

Never switch `acks=all` to `acks=1` just to make latency dashboards look cleaner unless durability requirements changed. Nor should you lower `min.insync.replicas` to bypass `NotEnoughReplicas` errors when the cluster is missing replicas.

## 12. Consumer Metrics and Lag

Consumers can stall on fetching, deserialization, business logic, commits, or downstream dependencies. Separate consumer lag from processing latency.

Common client metrics:

| Metric | Meaning |
|---|---|
| `records-consumed-rate` | Records consumed per second |
| `bytes-consumed-rate` | Bytes consumed per second |
| `fetch-rate` | Fetch requests per second |
| `fetch-latency-avg`/`max` | Fetch request latency |
| `records-lag` / `records-lag-max` | Offset distance per consumer metric |
| `commit-latency-avg`/`max` | Offset commit latency |
| `assigned-partitions` | Assigned partition count |
| `heartbeat-rate` / `heartbeat-response-time-max` | Group coordinator communication health, if exposed by client |

Metric names/availability vary by consumer version and instrumentation. Do not assume every exporter follows the same naming convention.

### Consumer Lag Is Not Always Exact Remaining Record Count

Lag generally reflects the offset delta between log end and committed/current progress per metric definition. Compaction, transaction visibility, retention, `read_committed`, and offset gaps can make offset deltas differ from actually readable record counts.

Read consumer lag alongside:

- Records consumed per second.
- Processing time per record/batch.
- Commit latency and commit failures.
- Partition assignments and rebalances.
- Oldest pending event age or event-time lag if tracked by the app.
- Downstream DB/API latency and error rates.

If lag grows while consumer throughput also grows, producers are outpacing consumers. If lag grows while `records-consumed-rate` drops, consumers or fetch paths are stalling.

## 13. Partition Skew and Concurrency

Kafka distributes records across partitions. Traditional consumer groups cannot have multiple consumer members processing the same partition concurrently under standard assignment; active consumers are capped by assigned partition counts.

One hot partition can create large lag while other partitions sit idle. Aggregate consumer lag or total throughput hides this skew.

Inspect:

- `BytesIn`/`BytesOut` by topic-partition.
- Per-partition records/s if instrumented.
- Per-partition consumer lag.
- Key frequencies and partitioner behavior.
- Leader distribution across brokers.
- Consumer assignment and per-partition processing times.

If one key occurs very frequently, key-based partitioning routes all of those records to a single partition. Scaling consumer count will not solve a hot key. Redesigning keys/sharding may be necessary, while carefully weighing entity ordering.

Increasing partition count can change key-to-partition mappings for new records and affect ordering. That is a data design change, not mere performance tuning.

## 14. JVM, GC, and CPU

Both brokers and clients run on the JVM. Low CPU does not mean the application isn't bottlenecked; threads may be blocked on disk, network, or locks. High CPU is not necessarily an error either if throughput scales accordingly.

Monitor:

- Process CPU and container CPU throttling.
- Heap used/committed and old generation occupancy.
- Allocation rate.
- GC pause p95/p99 and Full GC count.
- Thread counts, blocked/waiting threads.
- Direct buffers/native memory where available.
- File descriptors and socket counts.

### Signs GC Is Causing Latency

- p99 latency spikes align with stop-the-world pauses.
- Network/handler idle drops or request queues grow during GC pauses.
- Heap regularly hits high thresholds.
- Full GC or allocation rate spikes sharply.

Do not raise heap immediately when seeing GC. Larger heaps can prolong Full GCs and retain objects longer. First inspect allocations, buffers, record sizes, batches, and leaks.

Containers need memory limits accommodating heap, direct memory, thread stacks, page cache, and native allocations. Kafka brokers rely on OS page cache; giving all RAM to the JVM heap degrades disk read performance.

## 15. Classifying Bottlenecks by Symptom

| Symptom | Accompanying Metrics | First Suspect Area |
|---|---|---|
| Producer p99 rises, buffer wait rises | Low `buffer-available-bytes`, high `bufferpool-wait` | Producer backpressure or slow brokers/network |
| Producer p99 rises, broker request queue rises | High `RequestQueueTimeMs` | Broker request capacity |
| Produce remote time rises, ISR shrinks | Replication lag, slow follower fetches | Replication/network/follower disk |
| High broker CPU, low handler idle | High `LocalTimeMs`, high request rate | CPU/handler saturation |
| Low broker CPU, high disk await | High I/O queue, rising local time | Storage |
| High broker network egress, rising response send time | NIC near limit, retransmits | Network |
| Consumer lag grows, consumed rate drops | Rising fetch latency or processing time | Consumer fetch/app/downstream |
| One partition lag high, others low | Per-partition throughput skew | Hot key/partition |
| Lag grows yet consumer metrics normal | Rising producer throughput | Ingress exceeds capacity |
| Latency spikes align with GC pauses | Anomalous heap/GC metrics | JVM memory/GC |
| Rising throttle time | Quota throttle metrics | Quota policy |

This is a diagnostic guide, not an automated diagnosis. Correlate timelines for every symptom and rule out alternatives.

## 16. Using CLI Tools to Inspect Load Distribution

### Inspect Partitions, Leaders, and Replicas

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic orders.events
~~~

This reveals partition count, leaders, replicas, and ISR. It does not replace per-partition throughput metrics.

### Inspect Per-Partition Consumer Lag

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group payments-service
~~~

Read `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG` alongside consumer status. While a group is rebalancing or lacks active members, numbers can shift between runs.

### Inspect Topic-Level Configs

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type topics \
  --entity-name orders.events \
  --describe \
  --all
~~~

Verify compression/retention/cleanup and `min.insync.replicas` overrides. Do not check only broker defaults because topics can carry per-topic overrides.

### Inspect Replica Log Directories

~~~bash
kafka-log-dirs.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --broker-list 1,2,3 \
  --topic-list orders.events
~~~

This inspects replica log directories and log sizes per broker; it does not report full device latency/IOPS. Pair with OS/cloud storage metrics.

## 17. JMX and Prometheus: Purposeful Collection

Kafka brokers and Java clients emit JMX metrics. Use JMX Exporter to expose metrics to Prometheus, or an appropriate telemetry agent.

Groups to collect:

| Component | Metric Groups |
|---|---|
| Broker requests | `RequestMetrics` for Produce/Fetch requests |
| Broker throughput | `BrokerTopicMetrics` |
| Replication | `ReplicaManager`, ISR, fetchers |
| Network | `SocketServer`, network processors, connections |
| JVM | Heap, GC, threads, process CPU |
| Producer | Buffers, batches, request latency, retries, throttles |
| Consumer | Fetch, records consumed, lag, commits |
| OS | CPU, disk, network, memory, file descriptors |

Do not export every MBean and label indiscriminately. Metric cardinality explodes when combining client ID, topic, partition, request, broker, and exception tags simultaneously. Retain only diagnostic dimensions; rely on logs/traces for per-request or per-record detail.

### Common JMX ObjectNames

Typical broker ObjectNames:

~~~text
kafka.server:type=BrokerTopicMetrics,name=BytesInPerSec
kafka.server:type=BrokerTopicMetrics,name=BytesOutPerSec
kafka.server:type=ReplicaManager,name=UnderReplicatedPartitions
kafka.server:type=ReplicaManager,name=IsrShrinksPerSec
kafka.server:type=KafkaRequestHandlerPool,name=RequestHandlerAvgIdlePercent
kafka.network:type=SocketServer,name=NetworkProcessorAvgIdlePercent
kafka.network:type=RequestMetrics,name=TotalTimeMs,request=Produce
kafka.network:type=RequestMetrics,name=RequestQueueTimeMs,request=Produce
~~~

Client metrics typically sit under producer/consumer domains tagged by client ID:

~~~text
kafka.producer:type=producer-metrics,client-id=orders-producer-1
kafka.consumer:type=consumer-fetch-manager-metrics,client-id=payments-consumer-1
~~~

Exact ObjectNames can differ by Kafka/client release, client ID, and exporter. Use JConsole/JMX tooling or the JMX Exporter endpoint to list real MBeans before writing rules. Some metrics are rate/time-window sensors with attributes like `Count`, `OneMinuteRate`, `MeanRate`, `50thPercentile`, `95thPercentile`, and `99thPercentile`; scrape the proper attributes rather than grabbing an arbitrary single value.

### Illustrative PromQL Examples

~~~promql
# Broker produce bytes/s
sum by (instance) (
  rate(kafka_server_brokertopicmetrics_bytesin_total[5m])
)

# Max consumer lag by group/topic
max by (group, topic) (
  kafka_consumer_group_lag
)

# ISR shrink rate
sum by (instance) (
  rate(kafka_server_replicamanager_isrshrinks_total[5m])
)
~~~

Exact metric names depend on JMX Exporter naming rules and mapping configs. These are illustrative query patterns; verify `/metrics` on your exporter to use real metric names and labels. Never deploy PromQL into production without confirming the series exist.

## 18. Benchmarking to Test Hypotheses

Benchmarks measure capacity and before/after effects, yet are valid only when the workload is representative.

Illustrative producer benchmark:

~~~bash
kafka-producer-perf-test.sh \
  --topic perf.orders \
  --num-records 1000000 \
  --record-size 1024 \
  --throughput -1 \
  --producer-props \
    bootstrap.servers=kafka-1:9092,kafka-2:9092 \
    acks=all \
    compression.type=lz4 \
    linger.ms=5 \
    batch.size=65536
~~~

Illustrative consumer benchmark:

~~~bash
kafka-consumer-perf-test.sh \
  --bootstrap-server kafka-1:9092 \
  --topic perf.orders \
  --messages 1000000 \
  --group perf-consumer
~~~

Options can vary across Kafka releases/distributions; check `--help` on your exact binary. Run against dedicated benchmark topics rather than injecting arbitrary load into production topics.

### Benchmarks Must Measure Both Sides

- Producer throughput and p50/p95/p99 latency.
- Consumer throughput and lag.
- Broker CPU, disk, network, and request metrics.
- ISR/replication health.
- Record size and compression ratio.
- Error/retry/throttle rates.

A producer-only benchmark may look fast while consumers fail to keep up. A consumer-only benchmark may read quickly from cache without reflecting peak production. Run end-to-end tests with producers and consumers running together.

## 19. Controlled Bottleneck Investigation Workflow

~~~mermaid
flowchart TD
    A[Set SLOs and record baseline] --> B[Detect symptom]
    B --> C[Isolate producer / broker / disk / network / consumer]
    C --> D[Correlate metrics on same timestamp]
    D --> E[Formulate one hypothesis]
    E --> F[Design test and pick one change]
    F --> G[Measure before/after under equivalent workload]
    G --> H{SLO improved and guardrails intact?}
    H -->|Yes| I[Keep change and document]
    H -->|No| J[Roll back and update hypothesis]
    J --> C
~~~

Practical steps:

1. Quantify the symptom: how much did p99 rise, which partitions gained lag.
2. Identify start time and any recent deployments or changes.
3. Correlate producer, broker, OS, and consumer metrics on the same timeline.
4. Pinpoint the earliest stage showing rising latency or queues.
5. Write a falsifiable hypothesis, e.g., follower disk latency is raising Produce `RemoteTimeMs`.
6. Pick the smallest testable change.
7. Run the exact same workload and measurement window as the baseline.
8. Compare p50/p95/p99, throughput, errors, lag, resources, and durability.
9. Keep or roll back; update runbooks and baselines.

Do not change batch size, linger, compression, thread counts, and partition counts simultaneously. Changing multiple variables hides which change produced the outcome.

## 20. Tuning Producers After Confirming Bottlenecks

| Config | Impact | When to Consider |
|---|---|---|
| `batch.size` | Max batch size per partition | Small batches, high request rate, remaining latency budget |
| `linger.ms` | Wait time for more records to form batches | Many small records, need better batch efficiency |
| `compression.type` | CPU/throughput/network trade-off | Network bottleneck or need fewer wire bytes |
| `buffer.memory` | Accumulator memory | Producer buffer genuinely undersized and brokers have capacity |
| `max.in.flight.requests.per.connection` | Concurrent requests | Need higher concurrency while honoring idempotence/ordering constraints |
| `delivery.timeout.ms` | Total allowed record delivery window | Tune to SLO and retry/timeout policy |
| `acks` | Durability/latency trade-off | Set per durability requirements, never to mask bottlenecks |

Adjusting batch/linger can boost throughput while raising record wait time. Compression cuts network bytes while spending CPU. Tuning must balance p99, CPU, network, and error rates.

When using idempotence, respect your producer version's constraints on `acks`, retries, and max in-flight requests. Never disable idempotence solely for throughput if duplicate protection against retries is required.

## 21. Tuning Consumers After Confirming Bottlenecks

| Config | Impact | When to Consider |
|---|---|---|
| `max.poll.records` | Max records returned per poll | Need to adjust processing batch and poll duration |
| `fetch.min.bytes` | Minimum data threshold consumer wants | High-throughput workload tolerating extra wait to pack data |
| `fetch.max.wait.ms` | Max time broker waits for `fetch.min.bytes` | Tune fetch latency/throughput trade-off |
| `max.partition.fetch.bytes` | Fetch cap per partition | Large records/batches need sufficient fetch budget |
| `fetch.max.bytes` | Fetch cap per response | Need larger aggregate batches |
| `max.poll.interval.ms` | Max allowed gap between polls | Legitimately long batch processing; evaluate rebalance and heartbeat model |

Raising `max.poll.records` can make poll batches too large, lengthening processing time and triggering rebalances if `max.poll.interval.ms` is exceeded. Raising fetch sizes can raise memory pressure. Consumer tuning must inspect processing duration, downstream pools, and commit latency together.

If application processing is the bottleneck, adding consumers will not help when partitions are exhausted or database connection pools are already saturated.

## 22. Tuning Brokers Only When Metrics Prove a Limit

Certain broker configs influence concurrency and buffering:

| Config | Effect | Conditions to Verify |
|---|---|---|
| `num.network.threads` | Network request processing concurrency | Network processors saturated and spare CPU exists |
| `num.io.threads` | Request handler concurrency | Request queues rising due to handler capacity |
| `queued.max.requests` | Request queue capacity | Understand backpressure and memory when queues grow |
| `socket.send.buffer.bytes` / `socket.receive.buffer.bytes` | Socket buffers | Network path/RTT warrants tuning and OS limits permit |
| `num.replica.fetchers` | Follower replication concurrency | Replication fetch throughput capped and brokers retain capacity |
| `replica.lag.time.max.ms` | Duration a follower may lag before leaving ISR | Only after analyzing fetch/GC/network jitter |

Raising `queued.max.requests` allows longer queues without raising service rate. Adding threads increases context switching and heap/native memory. Broker config changes require a rolling plan, rollback strategy, and per-broker monitoring.

## 23. Partition Count, Replication, and Capacity Planning

Partition count governs parallelism, leader placement, file handles, metadata, and recovery cost. Adding partitions can aid consumer parallelism, yet increases overhead and can alter key mappings.

Replication factor increases disk usage, replication networking, and follower I/O. Increasing RF strengthens durability, not free throughput.

Capacity planning should calculate:

- Ingress bytes/s and record-size distribution.
- Egress bytes/s across all consumer groups.
- Replication traffic by RF and leader/follower placement.
- Compression ratio and CPU cost.
- Retained bytes from ingest rate and retention duration.
- Reassignment/recovery headroom.
- Peak multipliers and projected growth.

Rough raw capacity estimate:

~~~text
Raw retained bytes =
  average ingress bytes/second
  × retention seconds

Approximate replicated storage =
  raw retained bytes
  × replication factor
~~~

This excludes segment/index overhead, compression, compaction, skew, temporary reassignment copies, and free-space headroom. Never use this rough calculation as final sizing.

## 24. Changes That Commonly Make Things Worse

- Increasing `buffer.memory` when brokers are saturated: merely buffers backlogs in producer heap.
- Increasing `queued.max.requests` when brokers fall behind: queues and latencies swell.
- Increasing `num.io.threads` when disk is saturated: more threads contend for I/O.
- Increasing partition count without checking key distribution: adds overhead or breaks ordering.
- Increasing `linger.ms` under tight latency SLOs: records wait longer before send.
- Enabling heavy compression when CPU is the bottleneck: network drops while CPU spikes.
- Lowering `acks` or `min.insync.replicas` to silence errors: compromises durability.
- Increasing `max.poll.records` when per-record processing is slow: poll batches drag and risk rebalances.
- Expanding heap to cure GC without analyzing allocations: pauses can lengthen while page cache shrinks.
- Disabling metrics to save overhead without measuring: blinds validation and regression detection.

## 25. Practice Lab: Finding Bottlenecks with Metrics

Set up a three-broker lab cluster, one benchmark topic, and isolated producer/consumer clients:

1. Record baseline producer/consumer throughput, p95/p99, broker CPU, disk/network, and consumer lag.
2. Keeping workload constant, intentionally slow down consumer processing; verify lag rises and consumed rate falls.
3. Force small producer batches by lowering `batch.size`/`linger.ms`; observe request rate and `batch-size-avg`.
4. Test different compression codecs; compare CPU, compression ratio, bytes/s, and latency.
5. Introduce disk I/O contention in the lab; observe disk `await` and broker `LocalTimeMs`.
6. Ramp producer load until `bufferpool-wait-time` rises; identify the saturation point.
7. Stop a follower broker in the lab; observe ISR, remote time, and producer error behavior.
8. Skew keys to create a hot partition; inspect per-partition lag and leader load.
9. Change exactly one config based on metrics; re-run the same workload.
10. Compare p50/p95/p99, throughput, error rates, lag, and durability guardrails.
11. Roll back the config if SLOs or guardrails regress.
12. Document baseline, hypothesis, change, and outcome so the experiment is repeatable.

Create contention, stop brokers, or inject heavy load only in lab environments. Never run disruptive load tests on production clusters without explicit plans and load caps.

## 26. Pre-Tuning Production Checklist

- Define SLOs for throughput, p95/p99 latency, error rate, and durability.
- Record baselines with clear workloads, versions, and configs.
- Collect producer, broker, consumer, and OS metrics on the same timeline.
- Inspect p50/p95/p99 alongside throughput and error rates.
- Separate queue time, local processing, remote wait, and response send.
- Check per-partition lag, not just aggregate lag.
- Check partition skew and key distribution.
- Check ISR, under-min-ISR, and producer replication errors.
- Check disk latency, network retransmissions, CPU, GC, and memory.
- Write a testable hypothesis.
- Change one variable at a time.
- Use equivalent benchmark workloads before/after.
- Preserve durability, ordering, and availability guardrails.
- Prepare a rollback plan and clear ownership.
- Record results in baselines/runbooks.

## 27. Common Misconceptions

- **High consumer lag means add more consumers:** producers may have spiked, partitions may be skewed, or downstream may be slow.
- **Average latency is enough:** p95/p99 exposes tail latency.
- **Low CPU means brokers have spare capacity:** brokers may be blocked on disk, network, or locks.
- **High disk utilization definitely means a bottleneck:** inspect latency, queue depth, throughput, and device limits.
- **More threads always raise throughput:** extra threads may only contend for CPU, disk, and memory.
- **Larger buffers fix slow brokers:** buffers only retain larger client-side backlogs.
- **Large batches are always better:** throughput can rise while latency and memory rise too.
- **Compression always reduces latency:** it reduces network bytes at the cost of CPU.
- **`acks=1` is a safe optimization:** durability differs from `acks=all` and depends on business requirements.
- **Offset lag equals pending record count:** compaction, transactions, and retention can create offset gaps.
- **A producer benchmark proves E2E capacity:** consumers or downstream can be separate bottlenecks.
- **Multiple configs can be tuned together:** prevents isolating which change helped or regressed.

Kafka performance must be diagnosed along the record path and across each resource layer. Producer metrics reveal client-side backpressure; broker request metrics isolate queue, local, and remote times; OS metrics expose disk/network/CPU; consumer metrics explain fetch, processing, and lag. With baselines, hypotheses, and before/after measurements, tuning improves throughput or latency while preserving required durability, ordering, and availability.
