# Dashboards for Cluster Health and a Specific Business Flow

Kafka dashboards must help two audiences answer two distinct yet closely related questions: is the cluster healthy enough to store and serve data, and is the business flow processing data accurately, completely, and on time?

Brokers can continue accepting Produce requests while a consumer group builds a backlog. Consumers can read records quickly while database processing stalls. Kafka Streams can report `RUNNING` while a task fails or drops records. Thus, a dashboard showing only CPU, RAM, and throughput cannot reflect the health of an event streaming system.

This lesson designs two linked dashboards: a Kafka cluster health dashboard and a dashboard for a specific business flow. The running example is an order-processing flow: an API accepts orders, Kafka stores events, Kafka Streams enriches data, a billing service processes payments, and a database records outcomes. Metrics, SLIs/SLOs, Prometheus queries, alerts, and runbooks are built around that flow.

## 1. Objectives and Observation Scope

A good operational dashboard should expose:

- **Availability:** are brokers, controllers, connectors, stream applications, and consumers running?
- **Reliability:** are any partitions offline, replicas out of sync, requests failing, or events dropped/sent to DLQ?
- **Performance:** are throughput, request latency, processing latency, and end-to-end latency within bounds?
- **Backlog:** how much faster are producers generating data than consumers processing it; is the backlog growing or shrinking?
- **Capacity:** do CPU, heap, GC, disk, network, partitions, and connections have sufficient headroom?
- **Business outcome:** do accepted, succeeded, failed, and completed orders match business expectations?

Dashboards do not replace logs, traces, tests, or incident procedures. Dashboards detect symptoms and narrow scope; logs and traces pinpoint causes on individual requests/events.

## 2. Two-Tier Observability Model

Dashboards should have a cluster tier and a business-flow tier.

~~~mermaid
flowchart TB
    subgraph DATA["Order business flow"]
        A["orders-api"] --> B["orders topic"]
        B --> C["order-enrichment Streams"]
        C --> D["enriched-orders topic"]
        D --> E["billing-service"]
        E --> F["payment database"]
        E --> G["payment-completed event"]
    end

    subgraph SIGNALS["Signal sources"]
        H["Kafka broker / KRaft JMX"]
        I["Producer / Consumer JMX"]
        J["Streams / Connect JMX"]
        K["Node / JVM metrics"]
        L["Micrometer business metrics"]
        M["OpenTelemetry traces and logs"]
    end

    H --> N["Prometheus / Metrics backend"]
    I --> N
    J --> N
    K --> N
    L --> N
    M --> O["Trace and log backend"]
    N --> P["Grafana: Cluster dashboard"]
    N --> Q["Grafana: Business flow dashboard"]
    O --> Q
    N --> R["Alertmanager"]
~~~

**The cluster health dashboard** answers whether brokers, KRaft quorum, replication, storage, request handlers, and network are operating normally.

**The business flow dashboard** answers whether events traverse each stage completely, whether processing meets SLOs, where backlogs reside, and which stage generates errors.

Both dashboards must share consistent identifying labels such as `cluster`, `environment`, `service`, `flow`, `topic`, and `consumer_group` so responders can pivot directly from business panels to corresponding Kafka panels.

## 3. Metrics, Logs, and Traces Complement Each Other

### 3.1. Metrics

Metrics are time-aggregatable numbers:

- Records sent/received per second.
- Consumer lag by topic, partition, and group.
- Request error ratios.
- p95/p99 latencies.
- Offline or under-replicated partition counts.
- Completed and failed order counts.

Metrics fit dashboards, alerts, and long-term trends.

### 3.2. Logs

Logs capture detailed events from brokers, connectors, stream processors, or applications:

- Authentication/authorization failures.
- Producer send failures.
- Consumer rebalances.
- Tasks or connectors transitioning to `FAILED`.
- Deserialization exceptions.
- Database timeouts.
- Events routed to dead-letter topics.

Logs should include timestamp, service, environment, trace ID, correlation ID, and topic/partition/offset where applicable. Never log sensitive payloads or secrets.

### 3.3. Distributed Traces

Traces link a single execution across multiple services. For instance, one order may traverse:

1. HTTP request at `orders-api`.
2. Producer sending an event to `orders`.
3. Kafka Streams reading and enriching the event.
4. Streams producer writing `enriched-orders`.
5. `billing-service` reading the event.
6. Database committing payment.
7. Service emitting `payment-completed`.

Trace context should propagate via Kafka record headers following W3C Trace Context or compatible instrumentation. Traces identify which stage adds latency, while metrics tell you whether the problem is widespread.

Never use trace IDs or order IDs as metric labels because their cardinality is virtually unbounded.

## 4. Define SLIs and SLOs Before Designing Panels

Do not start by picking a long list of metrics. First define what constitutes a healthy business flow.

### 4.1. SLIs for the Order Flow

| SLI | Measurement | Meaning |
|---|---|---|
| Ingest success rate | Events accepted by Kafka / events acknowledged by API | Are API and producer getting events into Kafka? |
| Processing success rate | Successfully processed events / events reaching processing stage | Are Streams/services completing logic? |
| End-to-end completion rate | Completed orders / accepted orders | Are final outcomes being achieved? |
| End-to-end latency | Time from event creation to business completion | How long must users wait? |
| Backlog age | Age of the oldest incomplete event | How delayed is pending data? |
| Duplicate rate | Duplicate business events / processed events | Is idempotency working? |
| Dead-letter rate | Events sent to DLQ / processed events | How many records fail automatic handling? |

Completion rates require an unambiguous denominator and time window. Newly accepted events not yet due for processing should not immediately count as failures. Asynchronous flows need defined valid wait windows and terminal event states.

### 4.2. Example SLOs

Illustrative targets for the orders system:

- 99.9% of orders complete within 5 seconds.
- 99.95% of events are accepted by Kafka during operating hours.
- Processing failure rate stays below 0.1% over a 30-minute window.
- Zero offline partitions.
- Zero partitions staying below min ISR for prolonged periods.
- Consumer backlog remains within business-defined event age thresholds.

These numbers are not Kafka defaults. Product and operations teams must choose thresholds matching traffic, user expectations, capacity, and real error budgets.

### 4.3. Error Budget

With a 99.9% completion SLO, the error budget is 0.1% of events in the evaluation window. When error budget burns quickly, prioritize reliability work—fixing bugs, scaling capacity, or halting risky changes—rather than chasing throughput alone.

