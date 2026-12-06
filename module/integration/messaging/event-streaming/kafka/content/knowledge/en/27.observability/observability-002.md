# Collecting JMX Metrics and Exporting Data for Prometheus

## Lesson Objectives

Kafka brokers, producers, consumers, Kafka Connect, and Kafka Streams expose many operational metrics via JMX (Java Management Extensions). Prometheus does not read JMX directly; an exporter must convert MBean attributes into a format Prometheus can scrape. For Kafka running on the JVM, a common deployment approach is attaching the Prometheus JMX Exporter Java agent to the process to read MBeans in-process and expose a `/metrics` endpoint.

After this lesson, you will be able to:

- Explain the relationship between JMX, MBean, JMX Exporter, and Prometheus.
- Distinguish a Java agent exporter from remote JMX and exporters that read Kafka via protocol.
- Attach JMX Exporter to Kafka brokers, Kafka Connect workers, and Kafka client applications.
- Write rules to convert Kafka MBeans into appropriate metric names/labels.
- Select metrics for broker throughput, replication, request latency, JVM, and clients.
- Configure Prometheus scrape jobs, target labels, and scrape intervals.
- Design dashboards and alerts from operationally meaningful metrics.
- Secure metrics endpoints and control cardinality.
- Verify the exporter, diagnose missing/incorrect metrics, and operate during Kafka upgrades.

## 1. Kafka Observability Architecture with JMX and Prometheus

Kafka runs on the JVM and exposes many MBeans across domains such as `kafka.server`, `kafka.network`, `kafka.controller`, `kafka.log`, and `java.lang`. Each MBean has an identifying ObjectName and a set of attributes. JMX Exporter reads these ObjectNames/attributes, applies rules, and outputs metrics in text exposition format. Prometheus periodically calls the exporter's HTTP endpoint to scrape them.

```text
+-------------------------- Kafka broker JVM --------------------------+
|                                                                       |
|  Kafka server / network / replica / controller MBeans                 |
|  JVM memory / GC / threads MBeans                                     |
|                         |                                             |
|                         v                                             |
|              Prometheus JMX Exporter Java agent                       |
|                 JMX MBean -> metric rules                             |
|                         |                                             |
|                  HTTP :9404/metrics                                   |
+-------------------------|---------------------------------------------+
                          |
                          | HTTP scrape
                          v
                  +------------------+
                  |    Prometheus    |
                  | scrape / TSDB    |
                  +--------+---------+
                           |
                    PromQL / alert rules
                           |
                    +------+------+
                    |             |
                    v             v
                 Grafana      Alertmanager
```

Each Kafka broker is a separate JVM process, so it typically has its own exporter endpoint. Kafka Connect workers and Kafka Streams applications are also independent JVM processes; to observe their MBeans, you must attach the exporter to those specific processes.

### 1.1. Role of Each Component

| Component | Role |
|---|---|
| JMX | Interface for managing/observing MBeans inside the JVM |
| MBean | Object exposing metrics or management attributes |
| JMX Exporter | Converts MBean attributes into Prometheus metrics |
| Prometheus | Scrapes, stores time series, and evaluates PromQL/alert rules |
| Grafana | Visualizes dashboards from Prometheus |
| Alertmanager | Groups, routes, and sends alerts |

JMX Exporter does not automatically create dashboards or store history. Prometheus does not automatically discover every broker without service discovery or static target configuration.

### 1.2. JMX Metrics vs. Logs and Traces

- **Metrics:** time-aggregated numerical data such as request rate, byte rate, error count, heap usage, and replication lag.
- **Logs:** detailed events and stack traces to find specific root causes.
- **Traces:** the path of a request/event across multiple services.

Metrics help detect and isolate issues; logs/traces help investigate them. A good dashboard does not replace broker or application logs.

## 2. JMX, MBeans, and Kafka Metrics

### 2.1. ObjectName and Attributes

An MBean has an ObjectName formatted as:

```text
domain:key=value,key=value
```

For example:

```text
kafka.server:type=BrokerTopicMetrics,name=MessagesInPerSec
```

This MBean exposes meter attributes such as `Count`, `MeanRate`, `OneMinuteRate`, `FiveMinuteRate`, and `FifteenMinuteRate`, depending on the metric/version. An attribute can be a cumulative counter, an instantaneous gauge, or a percentile.

### 2.2. Common MBean Groups

| Domain/Type | Information Group | Example Metrics to Observe |
|---|---|---|
| `kafka.server:type=BrokerTopicMetrics` | Broker traffic and request errors | Messages in, bytes in/out, failed produce/fetch |
| `kafka.server:type=ReplicaManager` | Replication and partition state | Under-replicated, under-min-ISR, offline replicas, ISR changes |
| `kafka.server:type=KafkaRequestHandlerPool` | Request handler thread pool | Average idle percent |
| `kafka.network:type=RequestMetrics` | Latency by request type | Produce/Fetch request queue, local, remote, and total time |
| `kafka.network:type=SocketServer` | Network processor | Network processor idle percent |
| `kafka.controller:*` | Controller metrics, depending on metadata mode/version | Controller state and partition events |
| `kafka.server:type=raft-metrics` | KRaft quorum/raft metrics, depending on version | Leader, epoch, high watermark, commit/election latency |
| `kafka.log:*` | Log/segment metrics | Log flush, segment, and log size metrics |
| `java.lang:type=Memory` | JVM memory | Heap/non-heap usage |
| `java.lang:type=GarbageCollector,*` | Garbage collection | Collection count and collection time |
| `java.lang:type=Threading` | JVM threads | Thread count, peak thread count |

The MBean list and names change across Kafka/JDK versions, broker roles, and configurations. Always inspect the actual MBeans on the exact version instead of copying an entire rule set from another cluster.

