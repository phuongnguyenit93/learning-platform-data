# Costs of Small Topics, Excessive Partitions, and High Connection Counts

In the **KAFKA** module, learners build event streaming systems with Apache Kafka; understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson analyzes the operational costs incurred when systems create many small topics, over-partition topics, or open excessive client connections. The goal is to distinguish which overheads grow with topics, which grow with partitions, and which grow with connections—then estimate capacity and reduce waste while preserving ordering, isolation, durability, and availability.

Kafka does not store payloads alone. Every topic and partition requires metadata, replication state, log segments, indexes, file descriptors, leader/ISR tracking, and administrative operations. Every client connection consumes sockets, network buffers, TLS/SASL processing, and request handling. Even a low-volume workload can place significant pressure on a cluster if topic, partition, consumer group, or connection counts grow unchecked.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish overhead driven by topics, partitions, replicas, consumer groups, and connections.
- Explain why many small topics still incur administrative and metadata overhead.
- Describe log segment, index, file handle, leader, ISR, and recovery costs as partitions scale.
- Analyze socket, TLS handshake, authentication, buffer, and request queue costs as connections scale.
- Distinguish client process counts from actual per-broker socket counts.
- Estimate replica counts, disk capacity, replication traffic, and connection load.
- Determine when dedicated topics are justified versus shared topics.
- Choose partition counts from throughput, ordering, and consumer parallelism.
- Identify idle consumer instances and consumer groups generating extra fetch traffic.
- Reuse Kafka clients properly in Java/Spring.
- Measure key metrics before making configuration changes.
- Plan controlled reductions of topics, partitions, and connections.
- Verify the impact of changes on latency, throughput, durability, and operational cost.

## 2. Three Sources of Overhead to Separate

When capacity planning, do not lump every cost under "high Kafka load." Separate costs into three groups:

| Target | Primary overhead | Scales with |
|---|---|---|
| Topic | Metadata, configs, ACLs, naming/ownership, dashboards, and administrative actions | Topic count |
| Partition/replica | Logs/indexes/segments, file handles, leader/ISR, replication, recovery, rebalances, and metadata | Partition count and replication factor |
| Connection | Sockets, file descriptors, network buffers, TLS/SASL, request queues, heartbeats, and idle state | Concurrent connections and connection creation rate |

In addition, consumer groups, Kafka Streams applications, Connect tasks, and monitoring series introduce their own overhead. A partition read by multiple independent consumer groups generates extra fetch traffic; a topic with many partitions generates many replicas; a client connecting to multiple brokers opens multiple sockets.

~~~mermaid
flowchart TD
    A[Kafka workload] --> B[Topic overhead]
    A --> C[Partition and replica overhead]
    A --> D[Connection overhead]
    B --> E[Metadata, config, ACL, operations]
    C --> F[Logs, indexes, leaders, ISR, recovery]
    D --> G[Sockets, buffers, TLS, requests]
    E --> H[Broker and controller capacity]
    F --> H
    G --> H
    H --> I[CPU, RAM, disk, network, operations]
~~~

Crucially, these quantities are related but not interchangeable. Reducing topics does not necessarily reduce partitions if total partitions stay the same. Reducing connections does not reduce replica bytes. Reducing partitions lowers metadata and file overhead, but also reduces parallelism.

## 3. Costs of Many Small Topics

A topic is the unit of naming, configuration, and stream governance. A topic might carry only a few records per day yet still require management in cluster metadata.

### 3.1. Metadata and Configuration

Each topic carries metadata including:

- Topic name and topic ID.
- Partition count.
- Replica assignments per partition.
- Topic-level configuration.
- Partition leader and ISR state.
- Associated ACLs or policies.
- Information retrieved by clients via metadata requests.

Many topics increase the number of resources controllers must manage and clients must discover. Creating/deleting topics, updating configs, auditing ACLs, and monitoring also grow more complex.

Small topics do not have zero cost. Even without incoming records, a topic still exists in metadata and holds partition replicas, log directories, and metric series.

### 3.2. Small Topics and Minimum Partitions

Every topic must have at least one partition. Consequently, creating 5,000 topics with one partition each and RF=3 yields 5,000 logical partitions and 15,000 replica placements.

An alternative design with 500 topics, 10 partitions each, and RF=3 also yields 5,000 logical partitions and 15,000 replica placements. Both designs have the same replica count, yet the 5,000-topic design creates far more topic metadata, config objects, ACL targets, and administrative tasks.

| Design | Topics | Partitions/topic | Total partitions | RF | Replica placements |
|---|---:|---:|---:|---:|---:|
| A: very many small topics | 5,000 | 1 | 5,000 | 3 | 15,000 |
| B: fewer topics | 500 | 10 | 5,000 | 3 | 15,000 |