An SLO dashboard should display:

- Current SLO attainment.
- Error rates across short and long windows.
- Remaining error budget.
- Burn rate.
- Error event counts and total events in the same window.

## 5. Metrics Collection Architecture

Kafka and Java clients expose metrics via JMX. Prometheus scrapes metrics exposed over HTTP by JMX Exporter. Spring Boot apps can expose Micrometer metrics. Node exporter provides OS metrics.

### 5.1. Core Components

| Component | Role |
|---|---|
| Kafka JMX | Exposes broker, controller, producer, consumer, Connect, and Streams metrics |
| Prometheus JMX Exporter | Reads JMX MBeans and serves Prometheus metrics |
| Micrometer | Collects business metrics in Spring Boot/Java |
| Node exporter | Host CPU, RAM, filesystems, network, and disk |
| Consumer lag exporter | Calculates group lag from committed offsets and log-end offsets |
| Prometheus | Scrapes, stores, and queries time series |
| Grafana | Dashboards and metric exploration |
| Alertmanager | Groups, routes, and delivers alerts |
| OpenTelemetry Collector | Receives, processes, and forwards traces/logs/metrics per observability architecture |

Kafka 4.4 exposes broker and Java client metrics via JMX. Remote JMX is disabled by default; if enabled, protect it with authentication, network access controls, and admin authorization. Never expose JMX ports to the Internet or untrusted networks.

### 5.2. Using the JMX Exporter Java Agent

The Java agent runs inside the broker or application JVM. This is generally simpler to deploy than remote JMX/RMI.

Example launching a Java process with the agent:

~~~bash
java \
  -javaagent:jmx_prometheus_javaagent.jar=127.0.0.1:9404:exporter.yaml \
  -jar application.jar
~~~

The agent serves metrics on loopback port 9404. If Prometheus runs on another host/container, configure the bind address and network policies so Prometheus can reach it while restricting the endpoint to monitoring networks.

For Kafka brokers, append the agent to broker JVM options using your distribution's or container image's startup mechanism. Do not confuse the JMX Exporter Java agent with `JMX_PORT`: the agent reads MBeans in-process and serves HTTP, whereas remote JMX opens a JMX/RMI port.

### 5.3. Prometheus Scrape Configuration

Example Prometheus configuration:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: kafka-brokers
    static_configs:
      - targets:
          - broker-1:9404
          - broker-2:9404
          - broker-3:9404
        labels:
          cluster: kafka-prod
          environment: production

  - job_name: kafka-connect
    static_configs:
      - targets:
          - connect-1:9404
          - connect-2:9404
        labels:
          cluster: kafka-prod
          environment: production

  - job_name: business-services
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-api:8080
          - billing-service:8080
          - order-streams:8081
        labels:
          environment: production

  - job_name: node-exporter
    static_configs:
      - targets:
          - broker-1:9100
          - broker-2:9100
          - broker-3:9100
        labels:
          cluster: kafka-prod
          environment: production
~~~

This is a structural example. Adjust hostnames, ports, metrics paths, and labels for your environment. Spring Boot requires the Prometheus registry dependency and enabling the Actuator endpoint.

### 5.4. Choosing Metric Mappings for JMX Exporter

JMX Exporter maps MBean ObjectNames and attributes to metric names/labels. Define explicit rules for needed MBeans rather than scraping everything blindly into dashboards.

Illustrative standardized metric names:

| Kafka MBean / Attribute | Suggested Normalized Metric |
|---|---|
| ReplicaManager / UnderReplicatedPartitions | `kafka_server_under_replicated_partitions` |
| ReplicaManager / UnderMinIsrPartitionCount | `kafka_server_under_min_isr_partition_count` |
| ReplicaManager / OfflineReplicaCount | `kafka_server_offline_replica_count` |
| KafkaController / OfflinePartitionsCount | `kafka_controller_offline_partitions` |
| KafkaController / ActiveControllerCount | `kafka_controller_active_count` |
| BrokerTopicMetrics / BytesInPerSec | `kafka_server_bytes_in_per_second` |
| BrokerTopicMetrics / BytesOutPerSec | `kafka_server_bytes_out_per_second` |

The metric names above illustrate standardized exporter rule conventions. Actual names depend on mapping configurations; always verify `/metrics` output before writing PromQL.

## 6. Kafka Cluster Health Dashboard

A cluster dashboard should start with a readable overview row, followed by detailed sections for availability, replication, requests, capacity, and KRaft.

### 6.1. Overview Row

| Panel | Metric / Data Source | Expected State |
|---|---|---|
| Broker up | Prometheus `up` per broker target | All target brokers scraping cleanly |
| Active broker count | KRaft controller metric | Equals expected broker count |
| Active controller count | `ActiveControllerCount` | Exactly one active controller cluster-wide |
| Offline partitions | `OfflinePartitionsCount` | 0 |
| Under-replicated partitions | `UnderReplicatedPartitions` | 0 when cluster is steady |
| Under-min-ISR partitions | `UnderMinIsrPartitionCount` | 0 |
| Unclean leader elections | `UncleanLeaderElectionsPerSec` | 0 in normal operations |
| Disk free | Node exporter | Sufficient headroom for retention and write rate |

Overview panels should show current values, 1-hour trends, and drill-down links to related brokers/topics/partitions.

### 6.2. Availability and Replication

Key metric group:

| Kafka 4.4 Metric | Meaning |
|---|---|
| `UnderReplicatedPartitions` | Partitions with ISR smaller than configured replica count |
| `UnderMinIsrPartitionCount` | Partitions with ISR below `min.insync.replicas` |
| `OfflineReplicaCount` | Offline replicas on the broker |
| `OfflinePartitionsCount` | Offline partitions observed by the controller |
| `IsrShrinksPerSec` | ISR shrink rate |
| `IsrExpandsPerSec` | ISR expansion rate |
| `UncleanLeaderElectionsPerSec` | Leader elections not restricted to the ISR |
| `LeaderElectionRateAndTimeMs` | Leader election frequency and duration |
| `PartitionCount` | Partitions hosted per broker |
| `LeaderCount` | Leader replicas hosted per broker |

URP can appear transiently during broker restarts or replica catch-ups. Combine persistence, ISR shrinks, broker availability, and business impact to gauge severity.

`UnderMinIsrPartitionCount > 0` is more severe than ordinary URP because `acks=all` producers can no longer satisfy `min.insync.replicas`.