### 2.3. Counter, Gauge, Rate, and Percentile

- **Counter:** a cumulative value that only increases during a process's lifetime, such as total messages received. When the process restarts, a counter can reset to 0.
- **Gauge:** a value that can go up or down, such as current under-replicated partitions or heap currently in use.
- **Rate:** speed over time, such as bytes/second. A JMX meter may provide `OneMinuteRate` or `MeanRate`.
- **Histogram/percentile:** latency distribution, such as p50/p95/p99 if the MBean exposes percentiles.

In Prometheus, use `rate()`/`increase()` for counters. Do not apply `rate()` to gauges. For latency, prefer histograms if the exporter/application provides standard histograms; precomputed per-instance percentiles cannot be accurately aggregated across multiple brokers.

## 3. Two Ways to Export JMX Metrics

### 3.1. Java Agent Attached to the Process

The Java agent runs inside the JVM of the Kafka process. The agent reads local MBeans and opens an HTTP endpoint for Prometheus to scrape.

Advantages:

- No need to enable a remote JMX/RMI port for Prometheus.
- Each process has its own metrics endpoint, making it easy to map to broker ID/instance.
- Easy to deploy alongside Kafka's lifecycle using JVM options.
- No need to open a JMX connection from an exporter machine to the broker.

Trade-offs:

- Requires restarting the process to add/change the Java agent unless a separately managed dynamic attach mechanism is used.
- The agent consumes a portion of the JVM's CPU/memory.
- Must ensure each process uses a dedicated port and the endpoint is not publicly exposed.

### 3.2. Standalone JMX Exporter

A standalone exporter runs as a separate process and connects to the target JVM's remote JMX. This approach requires configuring remote JMX/RMI with reachable registry and RMI ports.

The advantage is separating the exporter from the Kafka JVM. The trade-off is managing remote JMX endpoints, RMI hostname/port, firewalls, and credentials. If using remote JMX, expose it only on a dedicated management network and configure authentication/TLS per environment policy.

### 3.3. Do Not Confuse with `kafka_exporter`

Some tools named `kafka_exporter` read metadata/topics/consumer groups via the Kafka protocol or Admin API. Such tools do not replace JMX Exporter for JVM, request handler, GC, or replica manager MBeans.

An observability system can use both:

- JMX Exporter for broker/JVM/client metrics.
- A Kafka-protocol exporter for topic/consumer lag/cluster metadata that JMX does not provide directly or conveniently enough.

Choose exporters based on the type of data you need to collect, not just by product name.

## 4. Preparing JMX Exporter

### 4.1. Download and Pin the Artifact

JMX Exporter is released as a Java agent JAR and a standalone JAR. For Kafka brokers, the Java agent artifact is commonly used.

Deployment procedure:

1. Select a release compatible with your JDK and Kafka environment.
2. Download the JAR from the official release source.
3. Verify the checksum/signature per your organization's supply-chain process.
4. Place the JAR in a directory readable only by the Kafka operating user.
5. Store the exporter YAML configuration file in a version-controlled configuration directory.
6. Grant read permissions on the config/JAR and port-binding permissions to the Kafka user.

Example paths:

```text
/opt/monitoring/jmx-exporter/jmx_prometheus_javaagent.jar
/etc/kafka/metrics/jmx-exporter.yml
```

Do not download JARs arbitrarily from untrusted mirrors or overwrite artifacts without verifying version/checksum.

### 4.2. Choose a Dedicated Port per Process

Example convention:

| Process | Example Metrics Port |
|---|---:|
| Broker 1 | 9404 |
| Broker 2 | 9405 |
| Broker 3 | 9406 |
| Kafka Connect worker 1 | 9407 |
| Kafka Connect worker 2 | 9408 |
| Kafka Streams app | 9410 |

Ports are examples only. Ensure no conflicts with JMX exporter, remote JMX, REST APIs, or other applications. Use a stable port per process so service discovery does not misidentify targets.

### 4.3. Attach the Java Agent to a Kafka Broker

Kafka startup scripts read JVM options from the environment. This can be configured in a systemd `EnvironmentFile` or deployment manifest.

Example on Linux:

```bash
export KAFKA_OPTS="-javaagent:/opt/monitoring/jmx-exporter/jmx_prometheus_javaagent.jar=127.0.0.1:9404:/etc/kafka/metrics/jmx-exporter.yml"
bin/kafka-server-start.sh -daemon config/server.properties
```

The agent syntax follows `host:port:config.yml`; verify the exact syntax for the installed JMX Exporter release. Binding `127.0.0.1` allows local scraping only. If Prometheus runs on another machine, bind to a private interface or use a controlled proxy/network path.

On each broker, adjust the port and host per node. If running in a container, pass `KAFKA_OPTS` via environment variables and mount the JAR/config read-only.

### 4.4. Avoid Overwriting Existing JVM Options

`KAFKA_OPTS` may already contain other `-D` flags or `-javaagent` options. Do not replace the entire existing value when adding the exporter. Append the agent to the existing configuration and verify the actual process command line after restarting.

If the platform uses `KAFKA_JVM_PERFORMANCE_OPTS`, `JDK_JAVA_OPTIONS`, systemd drop-ins, or wrapper scripts, check the ordering and how that environment passes options. Do not specify the same Java agent twice in the same process.

### 4.5. Kafka Connect and Kafka Streams

A Kafka Connect distributed worker is a separate JVM process. Attach the agent to the worker startup command, for example:

```bash
export KAFKA_OPTS="-javaagent:/opt/monitoring/jmx-exporter/jmx_prometheus_javaagent.jar=127.0.0.1:9407:/etc/kafka/metrics/connect-jmx.yml"
bin/connect-distributed.sh config/connect-distributed.properties
```