This is an overhead comparison, not a recommendation to merge all topics into one. Two streams should share a topic only if retention, cleanup policy, schema, security, ownership, and lifecycle are compatible.

### 3.3. Operational Cost of Topics

Many small topics increase operational workload across:

- Provisioning, naming conventions, and ownership tracking.
- ACL and service account mappings.
- Retention, cleanup policies, and quotas.
- Dashboards, alerts, and log searches.
- Backups, migrations, and decommissioning.
- Topic creation/deletion auditing.
- Consumer subscriptions and schema compatibility.
- Procedures for handling orphaned topics with no owner.

A system auto-creating thousands of topics per tenant or per request can make lifecycle control unmanageable. Unused topics still occupy metadata and may retain replicas/log files until explicitly deleted by policy.

### 3.4. When Are Separate Topics Justified?

Separate topics are worthwhile when one or more of these apply:

- Significantly different retention or cleanup policies.
- Security boundaries and ACLs must be isolated.
- Schemas/event contracts have independent lifecycles.
- Different consumer ownership and quotas.
- Need to delete or archive data for an independent domain.
- Throughput or priority needs isolation.

If tenants share schemas, retention, security, and lifecycle, a shared topic keyed with a tenant identifier can reduce topic count. However, you must evaluate partitioning, noisy neighbors, data isolation, and application-level access controls.

Do not merge topics with differing security or retention requirements solely to lower topic count.

## 4. Costs of Many Partitions

Partitions are the unit of parallelism and log storage. As partition count grows, Kafka gains load-distribution flexibility, but each partition also adds fixed state and operational work.

### 4.1. Replica Count Grows with Partitions

With P partitions and replication factor RF:

\[
R_{total} = P \times RF
\]

With B brokers in the cluster, average replicas per broker is roughly:

\[
R_{broker,avg} = \frac{P \times RF}{B}
\]

Example:

- 2,400 partitions.
- RF=3.
- 12 brokers.

Total replica placements are 7,200, averaging about 600 replicas per broker. Actual placement can skew due to partition sizes, rack awareness, leader placement, and assignment.

Doubling partition count while keeping RF and broker count fixed doubles total replica placements. That doubles metadata, log/index state, replication overhead, and objects requiring recovery.

### 4.2. Log Segments and Indexes

Each partition has its own log directory on each broker holding a replica. Logs are split into segments; segments include indexes for offset and timestamp lookups.

File count is not simply equal to partition count because it also depends on `segment.bytes`, retention, compaction, active segments, and how Kafka opens files. Still, more partitions generally increase:

- Number of log directories.
- Number of active segments.
- Offset/time index files.
- File descriptors and file metadata.
- Segment rolling and deletion work.
- Filesystem inode consumption.
- Log cleaner work for compacted topics.

Files and indexes must be accounted for in filesystem capacity. Do not measure payload bytes alone.

### 4.3. RAM, Page Cache, and Heap

Partition metadata and replication state consume memory. Kafka also relies heavily on OS page cache to serve log reads; therefore, do not treat all free RAM as JVM heap.

As partitions increase:

- Brokers hold more metadata and replica state.
- Controllers manage more partition/replica metadata.
- Replica fetchers and request processing handle more work.
- More log/index files increase filesystem activity.
- Page cache fragments across more log segments.
- Heap pressure or GC can climb if metadata/state is large relative to heap size.

There is no fixed byte-per-partition number valid across all versions, workloads, and configs. Measure heap, page cache, GC, partition counts, and controller metadata on an actual cluster.

### 4.4. Leaders, ISRs, and Recovery

Each partition has a leader and an ISR set. More partitions increase the number of leader/follower relationships brokers must track.

During broker restarts or failures:

- Partition leaders may require election.
- Follower replicas must catch up.
- Controllers process metadata updates.
- Clients receive metadata updates and may retry.
- Partitions may temporarily become under-replicated.
- Reassignment or recovery must process more replicas.

Excessive partition counts can lengthen recovery times and place heavy pressure on controllers, brokers, and clients during incidents.

### 4.5. Consumer Groups and Rebalances

Consumer groups distribute partitions across consumer members. Within a group, a partition is assigned to at most one consumer member at a time.

If a group has 24 partitions and 40 consumer instances, at most 24 instances receive partitions; the rest process zero partitions yet still hold group membership, send heartbeats, and maintain connections.

More partitions also complicate assignment and rebalancing. When group membership changes, the group coordinator and consumers must compute and exchange larger assignments.

### 4.6. Producer Batching and Compression

Producers accumulate records into batches per topic-partition. With too many low-traffic partitions, records scatter across many small batches.