Several `ReplicaManager` metrics are exposed per broker. Display per-broker values to spot troubled nodes; when aggregating cluster-wide, use `sum` only if the exporter emits unique series per partition. When scraping broker-local gauges that repeat across brokers, use `max` or deduplicate by topic/partition to avoid double-counting partitions.

### 6.3. Request Performance

Monitor request types `Produce`, `FetchConsumer`, and `FetchFollower`:

- Request rate.
- Error rate by request type and error code.
- Request total time.
- Request queue time.
- Local processing time.
- Remote wait time.
- Response send time.
- Request queue size.

`TotalTimeMs` breaks down into queue, local, remote, and response send phases. This helps pinpoint bottlenecks:

- Rising queue time: requests waiting for worker threads.
- Rising local time: slow broker local processing due to CPU, disk, or workload.
- Rising remote time on `acks=all` Produce: slow follower replicas.
- Rising response send time: network issues or slow-reading clients.

### 6.4. Network and Thread Pools

Key metrics:

- `NetworkProcessorAvgIdlePercent`: network processor idle ratio.
- `RequestHandlerAvgIdlePercent`: request handler idle ratio.
- `RequestQueueSize`: queued requests waiting for processing.
- Bytes in/out per broker and topic.
- Replication bytes in/out.

Kafka documentation cites idle ratios above roughly 0.3 as a healthy rule of thumb. This is not a hard threshold; evaluate alongside traffic, CPU, and request latency.

Sustained drops in idle ratios coupled with rising request queues and latency suggest broker saturation.

### 6.5. Storage and Host Capacity

Kafka JMX reflects log directories, partitions, and segments. Node exporter supplements OS metrics.

| Group | Metrics |
|---|---|
| Disk | Free bytes, utilization, read/write latency, IOPS |
| CPU | CPU usage, load average, container throttling |
| Memory | Available memory, JVM heap, direct memory |
| JVM | GC pauses, allocation rate, thread count |
| Network | Receive/transmit bytes, errors, drops |
| File descriptors | Open descriptors and process limits |

Kafka relies heavily on the OS page cache. Never conclude a broker lacks RAM solely from low JVM heap or high process RSS; inspect page cache, disk latency, and GC together.

### 6.6. KRaft Quorum and Metadata Log

For KRaft clusters, include a dedicated quorum row:

| Metric | Meaning |
|---|---|
| Current State | Quorum member role/state: leader, follower, candidate, etc. |
| Current Leader | ID of the quorum leader |
| Current Epoch | Current epoch |
| High Watermark | Committed position in the metadata log |
| Log End Offset | End offset of the metadata log |
| Commit Latency | Record commit duration |
| Election Latency | Leader election duration |
| Active Controller Count | Active controller flag on node |
| Fenced Broker Count | Fenced brokers |
| Active Broker Count | Active brokers seen by controller |
| OfflinePartitionsCount | Offline partitions |
| MetadataErrorCount | Metadata processing errors on controller |
| Metadata Load/Apply Error Count | Metadata load or apply errors on brokers |

A stable KRaft cluster keeps a quorum leader, keeps members caught up on the metadata log, and avoids repeated leader elections. Track commit/election latencies and error counts rather than merely checking whether controller processes are alive.

### 6.7. Group Coordinator Health

Kafka 4.4 provides broker-side metrics for the group coordinator. These help when consumer or Streams groups rebalance frequently, join slowly, or overload coordinators:

- `consumer-group-count` by state (`Empty`, `Assigning`, `Reconciling`, `Stable`, `Dead`).
- `consumer-group-rebalance-rate` and `consumer-group-rebalance-count`.
- `streams-group-count` by state and `streams-group-rebalance-rate`.
- `event-queue-size` and `event-queue-time-ms-p95/p99`.
- `event-processing-time-ms-p95/p99`.
- `partition-load-time-max/avg` when the coordinator loads offsets/group metadata.
- `thread-idle-ratio-avg` of coordinator threads.

If rebalances climb alongside event queue time or partition load time, inspect coordinator load, group counts, `__consumer_offsets` partition counts, and the brokers hosting those offset partitions. The bottleneck may be group coordination rather than business processors.

## 7. Producer and Consumer Dashboards

### 7.1. Producer Metrics

| Metric | Operational Question |
|---|---|
| `record-send-rate` | How many records/second is the producer sending? |
| `record-error-rate` | How many sends are failing? |
| `record-retry-rate` | How many retries are occurring? |
| `request-latency-avg/max` | How long do broker requests take? |
| `record-queue-time-avg/max` | How long do batches wait in the send buffer? |
| `buffer-available-bytes` | How much producer buffer remains? |
| `bufferpool-wait-ratio` | Are sending threads blocking for buffer space? |
| `produce-throttle-time-avg/max` | How long are brokers throttling the producer? |
| `requests-in-flight` | How many requests await responses? |

If retries rise while final errors remain low, the producer is likely recovering from transient broker/network instability. If retries, request latency, and buffer wait all rise together, throughput may soon drop.

### 7.2. Consumer Metrics

| Metric | Meaning |
|---|---|
| `records-consumed-rate` | Record read rate |
| `bytes-consumed-rate` | Byte read rate |
| `records-lag` | Per-partition lag based on current position |
| `records-lag-max` | Max per-partition lag in metric window |
| `commit-latency-avg/max` | Offset commit latency |
| `assigned-partitions` | Partitions currently owned by the consumer |
| `rebalance-total` | Total rebalances joined |
| `failed-rebalance-total` | Total failed rebalances |
| `last-poll-seconds-ago` | Time since last poll |
| `time-between-poll-max` | Max interval between polls |
| `fetch-throttle-time-avg/max` | Broker fetch throttling duration |

Consumer lag and throughput must be interpreted together. Rising lag with consume rate at 0 points to dead consumers, lost assignments, blocked threads, or processing failures. High lag paired with high consume rate can indicate a consumer actively draining a backlog.

## 8. Consumer Group Lag: Measuring Backlog Properly

### 8.1. Lag by Committed Offset

Common per-partition calculation:

~~~text
consumer_group_lag = log_end_offset - committed_offset
~~~

Example:

| Partition | Log end offset | Committed offset | Lag |
|---|---:|---:|---:|
| 0 | 12,000 | 11,700 | 300 |
| 1 | 18,500 | 18,100 | 400 |
| 2 | 9,200 | 9,150 | 50 |