A Kafka Streams application can also have the agent attached via the service/container's JVM options. Each process needs config rules matching the actual MBeans of Kafka Connect/Streams and its own dedicated port.

Attaching the agent to brokers does not automatically collect MBeans from Connect workers or other Java applications. Each JVM must be instrumented separately.

## 5. Writing JMX Exporter Rules Configuration

### 5.1. Configuration Structure

The YAML file can restrict which ObjectNames are collected and map MBean attributes to metrics. Common properties:

| Property | Purpose |
|---|---|
| `startDelaySeconds` | Wait time before the agent starts scraping JMX |
| `lowercaseOutputName` | Normalize metric names to lowercase |
| `lowercaseOutputLabelNames` | Normalize label names |
| `includeObjectNames` | Collect only the specified ObjectNames |
| `excludeObjectNames` | Exclude unnecessary ObjectNames |
| `rules` | Map ObjectName/attribute to metric name, labels, and type |

If no rule matches, the exporter may omit the metric or fall back to default behavior depending on configuration/version. Therefore, inspect the `/metrics` output after every rule change.

### 5.2. Minimal Configuration Example

The following example illustrates a basic metric set. MBean patterns and attributes must be verified on the exact Kafka version:

```yaml
startDelaySeconds: 5
lowercaseOutputName: true
lowercaseOutputLabelNames: true

includeObjectNames:
  - "kafka.server:type=BrokerTopicMetrics,name=*"
  - "kafka.server:type=ReplicaManager,*"
  - "kafka.server:type=KafkaRequestHandlerPool,*"
  - "kafka.network:type=RequestMetrics,*"
  - "kafka.network:type=SocketServer,*"
  - "java.lang:type=Memory"
  - "java.lang:type=GarbageCollector,*"
  - "java.lang:type=Threading"

rules:
  - pattern: 'kafka.server<type=BrokerTopicMetrics, name=(.+)PerSec><>Count'
    name: kafka_server_broker_topic_$1_total
    type: COUNTER

  - pattern: 'kafka.server<type=BrokerTopicMetrics, name=(.+)PerSec><>OneMinuteRate'
    name: kafka_server_broker_topic_$1_rate
    type: GAUGE

  - pattern: 'kafka.server<type=ReplicaManager, name=(UnderReplicatedPartitions|UnderMinIsrPartitionCount|OfflineReplicaCount)><>Value'
    name: kafka_server_replica_manager_$1
    type: GAUGE

  - pattern: 'kafka.server<type=ReplicaManager, name=(LeaderCount|PartitionCount)><>Value'
    name: kafka_server_replica_manager_$1
    type: GAUGE

  - pattern: 'kafka.server<type=ReplicaManager, name=(IsrShrinksPerSec|IsrExpandsPerSec)><>Count'
    name: kafka_server_replica_manager_$1_total
    type: COUNTER

  - pattern: 'kafka.server<type=KafkaRequestHandlerPool, name=RequestHandlerAvgIdlePercent><>OneMinuteRate'
    name: kafka_server_request_handler_avg_idle_ratio
    type: GAUGE

  - pattern: 'kafka.network<type=SocketServer, name=NetworkProcessorAvgIdlePercent><>OneMinuteRate'
    name: kafka_network_processor_avg_idle_ratio
    type: GAUGE

  - pattern: 'kafka.network<type=RequestMetrics, name=TotalTimeMs, request=(.+)><>99thPercentile'
    name: kafka_network_request_total_time_ms_p99
    labels:
      request: "$1"
    type: GAUGE

  - pattern: 'kafka.network<type=RequestMetrics, name=RequestQueueTimeMs, request=(.+)><>Mean'
    name: kafka_network_request_queue_time_ms_mean
    labels:
      request: "$1"
    type: GAUGE

  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>used'
    name: jvm_memory_heap_used_bytes
    type: GAUGE

  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>committed'
    name: jvm_memory_heap_committed_bytes
    type: GAUGE

  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>max'
    name: jvm_memory_heap_max_bytes
    type: GAUGE

  - pattern: 'java.lang<type=Memory><NonHeapMemoryUsage>used'
    name: jvm_memory_nonheap_used_bytes
    type: GAUGE

  - pattern: 'java.lang<type=GarbageCollector, name=(.+)><>CollectionCount'
    name: jvm_gc_collection_count_total
    labels:
      collector: "$1"
    type: COUNTER

  - pattern: 'java.lang<type=GarbageCollector, name=(.+)><>CollectionTime'
    name: jvm_gc_collection_time_milliseconds_total
    labels:
      collector: "$1"
    type: COUNTER

  - pattern: 'java.lang<type=Threading><>ThreadCount'
    name: jvm_threads_current
    type: GAUGE

  - pattern: 'java.lang<type=Threading><>PeakThreadCount'
    name: jvm_threads_peak
    type: GAUGE
```

In the first rule, `$1` captures the meter name before the `PerSec` suffix. `Count` is the total number of occurrences since process startup; `OneMinuteRate` is the rate already computed by the MBean over a one-minute window. Rate metrics are exported as gauges—do not apply `rate()` to them again.

Rule examples may need adjustment if the exporter version changes ObjectName normalization, if an attribute does not exist in the running Kafka build, or if the MBean name includes additional properties. Verify in practice before using them in dashboards/alerts.

### 5.3. Metric Naming Rules

Prometheus metric names should:

- Use lowercase letters and underscores.
- Have a prefix indicating the domain/service, such as `kafka_server_` or `jvm_`.
- Have unit suffixes such as `_bytes`, `_seconds`, `_total`.
- Have consistent types across instances.
- Never put continuously changing values such as request ID, random client ID, or exception message into labels.