Consequences can include:

- Smaller batches and poorer compression ratios.
- More frequent small requests.
- Buffer memory fragmented across partitions.
- Extra metadata and callback overhead.
- Lower throughput even at constant total byte rate.

Adding partitions does not scale throughput linearly. Partition counts must match needed parallelism without fragmenting volume and batching.

## 5. Costs of Many Connections

A single Kafka client process does not necessarily open only one TCP connection. Producers and consumers may open connections to multiple brokers depending on partition leaders, fetch assignments, metadata queries, and administrative operations.

Conversely, do not assume every client always connects to every broker. Actual socket counts depend on partition placement, client activity, connection idle timeouts, and client version.

### 5.1. Resources Per Connection

Each connection can consume:

- TCP socket and file descriptor.
- Kernel socket buffers.
- Kafka network connection state.
- Network processor cycles.
- TLS session state and encryption/decryption CPU if TLS is enabled.
- SASL authentication state and handshake work on connect.
- Request/response buffers during active traffic.
- Heartbeat or metadata traffic depending on client type.
- Monitoring state and connection metrics.

An idle connection still holds a socket and state. Connections created and torn down repeatedly cause TLS handshake, authentication, and CPU churn.

### 5.2. Client Count Does Not Equal Connection Count

Per-broker connection estimates should use real measurements:

\[
C_b = \sum_{i=1}^{N} c_{i,b}
\]

Where:

- \(N\) is the number of client instances.
- \(c_{i,b}\) is the number of connections client i holds open to broker b.
- \(C_b\) is total connections on broker b.

Do not treat `N clients × B brokers` as a universal truth. That is at best a rough upper bound when every client actually connects to every broker.

Illustrative example: if 400 client instances average 3 connections to a specific broker, that broker holds about 1,200 sockets from this client group. Other brokers may hold different counts depending on leader placement and fetch patterns.

### 5.3. Connection Churn

Connection churn is the rate at which connections are opened and closed. It differs from concurrent active connections.

Two systems both holding 1,000 open sockets—one opening/closing a few connections per minute, the other thousands per minute—have vastly different TLS/SASL and CPU costs.

Common causes:

- Creating a new `KafkaProducer`/`KafkaConsumer` per request.
- Overly aggressive container autoscaling.
- Health checks repeatedly instantiating clients.
- Client restart loops from authentication or DNS errors.
- Connection idle timeouts set too low.
- Network proxies/load balancers prematurely closing sockets.
- Frequent consumer group rebalances or continuous app deployments.

### 5.4. TLS and SASL

TLS and SASL add CPU and handshake costs, yet security must not be disabled to cut connection costs. The proper fix is reducing client churn, reusing clients, tuning connection lifecycles, and monitoring handshake failures.

Connection pooling or client reuse must respect API thread safety. `KafkaProducer` is thread-safe and typically long-lived; `KafkaConsumer` is not thread-safe and must be owned by a single thread per its contract.

## 6. Consumer Groups Increase Fetch Traffic

A consumer group is an independent reading unit. If multiple groups subscribe to the same topic, each group reads the data at its own offset.

For example, an `orders` topic has 10 MiB/s ingress and 8 independent consumer groups reading the entire topic. Brokers may need to serve far higher fetch egress than for a single group, approaching the combined demand of 8 groups before accounting for page cache, compression, filtering, and actual traffic patterns.

This cost differs from partition count:

- Adding partitions increases replicas and metadata.
- Adding consumer groups can increase fetch traffic and group state.
- Adding consumer instances within one group can raise connection/member counts without increasing parallelism beyond partition count.

Before creating a new group, verify whether it is truly an independent consumer or simply additional instances meant to scale inside an existing group.

## 7. Basic Capacity Formulas

Formulas provide an initial model. Final sizing must rely on benchmarks with production-like payloads, compression, RF, retention, consumer groups, and networking.

### 7.1. Partitions by Throughput

Let:

- \(T\): target topic throughput, in MiB/s.
- \(t_p\): benchmarked safe throughput per partition, in MiB/s.
- \(P_t\): throughput-based partition count.

\[
P_t = \left\lceil \frac{T}{t_p} \right\rceil
\]

If one partition sustains 4 MiB/s with headroom in benchmarks and the topic needs 20 MiB/s, the throughput model requires at least 5 partitions. That 4 MiB/s figure must come from benchmarking the real workload, not a generic Kafka constant.

### 7.2. Partitions by Parallelism

If up to Q consumers should process concurrently in one group:

\[
P_q \ge Q
\]

This condition only helps if each partition has enough work and key distribution avoids heavy skew. With 20 consumers and only 8 partitions, at most 8 consumers hold assignments in the group at once.