Total group lag is 750 records. Still, inspect max lag per single partition; one stalled partition can be hidden inside group totals.

If a consumer group has never committed offsets, exporters may return `-1` or omit the series. Never add `-1` into total lag. Display uncommitted state separately.

With transactional topics and `read_committed` consumers, visible data also depends on the Last Stable Offset. Understand your exporter's semantics when comparing LEO and committed offsets.

### 8.2. Distinguishing Current Position from Committed Offset

The Kafka consumer metric `records-lag-max` uses current offset, not committed offset. Current position can advance past committed offset when consumers fetch records without committing yet.

Therefore, use an exporter or tool reading consumer group offsets to compute committed-offset lag. Never treat client `records-lag-max` alone as total group backlog.

### 8.3. Record-Count Lag Alone Is Insufficient

A lag of 10,000 records may equal seconds in a high-traffic topic yet hours in a quiet topic.

Business dashboards also need:

- Age of the oldest incomplete event.
- Estimated time to drain the current backlog.
- New event arrival rate.
- Event processing rate.
- Lag trends over 5, 15, and 60 minutes.

Oldest event age is not a built-in group-lag metric. Instrument gauges/histograms from event timestamps and completion status inside the app, or use an exporter inspecting timestamps of unprocessed offsets per partition. Define timestamp sources clearly and handle clock skew.

When processing rate exceeds production rate, backlog shrinks. When processing rate stays below production rate, backlog keeps growing.

### 8.4. Three-Level Lag Dashboard

1. **Group overview:** total lag, member count, assigned partition count, group state.
2. **Topic overview:** total lag and max lag per topic.
3. **Partition detail:** committed offset, log end offset, lag, leader broker, and owning consumer member.

Add drill-down links from business flow panels directly to the corresponding group/topic/partition view.

## 9. Kafka Connect Metrics

For Kafka Connect, monitor both connectors and tasks.

| Metric | Meaning |
|---|---|
| `status` | Whether task is running, paused, failed, or restarting |
| `running-ratio` | Fraction of time task spends running |
| `source-record-poll-rate` | Source poll rate |
| `source-record-write-rate` | Source write rate to Kafka |
| `sink-record-read-rate` | Sink read rate from Kafka |
| `sink-record-send-rate` | Sink send rate to target system |
| `sink-record-lag-max` | Max lag of sink task |
| `offset-commit-failure-percentage` | Offset commit failure ratio |
| `total-record-errors` | Total record processing errors |
| `total-record-failures` | Total record failures |
| `total-records-skipped` | Total skipped records |
| `total-retries` | Total retries |
| `deadletterqueue-produce-failures` | Failed DLQ writes |

Connect dashboards must show both connector status and every task's status. A connector can report `RUNNING` while one specific task is `FAILED`; checking only aggregate connector status misses task failures.

If source poll rate is high while source write rate is low, check transformations, serialization, producer, or brokers. If sink read rate is high while sink send rate is low, check target systems, batch put latency, and retries.

## 10. Kafka Streams Metrics

Kafka Streams organizes metrics in a hierarchy: client, stream thread, task, processor node, and state store.

### 10.1. Client-Level

- `state`: `KafkaStreams` client state.
- `alive-stream-threads`: living stream threads.
- `failed-stream-threads`: failed stream threads since startup.
- `application-id`: logical application ID.

### 10.2. Thread-Level

- `process-rate`: record processing rate.
- `process-latency-avg/max`: processing duration.
- `poll-rate`: consumer poll rate.
- `commit-rate`: commit rate.
- `task-created-rate` and `task-closed-rate`.
- `blocked-time-ns-total`: time thread spent blocked on brokers.
- Rebalance callback latency.

### 10.3. Task and Processor Node

- `process-rate` and `process-latency`.
- `record-lateness-avg/max`.
- `dropped-records-rate/total`.
- `active-buffer-count`.
- `record-e2e-latency-avg/max` on supported processor nodes.
- `records-consumed-total` and `records-produced-total`.

Streams' record E2E metric compares record timestamps against processing time. At terminal nodes, completion timestamps may be recorded per batch, forming an upper bound for records in that batch. If SLOs require measuring up to database commit or business completion, instrument application-level business metrics as shown below.

### 10.4. State Stores

- `get`/`put` latency.
- iterator/range latency.
- RocksDB metrics.
- Store size, disk usage, and caches.
- State restore duration and restore rate.

Kafka 4.4 defines three recording levels: `info`, `debug`, and `trace`. Use `info` as the baseline. Enable `debug`/`trace` selectively for specific apps or windows during deep troubleshooting, as metric counts scale rapidly across threads, tasks, processor nodes, and state stores.

## 11. Dashboard for the Order Business Flow

Example flow:

~~~mermaid
flowchart LR
    A["Orders API"] -->|accepted| B["orders"]
    B -->|consumed| C["Order Enrichment"]
    C -->|produced| D["enriched-orders"]
    D -->|consumed| E["Billing Service"]
    E -->|database commit| F["Payment DB"]
    E -->|completed event| G["payment-completed"]
~~~

Each stage needs input signals, output signals, errors, and latency.

### 11.1. Business Overview Row

| Panel | Metric |
|---|---|
| Orders accepted | Total orders accepted by API |
| Orders published | Events sent to Kafka |
| Orders enriched | Events processed by Kafka Streams |
| Payments completed | Database recorded payment |
| End-to-end p99 | p99 from order acceptance to completion |
| Oldest unfinished event age | Age of longest-pending incomplete event |
| Processing error rate | Failed event ratio |
| DLQ rate | Ratio of events routed to dead-letter topic |

The `Payments completed` panel must measure the final business state. Never use successful Produce counts as a proxy for completed orders.

### 11.2. Stage Throughput

Plot together:

- Orders API accepted/sec.
- Producer send/sec.
- Streams input processed/sec.
- Streams output produced/sec.
- Billing consumer processed/sec.
- Payment DB commits/sec.
- `payment-completed` events/sec.

If input runs at 1,000 events/s while output stays at 800 events/s persistently, investigate the 200 events/s gap. Gaps can reflect valid filtering, retries, DLQ routing, errors, or growing backlogs; dashboards should display those buckets explicitly to avoid misdiagnosis.

### 11.3. End-to-End Latency

Measure from event creation/acceptance to business completion:

~~~text
e2e_latency = completed_at - event_created_at
~~~