Metric names are a contract between exporter, dashboard, and alert. Changing a rule can break existing dashboards because the series name changes.

### 5.4. Labels from MBean Properties

An MBean can contain `client-id`, `topic`, `partition`, `request`, or `listener`. JMX Exporter can map properties into labels. For example, metrics by request type should have a label `request="Produce"` or `request="FetchConsumer"` to distinguish request types.

Export only the labels needed for queries. `topic` and `client-id` can create high cardinality when a cluster has thousands of topics/clients. Avoid labels containing user ID, event ID, exception text, or business data.

## 6. Kafka Broker Metrics to Collect

There is no need to export every MBean. Choose metric groups that answer operational questions: is the broker receiving/sending data, is replication healthy, are requests slow, and is the JVM overloaded?

### 6.1. Traffic and Throughput

Common MBeans in `BrokerTopicMetrics`:

| MBean `name` | Meaning | Used For |
|---|---|---|
| `MessagesInPerSec` | Messages received by the broker | Tracking ingress rate |
| `BytesInPerSec` | Bytes received by the broker | Tracking ingress throughput |
| `BytesOutPerSec` | Bytes sent by the broker | Tracking egress throughput |
| `BytesRejectedPerSec` | Bytes rejected due to broker limits/rules | Detecting quota/limit hits |
| `FailedProduceRequestsPerSec` | Failed Produce requests | Detecting producer/broker errors |
| `FailedFetchRequestsPerSec` | Failed Fetch requests | Detecting fetch/replica/consumer issues |

Meters typically expose `Count`, `OneMinuteRate`, `FiveMinuteRate`, or `MeanRate`. Use rate for instantaneous dashboards; use `Count` to compute rates in PromQL when you want custom windows.

Example PromQL if the exporter emits `kafka_server_broker_topic_messagesin_total`:

```promql
sum by (cluster) (
  rate(kafka_server_broker_topic_messagesin_total[5m])
)
```

Metric names must match actual rules. Example queries only illustrate calculating rates from counters.

### 6.2. Replication and Partition Health

| MBean | Key Metric/Attribute | Interpretation |
|---|---|---|
| `ReplicaManager` | `UnderReplicatedPartitions` | Partitions without enough in-sync replicas |
| `ReplicaManager` | `UnderMinIsrPartitionCount` | Partitions with ISR below min ISR |
| `ReplicaManager` | `OfflineReplicaCount` | Offline replicas |
| `ReplicaManager` | `IsrShrinksPerSec` | ISR shrink frequency |
| `ReplicaManager` | `IsrExpandsPerSec` | ISR expand frequency |
| `ReplicaManager` | `PartitionCount` | Total partitions on broker |
| `ReplicaManager` | `LeaderCount` | Number of partition leaders held by broker |

Sustained `UnderReplicatedPartitions > 0` can indicate slow replica fetchers, disconnected brokers, overloaded disk/network, or a recently restarted broker. `UnderMinIsrPartitionCount > 0` is more severe because partitions may fail to satisfy the `acks=all`/min ISR write policy.

Continuously increasing `IsrShrinksPerSec` warrants investigation even when under-replicated partitions are currently 0. It can indicate replicas repeatedly dropping out of and rejoining the ISR.

### 6.3. Request Latency and Queueing

`kafka.network:type=RequestMetrics,...` provides metrics by request type such as `Produce`, `FetchConsumer`, `FetchFollower`, `Metadata`, `ApiVersions`, and other requests depending on version.

Attributes may include:

- `RequestQueueTimeMs`: time a request waits in the queue.
- `LocalTimeMs`: time the broker spends on local processing for the request.
- `RemoteTimeMs`: time waiting/exchanging with other brokers depending on request.
- `ResponseQueueTimeMs`: time the response waits to be sent by a network processor.
- `ResponseSendTimeMs`: time to send the response over the socket.
- `TotalTimeMs`: total request processing time on the broker side across Kafka's measured phases.
- `ThrottleTimeMs`: time the request is throttled.

Latency metrics may export percentiles like 50th/95th/99th percentile or histograms depending on the MBean/version. If you only have per-broker p99, do not average broker p99 values to obtain a cluster-wide p99.

### 6.4. Thread Pools and Network Processors

`RequestHandlerAvgIdlePercent` shows the average idleness of the request handler pool. `NetworkProcessorAvgIdlePercent` reflects the idleness of network processors.

A sustained drop in idle ratio can signal insufficient broker CPU/thread capacity or rising request volume. Correlate request queue time, CPU, network, disk, and latency before increasing thread counts.

## 7. JVM Metrics to Track

A Kafka broker is a Java process, so JVM health directly impacts request latency and replication.

### 7.1. Heap and Non-Heap

Track:

- Heap used, committed, and max.
- Non-heap used/committed.
- Metaspace usage.
- Direct buffer/native memory if an appropriate exporter is available.
- Process RSS/container memory.

Heap used consistently near max can lead to long GC pauses or OOM. However, Kafka also uses OS page cache and native/direct memory; do not evaluate memory using heap alone.

### 7.2. Garbage Collection

The MBean `java.lang:type=GarbageCollector,name=*` typically provides collection count and collection time. Use delta/rate to observe GC frequency and duration.

Alerts should not rely solely on high GC count. What matters is pause duration, frequency, post-GC heap trend, and impact on request/replication latency. Combine with GC logs to inspect detailed pauses.

### 7.3. Threads and File Descriptors

The Threading MBean provides current thread count and peak thread count. Some OS/JVM MBeans provide open file descriptor count and limit. Monitor these to detect thread leaks or approaching file descriptor limits.

### 7.4. CPU and Process Metrics

CPU usage, process RSS, disk I/O, and network throughput are not always fully exposed via Kafka MBeans. Collect them additionally using node exporter, cAdvisor, or platform metrics systems. Join these metrics with JMX via `instance`/`broker_id` labels.