### 7.3. Choosing Final Partition Count

Initial estimate:

\[
P = \max(P_t, P_q)
\]

Then verify key ordering, partition skew, storage per partition, broker capacity, controller overhead, and recovery time. Never pick partition count using one formula alone.

### 7.4. Estimating Storage

Suppose:

- \(I_u\): uncompressed ingress bytes/s.
- \(D\): retention duration in seconds.
- \(K\): compression ratio, defined as uncompressed bytes divided by compressed bytes.
- \(RF\): replication factor.

Approximate replica data capacity:

\[
S_{replica} \approx \frac{I_u \times D}{K} \times RF
\]

Example:

- Uncompressed ingress: 8 MiB/s.
- Retention: 3 days = 259,200 seconds.
- Measured compression ratio: 2.5.
- RF=3.

Uncompressed data over retention:

\[
8 \times 259,200 = 2,073,600\ MiB
\]

Compressed capacity for one replica:

\[
2,073,600 / 2.5 = 829,440\ MiB
\]

Total replica capacity:

\[
829,440 \times 3 = 2,488,320\ MiB
\]

Equivalent to roughly 2,430 GiB before indexes, segments, filesystem overhead, and headroom. With 25% operational headroom, this simple model calls for about 3,038 GiB provisioned; still add or verify log/index overhead and per-broker distribution.

If ingress rate was already measured after compression, do not divide by K again. Match units and measurement points consistently to avoid double-applying compression.

This estimates average volume and does not reflect segment deletion timing. Time-based retention deletes segments once eligible, so actual disk usage can exceed the smooth curve temporarily. For compacted topics, size depends on live keys, key update rate, tombstones, and cleaner speed; do not apply append-only retention formulas directly without adjusting the model.

### 7.5. Estimating Replication Traffic

With leaders receiving data and follower replicas fetching from leaders, inter-broker replication traffic roughly scales with `RF - 1`, though actual traffic depends on leader placement, racks, compression, batching, fetch protocol, and traffic locality.

A rough model:

\[
N_{replication} \approx I_c \times (RF - 1)
\]

Where \(I_c\) is compressed ingress bytes/s received by leaders. This estimates total bytes followers must receive, not exact per-NIC or per-rack traffic. Measure network ingress/egress per broker.

### 7.6. Estimating Replicas Per Broker

\[
R_{broker,avg} = \frac{P \times RF}{B}
\]

Use the average as a scale check, then inspect actual distribution by partition size, leader bytes, racks, and broker roles.

## 8. Combined Sizing Example: Topics, Partitions, and Connections

Suppose an event system has:

- 600 domains/tenants.
- Each domain emits roughly 10 KiB/s.
- Total ingress roughly 6,000 KiB/s, about 5.86 MiB/s.
- 7-day retention.
- RF=3.
- 12 brokers.
- 8 consumer groups reading the same data.
- Initially, each tenant has one topic with one partition.

The initial design has:

- 600 topics.
- 600 logical partitions.
- 1,800 replica placements.
- Average 150 replica placements per broker if evenly distributed.

If consolidated to 60 domain topics with 10 partitions each:

- 60 topics.
- 600 logical partitions.
- 1,800 replica placements.
- Topic metadata drops, while partition overhead remains nearly identical.

If reduced further to 60 topics × 4 partitions:

- 240 logical partitions.
- 720 replica placements.
- Fewer replicas, though benchmarks must verify throughput and consumer parallelism remain adequate.

However, 8 independent consumer groups still read the same data. Reducing partitions does not reduce how many times groups fetch data. Evaluate whether consumer workloads can be consolidated or served via an appropriate downstream fan-out.

Connections must also be measured separately. If 300 consumer instances average 4 sockets to a given broker, that broker holds roughly 1,200 connections from that group. Other brokers may vary. Do not infer socket count from process count or partition count alone.

## 9. Topic Design to Avoid Proliferation

### 9.1. Organize Topics by Domain or Event Stream

One topic can carry multiple events from the same domain when they share:

- Compatible security classification.
- Compatible retention and cleanup policy.
- Managed schema evolution.
- Clear consumer ownership.
- Shared partitioning strategy.
- Compatible lifecycle and operational SLAs.

For example, you can use an `orders-events` topic carrying `eventType` in an envelope or header instead of creating a separate topic per event type when no separate policy is needed.

### 9.2. When Not to Consolidate

Do not consolidate if:

- A tenant requires a distinct contractual retention period.
- A dataset requires strict isolated access permissions.
- Separate deletion or archival policies apply.
- One event stream has massive throughput needing isolation.
- Consumer contracts or schema lifecycles differ substantially.
- Topics need independent quotas or priorities.