Track p50, p95, and p99. Averages hide slow event tails.

When timestamps originate across different machines, keep system clocks synchronized. Clock skew can make calculated latencies negative or distorted. Use traces for span-level timing and standardize timestamp semantics for business events.

### 11.4. Backlog Age and Time to Drain

Backlog age shows how long the oldest event has waited. Time to drain estimates how long clearing the current backlog will take:

~~~text
net_processing_rate = consumer_processing_rate - producer_arrival_rate

time_to_drain = backlog / net_processing_rate
~~~

This formula is valid only when `net_processing_rate` is positive. If consumers cannot outpace new arrivals, the backlog will not clear on its own. When net rate is zero or negative, dashboards should display "cannot drain at current throughput."

### 11.5. Errors, Retries, and DLQ

Separate:

- API validation errors.
- Producer errors.
- Deserialization errors.
- Business processing failures.
- Database errors.
- Retry attempts.
- DLQ records.
- Intentionally skipped events.

Rising retries do not necessarily mean final failure. Rising DLQ counts indicate records needing business intervention. For intentionally skipped events, emit metrics and audit logs documenting which records were skipped per policy.

## 12. Instrumenting Business Metrics in Spring Boot

Kafka JMX does not know whether an order's payment succeeded. Applications must emit their own business-outcome metrics.

Example using Micrometer:

~~~java
import java.time.Duration;
import java.time.Instant;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderFlowMetrics {

    private final Counter accepted;
    private final Counter published;
    private final Counter enriched;
    private final Counter completed;
    private final Counter failed;
    private final Counter retried;
    private final Counter deadLettered;
    private final Timer endToEnd;

    public OrderFlowMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("business.events.accepted")
            .tag("flow", "orders")
            .register(registry);

        this.published = Counter.builder("business.events.published")
            .tag("flow", "orders")
            .register(registry);

        this.enriched = Counter.builder("business.events.enriched")
            .tag("flow", "orders")
            .register(registry);

        this.completed = Counter.builder("business.events.completed")
            .tag("flow", "orders")
            .register(registry);

        this.failed = Counter.builder("business.events.failed")
            .tag("flow", "orders")
            .register(registry);

        this.retried = Counter.builder("business.events.retried")
            .tag("flow", "orders")
            .register(registry);

        this.deadLettered = Counter.builder("business.events.dead_lettered")
            .tag("flow", "orders")
            .register(registry);

        this.endToEnd = Timer.builder("business.event.e2e")
            .tag("flow", "orders")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void onAccepted() {
        accepted.increment();
    }

    public void onPublished() {
        published.increment();
    }

    public void onEnriched() {
        enriched.increment();
    }

    public void onCompleted(Instant eventCreatedAt) {
        completed.increment();
        Duration duration = Duration.between(
            eventCreatedAt,
            Instant.now()
        );

        if (!duration.isNegative()) {
            endToEnd.record(duration);
        }
    }

    public void onFailed() {
        failed.increment();
    }

    public void onRetried() {
        retried.increment();
    }

    public void onDeadLettered() {
        deadLettered.increment();
    }
}
~~~

This snippet illustrates metric instrumentation; invoke each method at its exact business boundary:

- `onAccepted()` after the API accepts the request per your contract definition.
- `onPublished()` after the producer receives send confirmation per application delivery semantics.
- `onEnriched()` after enrichment completes and output is emitted.
- `onCompleted()` after the database transaction commits or business completion is confirmed.
- `onFailed()` only on terminal failure with no further retries per policy—never increment on transient attempt failures.
- `onRetried()` on each actual retry attempt.
- `onDeadLettered()` once the record is successfully written to the DLQ.

If completion is incremented before the database commits, dashboards may report success despite rolled-back transactions. Place instrumentation at exact business boundaries.

To track transient failures separately, add a counter like `business.events.attempt_failed`, keeping `business.events.failed` strictly for terminal failures so retries do not inflate business failure ratios.

These example metrics export as Prometheus counters and histograms following Micrometer naming conventions. Confirm exact exported names on `/actuator/prometheus`.

### 12.1. Never Use Business IDs as Metric Labels

Never add labels such as:

- `order_id`
- `customer_id`
- `payment_id`
- `trace_id`
- `request_id`
- email or username

Every unique value spawns a new time series, bloating Prometheus RAM, CPU, and disk usage. Keep IDs in structured logs or trace attributes for investigating individual transactions.

Suitable labels have finite value sets:

- `environment`
- `service`
- `flow`
- `stage`
- `topic`
- `result`
- normalized `error_type`

## 13. PromQL for Dashboards

Kafka JMX metric names depend on exporter mapping rules. Cluster queries below use the normalized names from the exporter configuration section. Business queries use the Micrometer example's metric contract.

### 13.1. Target Availability

~~~promql
up{job="kafka-brokers"}
~~~

Panel per broker showing which targets fail scrapes. `up=0` can reflect a dead process, unreachable exporter endpoint, or monitoring network issue; check broker health independently.

### 13.2. Under-Replicated Partitions

~~~promql
max by (cluster) (
  kafka_server_under_replicated_partitions
)
~~~

If scraped per broker, this query returns the highest per-broker value. To compute exact unique partitions cluster-wide, use a metric deduplicated by topic/partition.

### 13.3. Under-Min-ISR Partitions

~~~promql
max by (cluster) (
  kafka_server_under_min_isr_partition_count
)
~~~

This query assumes the exporter emits per-broker gauges. If the exporter emits unique per-partition series, aggregate across partitions rather than taking `max`.

### 13.4. Offline Partitions

~~~promql
max by (cluster) (
  kafka_controller_offline_partitions
)
~~~

### 13.5. Orders Accepted Throughput

~~~promql
sum by (flow) (
  rate(business_events_accepted_total[5m])
)
~~~

This measures API order acceptance rate. To measure producer send rate, use Kafka producer `record-send-rate` or client/topic-normalized producer metrics.

### 13.6. Business Completion Throughput

~~~promql
sum by (flow) (
  rate(business_events_completed_total[5m])
)
~~~

### 13.7. Processing Failure Ratio

~~~promql
sum by (flow) (
  rate(business_events_failed_total[5m])
)
/
clamp_min(
  sum by (flow) (
    rate(business_events_completed_total[5m])
    + rate(business_events_failed_total[5m])
  ),
  1e-9
)
~~~

### 13.8. End-to-End p99