## 8. Consumer and Producer Metrics

Kafka Java producers/consumers also expose JMX MBeans. To scrape these metrics, JMX Exporter must be attached to the client application's JVM or the application must expose metrics via Micrometer/Prometheus client.

### 8.1. Producer Metrics

Metrics of interest:

- Record send rate and byte rate.
- Request rate, request latency, and batch size.
- Record retry rate and error rate.
- Buffer available bytes and bufferpool wait ratio/time.
- Compression rate.
- Metadata refresh and connection state.

If the producer buffer fills up or brokers are slow, `bufferpool-wait-time`, request latency, and retries can increase. Producers may still succeed in sending, yet end-to-end latency has already breached the SLA.

### 8.2. Consumer Metrics

Metric groups:

- Records consumed rate and bytes consumed rate.
- Fetch latency, fetch rate, and fetch size.
- Records lag max/partition lag if provided by the client.
- Commit rate/latency and rebalance count.
- Assigned partition count.
- Poll interval and time between polls.

Consumer client metrics are signals from the consumer application. Broker JMX cannot fully replace these metrics. For reliable consumer lag, combine client metrics, Admin API/exporters, or dedicated consumer group monitoring tools.

### 8.3. Do Not Attach Exporters Mechanically to Every Application

Each Java application can generate many MBeans by `client-id`, `topic`, `partition`, and request type. With hundreds of pods/instances and dynamic client IDs, time series count can grow rapidly. Expose only the metric groups needed for operations and use stable, controlled client IDs.

## 9. Kafka Connect and Kafka Streams Metrics

### 9.1. Kafka Connect

Connect workers expose JMX metrics for:

- Worker state and connector/task count.
- Connector/task running/failed state.
- Source record poll/write rate.
- Sink record read/send rate.
- Batch size and put/poll latency.
- Error count, retries, and dead-letter queue behavior depending on connector/version.

Specific metrics depend on the Kafka Connect runtime and connector plugins. Attach the exporter to each worker JVM; the REST API `/connectors/{name}/status` remains useful for detailed task status.

### 9.2. Kafka Streams

Kafka Streams has metrics by application, thread, task, processor node, state store, and record processing. Track:

- Process/thread/task state.
- Input/output record rate.
- Process latency and punctuate latency.
- Commit latency and poll latency.
- Restore rate, restore latency, and standby lag.
- State store put/get latency, cache hits, or RocksDB metrics if exposed.
- Rebalances and task migrations.

Attach JMX Exporter to the Streams application JVM. If using Micrometer, you can publish the same metrics through the Prometheus registry; avoid exporting two semantically duplicate series with different names without a convention.

## 10. Starting the Exporter and Checking the Endpoint

After adding the Java agent, restart processes following a rolling plan. Verify the listening port and endpoint:

```bash
curl http://127.0.0.1:9404/metrics
```

Check for expected metrics:

```bash
curl -s http://127.0.0.1:9404/metrics | grep -E 'kafka_server|jvm_memory'
```

Check the exporter process/port:

```bash
ss -lntp | grep 9404
```

On Windows or environments without `ss`, use the corresponding port-checking tool. Do not just verify the port is open; verify `/metrics` content has metrics and reasonable values.

### 10.1. Checking Metric Names and Samples

Abbreviated example output:

```text
# HELP kafka_server_broker_topic_messagesin_total Total messages received.
# TYPE kafka_server_broker_topic_messagesin_total counter
kafka_server_broker_topic_messagesin_total 183920

# HELP kafka_server_replica_manager_underreplicatedpartitions Under replicated partitions.
# TYPE kafka_server_replica_manager_underreplicatedpartitions gauge
kafka_server_replica_manager_underreplicatedpartitions 0

# HELP jvm_memory_heap_used_bytes Heap memory currently used.
# TYPE jvm_memory_heap_used_bytes gauge
jvm_memory_heap_used_bytes 5.24288e+08
```

This is illustrative output based on the custom rules above, not fixed metric names for every exporter configuration.

### 10.2. Verifying Underlying MBeans

If metrics do not appear:

1. Verify the Kafka process started with the right `-javaagent`.
2. Verify the exporter reads the right YAML config.
3. Check the Java agent's startup logs.
4. Verify the MBean ObjectName exists on the JVM.
5. Verify the attribute name and type.
6. Check regex patterns, rule ordering, and include/exclude settings.
7. Check whether the endpoint returns metrics or only `jmx_scrape_error`.

You can use JConsole or a JMX client in a test environment to browse MBeans. Do not open remote JMX ports broadly just to inspect production.

## 11. Configuring Prometheus Scrape

### 11.1. Static Targets

Example `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: kafka-brokers
    metrics_path: /metrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - broker-1.internal:9404
          - broker-2.internal:9405
          - broker-3.internal:9406
        labels:
          cluster: kafka-prod
          environment: production
```

Prometheus automatically adds `job` and `instance` labels. Add supplementary labels like `cluster`, `environment`, `role`, `broker_id`, or `rack` when filtering/comparing is needed.

### 11.2. Service Discovery

In Kubernetes, use `kubernetes_sd_configs`/ServiceMonitor/PodMonitor depending on Prometheus Operator and deployment setup. In VMs/cloud, you can use `file_sd`, DNS SD, or platform service discovery.

Do not maintain manual IP lists if brokers frequently replace nodes. Use stable labels/annotations so Prometheus finds the right exporter port.

### 11.3. Scrape Interval and Timeout

Choose `scrape_interval` based on incident detection needs and ingest cost. 15s is a common example, not a mandatory requirement. For slowly changing metrics, you can scrape less frequently. Scraping too fast increases load on JMX, exporter, Prometheus, and TSDB without necessarily improving alert quality.