### 9.3. Topic Per Tenant

Topic-per-tenant fits when strong isolation, custom retention, or independent lifecycles are required. However, thousands of tenants multiply topic metadata, ACLs, dashboards, provisioning, and operational work.

If adopting topic-per-tenant:

- Automate creation, deletion, and ownership tracking.
- Enforce quotas and caps on topic counts.
- Run lifecycle cleanup for inactive tenants.
- Enforce naming conventions.
- Monitor topics lacking producers/consumers.
- Track `partitions × RF` cluster-wide, not just topic count.

## 10. Designing Practical Partition Counts

### 10.1. Do Not Mechanically Allocate One Partition Per Tenant

If 1,000 tenants each generate tiny traffic, creating a partition per tenant introduces high overhead. A shared topic can use `tenantId` as part of the key for distribution if ordering and isolation requirements permit.

### 10.2. Ordering and Key Distribution

Kafka only guarantees order within a single partition. Pick keys matching the entity requiring ordering, such as `orderId` or `accountId`.

If one key is very hot, one partition absorbs most traffic regardless of high total partitions. Increasing partition count will not fix a hot key if all records still share that key.

### 10.3. Consumer Parallelism

Partition count caps maximum parallelism for a consumer group. However, consumer count does not always need to match partition count.

A sensible rollout starts with just enough consumers to handle throughput, scaling out based on lag and processing capacity. Do not leave dozens of idle consumers running "just in case" if group membership and connection costs are significant.

### 10.4. Partitions Cannot Be Decreased Directly

Kafka does not support reducing the partition count of an existing topic via normal operations. If over-partitioned, the usual path is creating a new topic with the target partition count, migrating data/producers/consumers via a cutover plan, and handling offset migration.

Cutovers must address ordering, duplicates, consumer offsets, retention, and replayability. Do not delete the old topic immediately after producers switch; retain it during an observation window and per data policy.

## 11. Reducing Connections Through Client Management

### 11.1. Reuse Producers

`KafkaProducer` is thread-safe. Create one long-lived producer per application or use Spring Kafka's producer factory. Never instantiate a new producer per HTTP request or per event.

Spring configuration example:

~~~java
import org.springframework.boot.autoconfigure.kafka.KafkaProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.DefaultKafkaProducerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.core.ProducerFactory;

@Configuration
public class KafkaProducerConfiguration {

    @Bean
    public ProducerFactory<String, String> producerFactory(
            KafkaProperties kafkaProperties) {
        return new DefaultKafkaProducerFactory<>(
            kafkaProperties.buildProducerProperties()
        );
    }

    @Bean
    public KafkaTemplate<String, String> kafkaTemplate(
            ProducerFactory<String, String> producerFactory) {
        return new KafkaTemplate<>(producerFactory);
    }
}
~~~

This is a skeleton example; security, serializers, transactions, and API versions must match your application's Spring Boot version.

### 11.2. Manage Consumers Properly

`KafkaConsumer` is not thread-safe. Do not share one consumer casually across threads. Dedicate one thread per consumer poll loop or use Spring Kafka's listener containers to manage lifecycles.

Avoid running more consumer instances than needed. When consumer instances outnumber partitions in a group, excess instances add no processing capacity while still generating group membership and connection overhead.

### 11.3. Spring Kafka Concurrency

Listener container concurrency spawns corresponding consumer instances as configured. Size concurrency from partition counts, processing time, downstream capacity, and lag. Do not set concurrency above partition count without a specific reason.

### 11.4. Kafka Streams and Connect

Kafka Streams threads/tasks and Connect tasks are also client workloads. Raising thread/task counts can increase connections, fetch requests, produce requests, and internal topic traffic.

Include them in your client inventory rather than counting only business producer/consumer services.

### 11.5. Connection Idle Timeouts

Brokers and clients provide settings to manage idle connections. Tuning timeouts can reclaim inactive sockets, though setting timeouts too low increases connection churn and TLS handshakes.

Only tune after measuring:
- Idle connection counts.
- Connection creation/close rates.
- Authentication/handshake CPU.
- Network proxy idle timeouts.
- Client reconnect behavior.

Do not use aggressive timeouts to mask spawning too many client processes.

## 12. Metrics to Monitor