~~~promql
histogram_quantile(
  0.99,
  sum by (le, flow) (
    rate(business_event_e2e_seconds_bucket[5m])
  )
)
~~~

Histograms must be enabled in the application. If only client-side percentiles are emitted without histogram buckets, `histogram_quantile` will not work.

### 13.9. Consumer Group Lag

~~~promql
sum by (cluster, consumer_group, topic) (
  kafka_consumergroup_lag
)
~~~

`kafka_consumergroup_lag` is an example metric from a group lag exporter, not a built-in Kafka broker metric. Verify labels and offset calculation semantics before using it.

### 13.10. Max Lag per Partition

~~~promql
max by (cluster, consumer_group, topic) (
  kafka_consumergroup_lag
)
~~~

This panel catches a single stalled partition even when total topic lag remains small.

## 14. Designing Grafana Layouts

### 14.1. Dashboard 1: Kafka Cluster Overview

| Position | Panels | Visualization |
|---|---|---|
| Row 1 | Broker up, active controller, offline partitions, URP, under-min-ISR | Stat |
| Row 2 | Produce/Fetch request rates and bytes in/out | Time series |
| Row 3 | Request p95/p99, request queue, network/request-handler idle | Time series |
| Row 4 | ISR shrink/expand, leader elections, replica lag | Time series |
| Row 5 | Partition/leader distribution across brokers | Bar chart |
| Row 6 | Disk free, CPU, heap, GC pauses, network | Time series |
| Row 7 | KRaft quorum state, leader, commit/election latency | Stat + time series |
| Row 8 | Offline log directories, retention, reassignments | Table + time series |

Recommended dashboard variables:

- `cluster`
- `environment`
- `broker_id`
- `topic`
- `request_type`
- `time_range`

Default to the whole cluster; during incidents, responders filter down to a specific broker or topic.

### 14.2. Dashboard 2: Orders Business Flow

| Position | Panels | Visualization |
|---|---|---|
| Row 1 | Accepted, completed, failure rate, DLQ, E2E p99 | Stat |
| Row 2 | Per-stage throughput | Time series |
| Row 3 | E2E latency p50/p95/p99 | Time series |
| Row 4 | Total and max consumer lag by topic/group | Time series |
| Row 5 | Oldest event age and time to drain | Stat + time series |
| Row 6 | Retries, processing errors, DLQ by stage | Time series |
| Row 7 | Streams state/thread health and Connect task status | Table |
| Row 8 | Trace exemplars and log links | Links / trace view |

Recommended dashboard variables:

- `flow`
- `environment`
- `cluster`
- `topic`
- `consumer_group`
- `service`
- `stage`

Include links from the E2E latency panel to the trace backend and from lag panels to consumer group detail views.

### 14.3. Drilling Down from Business to Cluster

For example, when an operator sees Orders E2E p99 rising:

1. Open the throughput panel to see which stage dropped.
2. Open consumer lag to locate the backlogged topic/group.
3. Open the cluster dashboard filtered to the relevant topic and brokers.
4. Inspect request latency, ISR, disk, network, and broker saturation.
5. Open traces of slow events to see whether time went into Kafka, Streams, or the database.
6. Open logs by trace ID or topic/partition/offset to pinpoint specific errors.

Well-designed dashboards minimize the hops needed to move from symptom to root cause.

## 15. Alerting: Alerting by Impact

Do not alert on every non-zero metric. Alerts should specify severity, sustained duration, clear conditions, and next steps.

### 15.1. Cluster Alerts

| Alert | Reference Condition | Severity |
|---|---|---|
| BrokerDown | Broker target down persistently | Critical |
| OfflinePartitions | Offline partitions > 0 | Critical |
| UnderMinISR | Partitions below min ISR > 0 | Critical |
| UnderReplicatedPartitions | URP > 0 persistently | Warning/Critical depending on scope |
| UncleanLeaderElection | Any unclean election occurs | Critical |
| ControllerElectionChurn | Controller elections spike abnormally | Critical |
| DiskLow | Free disk below safety threshold | Warning/Critical |
| BrokerRequestSaturation | Low idle ratio with rising queues/latency | Warning |
| KRaftQuorumDegraded | No quorum leader or sharp commit latency increase | Critical |

### 15.2. Business Alerts

| Alert | Reference Condition | Severity |
|---|---|---|
| OrdersCompletionSLOBurn | Burn rate exceeds threshold | Critical |
| OrdersE2ELatencyHigh | p99 breaches SLO continuously | Warning/Critical |
| ConsumerLagGrowing | High lag continuing to climb | Warning |
| OldestEventTooOld | Incomplete event exceeds allowed age | Critical |
| ProcessingErrorRateHigh | Error ratio breaches SLO | Warning/Critical |
| DeadLetterRateHigh | DLQ rises above normal level | Warning |
| NoBusinessProgress | Input present while completion stalls | Critical |
| ConnectTaskFailed | Critical task transitions to `FAILED` | Warning/Critical |
| StreamsThreadFailed | Stream thread failed or app in `ERROR` | Critical |

### 15.3. Example Prometheus Alert Rules

~~~yaml
groups:
  - name: kafka-cluster
    rules:
      - alert: KafkaBrokerTargetDown
        expr: up{job="kafka-brokers"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Kafka broker metrics target is unavailable"
          description: "Check broker process, exporter endpoint, and network."

      - alert: KafkaOfflinePartitions
        expr: kafka_controller_offline_partitions > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Kafka has offline partitions"
          description: "Check brokers, leader election, and replica availability."

      - alert: KafkaUnderMinISR
        expr: kafka_server_under_min_isr_partition_count > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Kafka partitions are below min ISR"
          description: "Check ISR, broker health, and replication lag."

  - name: orders-business
    rules:
      - alert: OrdersE2ELatencyHigh
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, flow) (
              rate(business_event_e2e_seconds_bucket[5m])
            )
          ) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Orders end-to-end p99 latency exceeds example SLO"
          description: "Investigate stages with rising latency and matching backlog."
~~~

Cluster rule metric names depend on exporter mapping. The 5-second threshold illustrates the lesson's sample SLO; substitute your actual SLO.

### 15.4. Alerts Must Be Actionable

A useful alert provides:

- Severity and owner.
- Affected cluster, broker, topic, group, or service.
- Current value and threshold.
- Dashboard link.
- Runbook link.
- Initial triage steps.
- Resolution criteria.