`scrape_timeout` must be less than or equal to `scrape_interval`. If the endpoint is slow, investigate the exporter/JVM before simply increasing the timeout.

### 11.4. Checking Targets

In the Prometheus UI, open the `/targets` page and verify:

- Target state is `UP`.
- `last scrape` updates according to the interval.
- `scrape duration` is not growing abnormally.
- `last error` is empty.
- Labels accurately identify the cluster/broker/process.

`UP` only confirms the HTTP scrape succeeded. It does not guarantee rules exported all required metrics or that metric values are meaningful.

## 12. Basic PromQL for Kafka

The queries below assume the custom metric names from the example rules. Adjust to your exporter's actual metric names.

### 12.1. Cluster Ingress Throughput

```promql
sum by (cluster) (
  rate(kafka_server_broker_topic_bytesin_total[5m])
)
```

Units are bytes/second if the underlying counter counts bytes. You can divide by `1024^2` to display MiB/s.

### 12.2. Message Rate per Broker

```promql
sum by (cluster, instance) (
  rate(kafka_server_broker_topic_messagesin_total[5m])
)
```

Comparing across brokers helps detect skewed traffic distribution, though leader/partition assignment and replication traffic must also be considered.

### 12.3. Under-Replicated Partitions

```promql
max by (cluster) (
  kafka_server_replica_manager_underreplicatedpartitions
)
```

Do not sum the same partition across brokers if the metric reflects per-broker partition counts and could double-count. Choose `max`, inspect per `instance`, or use an appropriate cluster-wide metric.

### 12.4. Heap Utilization

```promql
100 *
  jvm_memory_heap_used_bytes
  /
  jvm_memory_heap_max_bytes
```

Sustained high heap utilization should be cross-checked against GC pauses, RSS, and memory limits.

### 12.5. Request Failure Rate

```promql
sum by (cluster, instance) (
  rate(kafka_server_broker_topic_failedproducerequests_total[5m])
)
```

Track Produce and Fetch separately. High values require error code classification via logs/client metrics; MBean rates do not always provide the specific failure reason.

### 12.6. Request p99 Latency

```promql
max by (cluster, request) (
  kafka_network_request_total_time_ms_p99
)
```

Values are in milliseconds per the sample rule. Use `max` to view the slowest broker/request type; query individual `instance` values when locating the offending node. This is a per-broker percentile, not an exact cluster-wide percentile.

### 12.7. Scrape Health

```promql
up{job="kafka-brokers"}
```

Checks if the exporter is responding. Use `absent()` or alert on targets missing completely from service discovery if you need to detect vanished brokers.

## 13. Recommended Kafka Dashboards

An overview dashboard should quickly answer four questions: what is the traffic, are brokers healthy, is replication safe, and is the JVM under pressure?

### 13.1. Cluster Overview

- Total messages in/s.
- Total bytes in/out per second.
- Number of `UP` broker targets.
- Number of under-replicated and under-min-ISR partitions.
- Produce/fetch failure rate.
- Consumer lag from an appropriate metric source.

### 13.2. Broker Detail

- Bytes/messages in/out per broker.
- Leader/partition count.
- Request handler/network processor idle percent.
- Request latency by Produce/Fetch/Metadata.
- ISR shrink/expand rate.
- Disk throughput/space and network throughput from node exporter.

### 13.3. JVM Detail

- Heap used/committed/max.
- Non-heap usage.
- GC count/time/pause.
- Thread count.
- Process RSS and container memory.
- CPU usage.

### 13.4. Connect/Streams Detail

- Connector/task failed count and worker state.
- Source poll/write rate, sink read/send rate.
- Task error/retry/DLQ rate.
- Streams process/thread/task state.
- State restore latency and standby lag.

### 13.5. Dashboards Should Link to Logs

Panels showing error timestamps should allow operators to open broker/worker logs for the same instance and time range. Metrics identify "what is degraded"; logs usually explain "why".

## 14. Alerting from JMX Metrics

Alerts should be based on sustained symptoms and SLA-driven thresholds, not every minor fluctuation.

### 14.1. Under-Replicated Partitions

```yaml
groups:
  - name: kafka-replication
    rules:
      - alert: KafkaUnderReplicatedPartitions
        expr: kafka_server_replica_manager_underreplicatedpartitions > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Kafka broker has partitions with insufficient synchronized replicas
```

For high-availability environments, include a higher-severity alert when under-min-ISR is greater than 0 or persists.

### 14.2. Exporter Scrape Failure

```yaml
      - alert: KafkaJmxExporterDown
        expr: up{job="kafka-brokers"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: Prometheus cannot scrape Kafka JMX exporter
```

This alert can result from a stopped broker, stopped exporter, network/firewall issue, or misconfigured scrape. Distinguish process down from metrics endpoint down.

### 14.3. Heap Pressure

```yaml
      - alert: KafkaJvmHeapHigh
        expr: >-
          100 * jvm_memory_heap_used_bytes
          / jvm_memory_heap_max_bytes > 85
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: Kafka heap remains at a high level
```

The 85% threshold is an example. Adjust based on GC behavior, heap sizing, workload, and container memory.

### 14.4. Busy Request Handlers

If the idle ratio remains persistently low, alert when it falls below a verified operational threshold. For example:

```promql
kafka_server_request_handler_avg_idle_ratio < 0.1
```

Do not alert on a single sample; use `for` to filter out brief spikes and correlate with queues/latency.

### 14.5. Alerts Should Not Create Noise

- Use `for` for sustained symptoms.
- Group alerts by cluster and broker.
- Separate warning/critical by impact.
- Attach runbook URLs and dashboard links.
- Do not use dynamic labels like exception messages.
- Use inhibit rules to avoid firing dozens of secondary alerts when an entire broker goes down.