| Group | Metric or signal | Used to detect |
|---|---|---|
| Topic | Topic count, topic creation/deletion rate | Topic proliferation |
| Partition | Partition count, partition count per broker | Partition overhead and imbalance |
| Replica | Replica count, `UnderReplicatedPartitions` | Replication health |
| Leader | Leader count/bytes per broker | Leader skew |
| Storage | Log bytes, disk utilization, inodes, file descriptors | Disk/file overhead |
| JVM | Heap used, GC pauses, allocation rate | Metadata/state pressure |
| Controller | Metadata operation latency, quorum health | Control-plane pressure |
| Connection | Active connection count per broker/listener | Socket overhead |
| Connection churn | Connection creation/close rate | Client lifecycle issues |
| Network | Bytes in/out, packet drops, retransmissions | Network saturation |
| Request | Request queue time, handler idle percent | Request processing pressure |
| Consumer | Group count, member count, rebalance rate, lag | Group and consumer overhead |
| Producer | Batch size, compression rate, request rate | Small batches and request overhead |
| Monitoring | Metric series/cardinality, log ingestion rate | Observability cost |

Exact metric names depend on Kafka version, JMX exporter, and monitoring stack. Standardize dashboards around your actual exporter and distinguish broker-wide metrics from per-topic/per-client metrics.

### 12.1. Per-Broker Dashboard

Include a broker comparison view:

- Active connections.
- Connection creation rate.
- Bytes in/out.
- CPU and request handler idle.
- Network processor idle.
- Disk usage/latency.
- Partition/replica/leader counts.
- Under-replicated partitions.
- JVM heap and GC.
- Request p95/p99 latency.

### 12.2. Per-Topic Dashboard

Monitor:

- Topic count.
- Partition count.
- RF.
- Bytes in/out.
- Message rate.
- Consumer group count.
- Retention and cleanup policy.
- Partition size skew.
- Topics with zero traffic over extended periods.

Zero-traffic topics are not necessarily abandoned; they may carry seasonal streams or trigger only on rare business events. Confirm with owners before deleting.

## 13. Controlled Cost-Reduction Process

Never delete topics or cut concurrency based on a single metric snapshot. Follow a structured sequence:

1. Inventory topics, partitions, groups, clients, and owners.
2. Measure daily/weekly traffic and identify seasonal workloads.
3. Classify topics by retention, security, schema, and lifecycle.
4. Identify unused topics or candidates for consolidation.
5. Identify excess partitions relative to throughput and parallelism.
6. Measure connection counts and churn per broker.
7. Propose small, incremental changes with owners and rollback plans.
8. Test in staging or on a canary workload.
9. Monitor throughput, p95/p99 latency, lag, ISR, and error rates.
10. Roll out broadly only after meeting SLOs.
11. Update quotas, dashboards, alerts, and runbooks.

### 13.1. Consolidating Topics

When consolidating topics:

- Define an event envelope carrying `eventType` and schema version.
- Choose keys that preserve required ordering.
- Establish shared retention.
- Design ACLs and data isolation.
- Update consumer subscriptions.
- Plan migration and replay.
- Monitor for noisy tenants or hot keys.

### 13.2. Reducing Partitions via a New Topic

When an existing topic is over-partitioned:

1. Select the new partition count from benchmarks and parallelism needs.
2. Create the new topic with proper RF, retention, and security.
3. Choose a cutover strategy: dual-write, mirror/replay, or pause-and-switch.
4. Ensure `eventId`/idempotency if dual-writing.
5. Verify key/partition mappings and ordering.
6. Migrate consumer offsets or replay from a business checkpoint.
7. Compare outputs and lag.
8. Switch producers and consumers.
9. Retain the old topic for the rollback window.
10. Delete the old topic only after approval and retention review.

### 13.3. Reducing Connections

- Reuse `KafkaProducer`.
- Use singleton `KafkaTemplate`/`ProducerFactory` aligned with Spring lifecycle.
- Scale down idle consumer instances.
- Consolidate consumer groups only when semantics permit.
- Prevent health checks from repeatedly creating new Kafka clients.
- Stabilize autoscaling to avoid churn.
- Tune idle timeouts only after measuring.
- Apply appropriate quotas and network policies to control workloads.