Never page operations on brief spikes. Combine `for`, moving windows, and correlated signals to reduce false positives.

## 16. Analyzing Common Scenarios

### 16.1. Healthy Brokers but Falling Business Completion

Symptoms:

- Brokers up normally.
- Offline partitions = 0.
- Producer throughput steady.
- Consumer lag rising.
- Business completion rate dropping.

Investigation:

1. Check whether the consumer group has active members.
2. Check assigned partitions.
3. Check `last-poll-seconds-ago`, poll intervals, and rebalances.
4. Check consumer processing latency.
5. Check database connection pools and query latencies.
6. Check retry/DLQ errors.

The root cause most likely sits in the consumer or downstream database rather than brokers.

### 16.2. Rising Under-Replicated Partitions

Symptoms:

- URP increasing.
- ISR shrinks increasing.
- Replica lag increasing.
- Replication bytes dipping or imbalanced.
- Produce request latency rising when using `acks=all`.

Investigation:

1. Identify offline or slow replica brokers.
2. Check disk latency and network.
3. Check broker CPU/GC.
4. Check whether reassignments or maintenance are running.
5. Confirm ISR recovery.

Never automatically adjust replication factor or `min.insync.replicas` to mask the issue.

### 16.3. Rising Consumer Lag Despite High Consume Rate

Symptoms:

- Producer rate exceeds consumer processing rate.
- Consumers remain active.
- Lag climbs continuously.
- E2E latency degrades.

Investigation:

1. Compute net processing rate.
2. Check partitions for traffic skew.
3. Compare partition count vs. consumer count.
4. Check downstream processing latency.
5. Evaluate scaling consumers or optimizing processing.
6. Determine whether the backlog can drain within SLO.

Adding consumers helps only if sufficient partitions and downstream capacity exist.

### 16.4. Low Consumer Lag Yet High Event Age

The group may be reading new records on most partitions while one older partition stalls; or traffic is sparse so record lag is small while event age grows large.

Inspect per-partition lag, timestamp of the oldest incomplete event, and business completion state rather than relying solely on total lag.

### 16.5. Kafka Streams `RUNNING` Yet Output Drops

Inspect:

- `alive-stream-threads` and `failed-stream-threads`.
- `process-rate` and `process-latency`.
- `dropped-records-rate`.
- `active-buffer-count`.
- State store latency and disk.
- Rebalances/task assignments.
- Streams client producer errors/retries.
- Exception handler logs.

A `RUNNING` process does not prove every task processes cleanly.

### 16.6. Connect Connector `RUNNING` Yet Sink Data Lags

Inspect task statuses, `sink-record-lag-max`, `sink-record-active-count`, `sink-record-read-rate`, `sink-record-send-rate`, put-batch latency, retries, and DLQ. A `RUNNING` connector does not prove records are writing cleanly to the target system.

## 17. Cardinality, Retention, and Monitoring Cost

Monitoring systems can also become overloaded if metrics are poorly designed.

### 17.1. Bounding Cardinality

Never use continuously varying values as labels:

- Order ID.
- Customer ID.
- User ID.
- Trace ID.
- Request ID.
- Email.
- Raw exception messages.

Such labels explode time series counts, driving up Prometheus RAM, CPU, and disk usage.

Use bounded label sets like `service`, `flow`, `stage`, `topic`, `consumer_group`, `result`, and normalized `error_type`.

### 17.2. Choosing Appropriate Recording Levels

- Kafka brokers: scrape only MBeans actively used in dashboards/alerts.
- Kafka clients: collect producer/consumer metrics for critical workloads.
- Kafka Streams: use `info` as baseline; enable `debug`/`trace` selectively during deep diagnosis.
- Kafka Connect: keep metrics on key connectors/tasks while watching total task counts.
- JVM/OS: pick scrape intervals balancing visibility and node count.

### 17.3. Retention

Choose retention to match purpose:

- 7–15 days for short-term debugging at lower cost.
- 30–90 days for standard operational trends.
- Longer for SLOs, capacity planning, or audit requirements if storage permits.

These ranges are guidelines, not mandatory rules. Use remote storage or downsampling to retain long-term trends without storing high-resolution series indefinitely.

## 18. Dashboard-Driven Runbook

When an alert fires, investigate from impact toward root cause.

### Step 1: Confirm Business Impact

- Has completion rate dropped?
- Is E2E p99 breaching SLO?
- Are events aging past deadlines?
- Are DLQ entries or duplicates rising?

### Step 2: Identify the Bottlenecked Stage

Compare input/output throughput at each stage. Find the first stage where output persistently lags input.

### Step 3: Check Consumer Groups

- Member count.
- Assigned partitions.
- Total and max lag.
- Lag trend.
- Oldest event age.
- Rebalance count.
- Commit latency.
- Consumer processing rate.

### Step 4: Check the Cluster

- Broker up status.
- Offline partitions.
- URP and under-min-ISR.
- Leader elections.
- Request latency and queue sizes.
- KRaft quorum state.
- Disk, CPU, network, and GC.

### Step 5: Check Applications

- Streams state/threads/tasks.
- Connect task status.
- Producer retries/errors.
- Processing errors.
- Database latency and connection pools.
- External API errors.

### Step 6: Open Traces/Logs

Use trace IDs or correlation IDs from the business flow to trace events across services. Use topic/partition/offset to match records against Kafka and consumer logs.

### Step 7: Recover and Verify

After remediation, confirm:

- Alerts resolved.
- Lag shrinking.
- Oldest event age dropping.
- Completion throughput restored.
- E2E p99 back within SLO.
- No abnormal DLQ/duplicate activity.
- No remaining degraded brokers/replicas.

## 19. Lab: Building Two Dashboards for the Order Flow

Goal: collect Kafka metrics and business metrics, then create two dashboards supporting drill-down from business flow to cluster.

### Step 1: Prepare a Kafka Cluster

Use a lab cluster with at least 3 brokers to exercise replication and KRaft controller metrics. Create topics:

- `orders`
- `enriched-orders`
- `payment-completed`
- `orders-dlq`

Choose partition counts and replication factors suited to the lab cluster.

### Step 2: Enable JMX Exporter

Install the JMX Exporter Java agent on broker JVMs. Create an exporter YAML mapping only needed MBeans such as `ReplicaManager`, `KafkaController`, `BrokerTopicMetrics`, and `RequestMetrics`.

Verify `/metrics` returns valid metrics without exposing private data.