## 15. Cardinality and Prometheus Cost

Every combination of metric name + label values is a time series. Kafka can have many topics, partitions, client IDs, and request types. Exporting every MBean/attribute with every label can cause series counts to explode rapidly.

### 15.1. Sources of High Cardinality

- `topic` when a cluster has thousands of topics.
- `partition` when topics have tens of thousands of partitions.
- `client-id` generated randomly per request/process.
- `client-id`/`group` containing tenant or user IDs.
- Labels containing exception messages or request IDs.
- Every task/processor node in Kafka Streams.

### 15.2. Controlling Cardinality

- Use `includeObjectNames` to restrict MBeans.
- Map only attributes needed for dashboards/alerts.
- Do not export labels with unbounded values.
- Standardize client IDs and application names.
- Use broker/cluster-aggregated metrics when sufficient for the objective.
- Separate drill-down dashboards from overly high-cardinality metrics.
- Monitor Prometheus series count and ingestion rate.

Do not drop the `topic` label entirely if you need to investigate hot topics; instead, bound it with whitelists/allowlists or appropriate scrape/recording strategies.

### 15.3. Recording Rules

For frequently used, expensive queries, create recording rules to precompute aggregates such as cluster bytes in/s or under-replicated partitions. Name recording rules consistently and preserve units.

## 16. Securing the Metrics Endpoint

Metrics can reveal broker hostnames, topic names, client IDs, throughput, and infrastructure state. Do not treat `/metrics` as a harmless public endpoint.

### 16.1. Network Boundary

- Bind the exporter to loopback if the Prometheus agent runs on the same host.
- If Prometheus is on a different host, bind to a private interface.
- Allow only the Prometheus server/agent to access the metrics port via firewall/security group.
- Do not publish the metrics port to the Internet or public ingress.
- Separate the metrics port from Kafka client listeners and the Connect REST API.

### 16.2. TLS and Authentication

If the exporter endpoint traverses an untrusted network, enable TLS/authentication on the exporter if supported by the release, or place a reverse proxy/service mesh with TLS and access control in front of it. Verify the Prometheus scrape config matches.

Do not assume the JMX Exporter Java agent shares authentication with the Kafka broker. Exporter HTTP security configuration depends on version and deployment mode.

### 16.3. Remote JMX

If using a standalone exporter/remote JMX:

- Fix the RMI registry port and RMI server port.
- Configure a hostname the exporter can resolve.
- Enable authentication and TLS per the JMX implementation.
- Restrict firewall rules to the exporter host only.
- Do not expose RMI ports on public interfaces.

Remote JMX/RMI involves more networking details than the Java agent's HTTP scrape; prefer the agent unless there is an operational reason to separate processes.

### 16.4. Secrets and Config Files

Do not commit passwords/truststore secrets directly into Git. Use a secret manager, strict file permissions, or deployment platform injection. Do not put credentials into metric labels, annotations, or exporter logs.

## 17. Rolling Deployment and Exporter Operations

### 17.1. Broker Rollout Procedure

1. Choose a low-risk broker to test first.
2. Verify cluster replication/ISR is healthy and the controller is stable.
3. Install the JMX Exporter JAR/config on the node.
4. Add the Java agent option while preserving existing JVM options.
5. Restart the broker following the Kafka rolling restart procedure.
6. Verify the broker rejoins the cluster and replicas catch up.
7. Check `/metrics`, Prometheus target, and metric names.
8. Repeat on the next broker.
9. Finally, verify all brokers share the same rule version and label conventions.

Do not restart all brokers simultaneously just to enable the exporter. Attaching the agent usually requires a process restart; follow the cluster's maintenance procedure.

### 17.2. Updating Rules

Some exporter modes/versions support config reload, but do not assume all settings hot-reload. Check release documentation; if restart is required, roll out one broker at a time.

When changing metric names/labels:

- Check dashboards and alerts depending on old series.
- Update recording rules.
- Avoid two rules exporting the same metric name with different types.
- Have a transition period if dashboards need to read both old and new series.

### 17.3. Rollback

Keep the previous version of the JAR and YAML config. If the exporter causes JVM startup failure or abnormal overhead:

1. Roll back the JVM option/agent per node.
2. Restart brokers following the rolling plan.
3. Verify cluster health and replication.
4. Check startup logs to identify the failing agent/config.
5. Fix the config on staging before retrying.

Do not delete logs or ignore JVM startup exceptions; a broken exporter can prevent the broker process from starting if the Java agent fails to load.

## 18. Verifying Metric Quality

Metrics are only useful when they have accurate and stable semantics.

### 18.1. Checking Types

- Counters must increase monotonically within a process's lifetime.
- Gauges must reflect current state and be able to decrease.
- Rate MBeans must be exported as gauges.
- Percentiles must include units and labels describing request type.

If a counter metric decreases without a restart, a rule may be mapping the wrong attribute or the MBean resets on a window.

### 18.2. Checking Units

Use accurate suffixes:

- `_bytes` for bytes.
- `_seconds` for seconds.
- `_milliseconds` only when keeping milliseconds; prefer converting to seconds if rules support it.
- `_total` for counters.
- `_ratio` for ratios from 0 to 1.

Do not add bytes with MiB or milliseconds with seconds in the same query.

### 18.3. Checking Label Consistency

All brokers emitting the same metric must use the same label keys. If one broker exports `broker_id` while another lacks it, aggregate queries can produce inconsistent series.

Attach infrastructure labels like `cluster`, `environment`, `broker_id`, and `role` via Prometheus service discovery or relabel configs rather than embedding everything inside JMX rules.

### 18.4. Checking Metrics Across Restarts