## 14. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| One topic per request | Topic metadata grows endlessly | Use domain topics and event IDs |
| One topic per event type despite identical policies | Too many administrative resources | Consider event envelopes and shared topics |
| One partition per small tenant | High partition/replica overhead | Share topics and partition by key where appropriate |
| Adding partitions to fix a hot key | Hot key still routes to one partition | Fix key distribution or isolate hot entities |
| Creating a producer per request | Connection churn and handshakes | Reuse producers |
| Spawning a consumer per small task | Group/member/connection overhead | Use listener containers or long-lived workers |
| More consumer instances than partitions | Idle instances without extra parallelism | Size concurrency to partitions and throughput |
| Unnecessary redundant consumer groups | Higher fetch egress | Review downstream fan-out |
| Disabling TLS to save CPU | Loss of security | Optimize client reuse, hardware, and TLS config |
| Very long retention on unowned small topics | Prolonged disk and metadata lifecycle | Owner reviews and retention policies |
| Deleting topics immediately when traffic drops | Data loss or broken slow consumers | Verify owner, replay, and retention first |
| Picking partition counts by word of mouth | Mismatch with brokers/workload | Benchmark and verify recovery times |

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Controller metadata growing rapidly | Continuous topic/partition creation | Audit topic provisioning and partition counts |
| Broker heap/GC rising despite low traffic | Too many partitions/metadata or client state | Measure heap, GC, and partition/replica counts |
| High disk inodes or file descriptors | Many log/index/segments or connections | Break down by log directory and process |
| Many idle sockets on brokers | Excessive clients or mismatched idle lifecycles | Inventory clients and measure connections per broker |
| High connection churn | Clients constantly recreated or timeouts too short | Reuse clients and inspect reconnect reasons |
| Elevated TLS CPU | Frequent handshakes or high encrypted traffic | Reduce churn, check session reuse, verify CPU headroom |
| Growing request queues | Connection/request bursts or broker saturation | Inspect network processor and request handler metrics |
| Small producer batches | Many low-traffic partitions | Review batch size, linger, and partition design |
| Lower compression ratio | Fragmented batches or incompressible payloads | Measure per topic/partition and codec |
| Frequent consumer group rebalances | Too many members or instance restarts | Stabilize lifecycles and check group protocol |
| High consumer lag despite many consumers | Fewer partitions than consumers or slow downstream | Inspect assignments and processing times |
| Single overloaded broker | Replica/leader/connection skew | Check partition placement and leader bytes |
| Zero-traffic topic still consuming resources | Metadata, replicas, and retention remain active | Verify owner and lifecycle |
| Topic consolidation causes noisy neighbors | Differing workloads sharing resources | Split again by SLA or apply quotas |

## 16. Production Checklist

Before creating a topic:

1. Is there an owner and clear business purpose?
2. Does the topic need separate retention, security, or lifecycle?
3. Can a shared topic be used while preserving isolation?
4. Is partition count grounded in throughput and parallelism benchmarks?
5. Do RF and min ISR match durability needs?
6. Are quotas and naming conventions in place?
7. Are topic provisioning and decommissioning automated?

Before increasing partitions:

8. Is the bottleneck actually partition throughput rather than clients/downstream?
9. Does key distribution have hot keys?
10. Does the consumer group actually need higher parallelism?
11. How much will replica count and recovery time grow?
12. Do brokers and controllers have headroom?
13. Have ordering and key remapping been evaluated?
14. Is there a migration plan if partitions ever need reduction?

Before adding clients/connections:

15. Are client instances reused properly?
16. Do consumer instances exceed partition counts?
17. Are there redundant independent groups doing duplicate work?
18. Have per-broker connection counts and churn been measured?
19. Are TLS/SASL handshakes causing CPU pressure?
20. Are timeouts triggering reconnect churn?
21. Do file descriptors and socket buffers have headroom?

After changes:

22. Do topic/partition/replica counts match targets?
23. Did connection counts and churn decrease?
24. Do throughput and p95/p99 meet SLOs?
25. Are consumer lag, ISR, and under-replicated partitions stable?
26. Do disk, heap, GC, network, and request queues retain headroom?
27. Have dashboards, quotas, owners, and runbooks been updated?

## 17. Practice Exercises

### Exercise 1: Compare Topic Proliferation

1. Design A has 1,000 topics, 1 partition each, RF=3.
2. Design B has 100 topics, 10 partitions each, RF=3.
3. Calculate total partitions and replica placements.
4. List overheads that differ aside from replica counts.
5. State conditions allowing streams to merge into a shared topic.
6. Propose naming, ACL, and retention policies.

### Exercise 2: Size Partitions from Benchmarks

1. Create a lab topic with multiple partitions.
2. Measure safe throughput on a single partition.
3. Set a target throughput.
4. Calculate partition count from throughput.
5. Set a target consumer parallelism.
6. Choose the final partition count.
7. Check hot keys and load distribution.

### Exercise 3: Estimate Storage and Replication

1. Measure uncompressed ingress bytes/s.
2. Measure actual compression ratio.
3. Choose retention duration and RF.
4. Calculate compressed replica storage.
5. Add headroom and index/segment allowances.
6. Distribute storage across brokers.
7. Compare against disk capacity and failure headroom.

### Exercise 4: Measure Connection Overhead

1. Run one long-lived producer and one long-lived consumer.
2. Record per-broker connection counts.
3. Spawn multiple client instances in the lab.
4. Observe sockets, file descriptors, TLS handshakes, and CPU.
5. Continuously recreate clients to simulate connection churn.
6. Compare against the client-reuse model.
7. Test the impact of idle timeouts.