### Step 3: Collect Host Metrics

Install Node exporter on broker hosts. Collect CPU, memory, disk free, disk latency, and network.

### Step 4: Configure Prometheus

Configure scrape jobs for brokers, Connect, business services, and Node exporter. Verify all targets show `UP`.

### Step 5: Instrument the Business Flow

Add Micrometer counters and timers to `orders-api`, `order-streams`, and `billing-service`. Record accepted, completed, failed, retried, DLQ, and E2E latency.

### Step 6: Collect Consumer Group Lag

Install or configure an exporter reading committed offsets and log-end offsets. Export metrics by cluster, consumer group, topic, and partition.

Cross-check exporter metrics against `kafka-consumer-groups.sh --describe` in the lab.

### Step 7: Build the Cluster Overview Dashboard

Add panels for broker up, controller, offline partitions, URP, under-min-ISR, request latency, ISR, disk, and KRaft quorum.

### Step 8: Build the Orders Flow Dashboard

Add accepted/completed throughput, E2E p99, error ratio, DLQ, consumer lag, oldest event age, and time to drain.

### Step 9: Create Alerts

Create alerts for broker down, offline partitions, under-min-ISR, sustained high lag, E2E latency breaching SLO, and rising DLQ.

### Step 10: Inject Fault Scenarios

Test one by one:

- Stop a consumer.
- Slow down processing inside `billing-service`.
- Trigger database timeouts.
- Stop a lab broker.
- Push producer traffic past consumer capacity.
- Send a malformed-serialization record into the input topic.

Observe which panels detect issues earliest and which panels isolate root causes.

### Step 11: Drill Down

Pivot from the business flow alert to topic/group, then to broker/partition, and finally to matching traces/logs.

### Step 12: Record Results

Document:

- Time to detect.
- Time to isolate the failing stage.
- Which metrics revealed the cause.
- False-positive alerts.
- Thresholds needing tuning.
- Whether SLIs/SLOs accurately captured business impact.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Monitoring only CPU/RAM | Blind to whether Kafka or business flows work properly | Add replication, request, lag, and business metrics |
| Checking only broker up | Brokers are alive while consumers stall | Track group lag and completion |
| Using `records-lag-max` as group committed lag | Can understate uncommitted backlogs | Use an exporter comparing committed offsets against log end |
| Viewing only total lag | One stalled partition stays hidden | Inspect max lag and per-partition lag |
| Viewing only message lag | Unknown how long events waited | Add oldest event age and E2E latency |
| Treating Produce success as business completion | Events entered Kafka without completing business logic | Instrument metrics at business commit points |
| Using only average latency | Hides tail latency | Use histograms and p95/p99 |
| Checking only connector `RUNNING` | Tasks can be `FAILED` or sink writes stalled | Track task statuses and sink metrics |
| Checking only Streams `RUNNING` | Threads/tasks can fail or drop records | Track failed threads, dropped records, and task metrics |
| Enabling all debug/trace metrics | Inflated cardinality and monitoring costs | Choose recording levels selectively |
| Using order ID as a label | Spawns millions of time series | Put IDs into logs/traces |
| Alerting on every spike | High false positives and alert fatigue | Use sustained durations, SLOs, and correlated signals |
| Ignoring scrape health | Dashboards show stale or missing data | Monitor Prometheus `up` and scrape errors |
| Exposing unsecured remote JMX | Exposes sensitive data and JVM control | Restrict networks and enforce authentication |

## 21. Production Checklist

- [ ] Separate cluster dashboard and business flow dashboard.
- [ ] Define SLIs/SLOs for business completion and E2E latency.
- [ ] Collect Kafka broker/client metrics via JMX.
- [ ] Use JMX Exporter or an appropriate metrics reporter.
- [ ] Restrict JMX/exporter endpoints to internal networks.
- [ ] Collect node/JVM metrics.
- [ ] Collect KRaft quorum/controller metrics.
- [ ] Monitor URP, under-min-ISR, offline partitions, and unclean elections.
- [ ] Monitor request rates/errors/latencies/queues.
- [ ] Monitor disk free, disk latency, CPU, memory, and GC.
- [ ] Monitor producer retries/errors/buffers/throttling.
- [ ] Monitor consumer rates, rebalances, commit latencies, and poll intervals.
- [ ] Deploy an exporter computing committed-offset consumer group lag.
- [ ] Monitor max per-partition lag and oldest event age.
- [ ] Monitor Kafka Connect connector/task status and DLQ.
- [ ] Monitor Kafka Streams state/threads/tasks/drops/latency.
- [ ] Instrument business accepted/completed/failed/retry/DLQ counts.
- [ ] Measure E2E latency with histograms.
- [ ] Propagate trace context via Kafka headers.
- [ ] Keep high-cardinality IDs out of metric labels.
- [ ] Attach alert severity, owner, dashboard link, and runbook.
- [ ] Test alerts with realistic fault scenarios in lab/staging.
- [ ] Periodically review retention, scrape intervals, and cardinality.
- [ ] Monitor Prometheus target health to catch missing metrics.
- [ ] Link dashboards for drill-down from business flows to topics/groups/brokers/traces.

## 22. References

- [Apache Kafka 4.4 – Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 – Broker Metrics](https://kafka.apache.org/44/operations/monitoring/#broker-metrics)
- [Apache Kafka 4.4 – KRaft Monitoring Metrics](https://kafka.apache.org/44/operations/monitoring/#kraft-monitoring-metrics)
- [Apache Kafka 4.4 – Producer and Consumer Metrics](https://kafka.apache.org/44/operations/monitoring/#producer-monitoring)
- [Apache Kafka 4.4 – Kafka Streams Metrics](https://kafka.apache.org/44/operations/monitoring/#streams-monitoring)
- [Prometheus JMX Exporter – Java Agent](https://prometheus.github.io/jmx_exporter/deployment/java-agent/)
- [Prometheus JMX Exporter – Configuration](https://prometheus.github.io/jmx_exporter/reference/configuration/)
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana – Dashboards](https://grafana.com/docs/grafana/latest/dashboards/)

Cluster dashboards tell you whether Kafka is healthy and has capacity. Business flow dashboards tell you whether events reach final outcomes accurately and on time. Combining broker, KRaft, producer, consumer, Connect, Streams, and business metrics enables operations teams to spot incidents by real impact, pinpoint bottlenecked stages, and drill down to the offending broker, partition, task, or trace.