JVM/process counters reset when a broker restarts. Prometheus `rate()` handles counter resets if the metric is declared with the right type and has enough samples. Dashboards must distinguish process restart periods from actual traffic drops.

## 19. Common Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Metrics port not open | Agent not passed to JVM, port conflict, or wrong bind host | Check command line, startup logs, and sockets |
| Broker fails to start after adding agent | Wrong JAR/config path, Java version, or agent option syntax | Read JVM startup error, verify artifact and syntax |
| Endpoint returns 404 | Wrong path or reverse proxy routing error | Check `/metrics`, proxy mapping, and exporter mode |
| Endpoint returns 200 but no Kafka metrics | Rules do not match or MBean does not exist yet | Check ObjectName/attribute and exporter logs |
| `jmx_scrape_error` present | Error accessing MBean or rule/attribute | Inspect agent logs and rule patterns |
| Metric name differs from dashboard | Rule capture group/casing or exporter version changed | Check raw `/metrics` and config version |
| Duplicate metrics appear | Multiple rules match the same MBean/attribute or agent runs twice | Review rule order and JVM options |
| Prometheus target DOWN | Firewall, DNS, bind address, process, or TLS | Check `/targets`, curl from Prometheus host, and network policy |
| High scrape duration | Too many MBeans/attributes or overloaded exporter JVM | Narrow include list, rules, and scrape interval |
| Prometheus cardinality spikes | `topic`/`client`/`partition` labels too broad | Analyze series count, whitelist, and relabel/drop |
| Broker CPU increases after rollout | Exporter scraped too often or overly broad rules | Compare CPU before/after, reduce MBeans and scrape frequency |
| Heap stable but container OOM | Native memory/RocksDB/direct buffer/RSS grew | Check process RSS, cgroup memory, and native allocations |
| Metrics missing after broker upgrade | MBean name/attribute changed | Compare new version's MBeans and update rules |
| Only one broker missing metrics | Config/agent version or broker role differs | Compare JVM options, JAR checksums, YAML, and broker role |

## 20. Production Deployment Checklist

- Java agent vs. standalone exporter chosen based on network architecture.
- JMX Exporter JAR version/checksum is managed.
- Each JVM process has its own exporter port.
- Agent option is appended without overwriting existing JVM options.
- YAML rules select only necessary MBeans/attributes.
- Metric names have consistent prefixes, types, and units.
- Broker metrics include traffic, replication, request latency, and thread pools.
- JVM metrics include heap, GC, threads, and process/container memory.
- Client/Connect/Streams JVMs are instrumented separately when needed.
- Prometheus targets have cluster/environment/instance/broker role labels.
- Scrape interval/timeout balance cost and detection needs.
- Dashboards show throughput, replication, request latency, JVM, and client health.
- Alerts include `for`, severity, runbook, and dashboard link.
- Cardinality is controlled; no dynamic IDs used as labels.
- Metrics endpoints are accessible only from authorized networks.
- Remote JMX/RMI is not exposed on public interfaces.
- Rolling restart, config update, and rollback procedures are in place.
- `/metrics`, Prometheus `/targets`, and metric semantics are verified post-rollout.
- Broker restarts tested and counter reset/rate behavior verified.
- Plan exists to update rules when upgrading Kafka/JDK/exporter.

## 21. Self-Check Questions

1. How do JMX, MBean, JMX Exporter, and Prometheus differ in role?
2. Why does Prometheus not scrape JMX MBeans directly?
3. How does a Java agent differ from a standalone JMX Exporter in connectivity and security?
4. Why does attaching an exporter to a broker not collect metrics from Kafka Connect workers?
5. What groups of information do `BrokerTopicMetrics` and `ReplicaManager` provide?
6. How do counter, gauge, rate, and percentile differ?
7. Why is `rate()` used for counters but not for gauges?
8. What risks do `UnderReplicatedPartitions` and `UnderMinIsrPartitionCount` reflect?
9. What issues do request queue time and total request time help distinguish?
10. Why does heap usage not reflect the entire memory usage of a Kafka process?
11. When do producer/consumer JVMs need separate instrumentation?
12. What does `includeObjectNames` help control?
13. Why can `client-id` or `topic` labels increase cardinality?
14. Is `UP` in Prometheus sufficient to prove metrics are correct?
15. Why must MBean names be checked after upgrading Kafka/JDK?
16. Why is a rolling restart needed when adding a Java agent to brokers?
17. How do you secure the `/metrics` endpoint?
18. Which dashboard panels help detect an overloaded broker or unhealthy replication?

## 22. References

- Prometheus JMX Exporter — [Configuration and Java agent](https://github.com/prometheus/jmx_exporter)
- Prometheus — [Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- Prometheus — [Configuration and scrape jobs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- Prometheus — [Query functions: rate and increase](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- Apache Kafka — [Monitoring](https://kafka.apache.org/documentation/#monitoring)
- Apache Kafka — [Broker metrics](https://kafka.apache.org/documentation/#broker_monitoring)
- Apache Kafka — [Producer and consumer monitoring](https://kafka.apache.org/documentation/#monitoring)

## Conclusion

JMX provides internal MBean metrics within Kafka and the JVM; JMX Exporter converts them into HTTP metrics for Prometheus to scrape. A Java agent is a convenient choice for brokers, Connect workers, and Streams applications because each JVM has its own endpoint without opening remote JMX/RMI. Your metric suite should focus on throughput, replication, request latency, thread pools, JVM, and client behavior. Rules must establish consistent names/types/units, control label cardinality, and be verified on the exact Kafka/JDK version. Securing the metrics endpoint, deploying via rolling rollout, verifying `/metrics`/Prometheus targets, and maintaining dashboards/alerts/runbooks make the observability system valuable in production operations.