### Exercise 5: Evaluate Consumer Groups

1. Create a topic with 12 partitions.
2. Run a consumer group with 6 members.
3. Scale up to 18 members.
4. Observe assignments, idle members, connections, and rebalances.
5. Add another independent group reading the same topic.
6. Measure broker egress and consumer lag.
7. Recommend suitable group/member counts.

### Exercise 6: Reduce Costs Through Migration

1. Pick a lab topic with excess partitions.
2. Design a new topic with fewer partitions.
3. Define a cutover and replay strategy.
4. Preserve `eventId` for deduplication.
5. Migrate producers/consumers in the lab.
6. Compare throughput, latency, and connections.
7. Delete the old topic after verifying data and offsets.

## 18. Self-Check Questions

1. How does topic overhead differ from partition overhead?
2. Why can a topic with zero traffic still consume resources?
3. Do 5,000 topics × 1 partition and 500 topics × 10 partitions have the same replica placements at RF=3?
4. How is total replica count calculated?
5. Why is log file count not simply equal to partition count?
6. How does adding partitions affect RAM, page cache, and controllers?
7. Why can many partitions lengthen recovery and rebalances?
8. Why can many low-traffic partitions shrink batches and hurt compression?
9. What happens when consumer instances exceed partition counts?
10. How can new consumer groups increase broker egress?
11. Does client count equal connection count?
12. Why should you not assume every client connects to every broker?
13. How does connection churn differ from active connection count?
14. Why should you never instantiate a `KafkaProducer` per request?
15. How do `KafkaProducer` and `KafkaConsumer` differ in thread safety?
16. What benchmark data does the throughput-based partition formula require?
17. When estimating storage, why must you clarify whether ingress rate is pre- or post-compression?
18. How does replication traffic scale with RF?
19. When should you use separate topics per tenant?
20. Why cannot Kafka decrease partition counts directly via standard operations?
21. Which metrics expose topic, partition, and connection overhead?
22. Why should TLS not be disabled to cut connection costs?
23. When should consumer groups be consolidated?
24. What steps are required before deleting an inactive topic?

## Conclusion

Topics, partitions, and connections generate three distinct forms of overhead. Many topics increase metadata, configurations, ACLs, and administrative work. Many partitions increase replica placements, logs/indexes, file descriptors, leader/ISR state, recovery, and rebalance overhead. Many connections increase sockets, buffers, TLS/SASL processing, request handling, and connection churn. Independent consumer groups can also multiply fetch traffic from the same topic.

Capacity planning must combine throughput benchmarks, consumer parallelism, RF, retention, compression, broker counts, rack placement, and connection measurements. No single topic/partition/connection threshold fits every cluster. Measure on real workloads, use formulas for initial estimates, and validate with metrics and failure/recovery testing.

Reduce waste by organizing topics around domains and policies, sizing partitions for throughput/ordering, reusing Kafka clients, eliminating idle consumer instances, and enforcing clear lifecycles. Every change needs a migration plan, rollback plan, and SLO checks to save resources without sacrificing durability or isolation.

## Key Terms

| Term | Meaning |
|---|---|
| Topic overhead | Metadata, config, ACL, and administrative cost scaling with topic count. |
| Partition overhead | Log/index, replica state, leader/ISR, and recovery cost scaling with partitions. |
| Connection overhead | Socket, file descriptor, buffer, TLS/SASL, and request processing cost. |
| Replica placement | Partition copies placed across brokers. |
| Consumer group | Group of consumers sharing partition assignments and an offset namespace. |
| Connection churn | Rate of opening and closing connections over a time interval. |
| Client reuse | Reusing long-lived clients instead of recreating them repeatedly. |
| Compression ratio | Ratio of uncompressed data to compressed data. |
| Headroom | Reserve capacity for growth, reassignment, and failure recovery. |
| Hot key | High-traffic key causing uneven load on a single partition. |
| Rack awareness | Distributing replicas across fault domains. |
| Rebalance | Process of redistributing partitions among consumer group members. |
| File descriptor | OS handle used to access sockets, files, and resources. |
| Page cache | OS cache used to accelerate log file reads. |
| Throughput benchmark | Measuring processing throughput under a defined workload and configuration. |
| Noisy neighbor | Shared-resource workload impacting other workloads. |
| Topic proliferation | Uncontrolled growth of topic count per tenant, request, or event type. |
| Retention | Duration or byte size Kafka keeps data before deleting per policy. |
| Consumer lag | Distance between the latest record position and the position processed/committed by consumers. |
