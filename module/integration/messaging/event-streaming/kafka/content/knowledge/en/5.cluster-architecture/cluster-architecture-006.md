# Group coordinator and internal topics

## Objectives

A Kafka consumer group allows multiple consumers to share reading a topic. To manage membership, distribute partitions, and store read positions, Kafka needs a broker to coordinate the group and several internal topics to store operational state. These components operate behind the consumer API, yet directly affect rebalances, offset commits, recovery capability, and application latency.

After this lesson, you can:

- Explain the role of the group coordinator and distinguish it from the group leader, partition leader, and transaction coordinator.
- Describe how Kafka maps `group.id` to a partition of `__consumer_offsets` and locates the coordinating broker.
- Explain the lifecycle of joining a group, heartbeats, rebalancing, offset commits, and offset fetches.
- Identify the data stored in `__consumer_offsets` and `__transaction_state`.
- Inspect consumer groups, committed offsets, lag, members, and group state using the Kafka CLI.
- Identify internal topics created by Kafka Streams and Kafka Connect, along with their configuration requirements.
- Diagnose coordinator errors, prolonged rebalances, expired offsets, and internal topic replication issues.

## 1. A consumer group needs a coordinator

A consumer group is a set of consumers sharing a `group.id` to read topics. Kafka distributes subscribed partitions among members of the group. Within the same group, a partition at any given time is assigned to at most one active consumer member. If there are more consumers than partitions, some consumers will not be assigned any partition.

For example, topic `orders` has six partitions and group `billing-service` has three consumers. Each consumer may receive two partitions. If one consumer stops, the group performs a rebalance so the remaining members take over the partitions of the departed member.

```mermaid
flowchart TB
    T[Topic orders]
    subgraph P[6 partitions]
        P0[orders-0]
        P1[orders-1]
        P2[orders-2]
        P3[orders-3]
        P4[orders-4]
        P5[orders-5]
    end
    subgraph G[Consumer group billing-service]
        C1[Consumer A]
        C2[Consumer B]
        C3[Consumer C]
    end
    T --> P
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
    P4 --> C3
    P5 --> C3
```

Consumers must coordinate to know who is participating, which partition is assigned to whom, and which offsets have been committed. Kafka assigns this coordination responsibility to a broker called the **group coordinator**. A coordinator manages a specific group; different groups can be coordinated by different brokers.

### Distinguishing four easily confused roles

| Role | Who is it? | Responsibility |
|---|---|---|
| Group coordinator | A broker selected for a `group.id` | Manages membership, heartbeats, rebalances, offset commits, and offset fetches of the group |
| Group leader (classic protocol) | A consumer member selected by the coordinator | Computes assignments and sends the result to the coordinator for distribution |
| Partition leader | A broker leading the replicas of a data partition | Receives read/write requests for that partition and coordinates replication |
| Transaction coordinator | A broker responsible for a `transactional.id` | Manages producer transaction state and commits/aborts transactions |

The group coordinator is a broker; the group leader in the classic consumer group protocol is a consumer process. These two roles are not the same component. With the classic protocol, the coordinator picks one member as the group leader so that member computes assignments. The new consumer protocol can use server-side assignors so assignment mechanics differ, yet the group still has a coordinator responsible for managing its lifecycle and state.

The group coordinator is also not necessarily the partition leader of topic `orders`. The coordinator is determined from the corresponding partition of the internal `__consumer_offsets` topic; the partition leader of `orders-0` is determined independently by the replica assignment of `orders`.

## 2. How does Kafka locate the group coordinator?

Kafka uses `group.id` to determine a partition in the internal `__consumer_offsets` topic. The broker currently acting as leader of that partition becomes the group coordinator for the corresponding group. Thus, multiple groups can share the same coordinator if their group IDs map to the same partition.

Overview process:

1. The consumer connects to any broker in `bootstrap.servers`.
2. The consumer sends a `FindCoordinator` request with `group.id`.
3. The broker looks up the corresponding partition of `__consumer_offsets` and identifies the leader broker of that partition.
4. The broker returns the coordinator's address to the consumer.
5. The consumer sends group management and offset commit/fetch requests to this coordinator.
6. If the coordinator changes due to a broker stopping or the partition changing leaders, the consumer detects a coordinator error, rediscovers the coordinator, and continues per protocol.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant B as Bootstrap broker
    participant G as Group coordinator
    participant O as __consumer_offsets
    C->>B: FindCoordinator(group.id)
    B->>O: Determine partition for group
    O-->>B: Leader of partition
    B-->>C: Coordinator address
    C->>G: JoinGroup / Heartbeat / OffsetCommit
    G->>O: Write group metadata and committed offset
    O-->>G: Replication / commit log
    G-->>C: Request result
```

The mapping is distributed across the number of partitions in `__consumer_offsets`; clients do not choose the coordinator broker themselves and should not hard-code its address. Bootstrapping through a broker is only the step to obtain cluster metadata and discover the coordinator. Afterward, the client sends group management requests to the returned broker.

If the coordinator broker stops, the cluster elects a new leader for the corresponding `__consumer_offsets` partition if eligible replicas remain. The consumer may temporarily receive errors such as `NOT_COORDINATOR` or `COORDINATOR_NOT_AVAILABLE`, then rediscover the coordinator. During the transition, joining the group and committing offsets may fail or retry; applications need an appropriate retry policy.

## 3. Lifecycle of a consumer group

### 3.1. Joining the group

When a consumer starts, it registers its subscription and sends a request to join the group. The coordinator checks members, protocol, subscriptions, and group state. When assignments need to change, the group enters a rebalance process.

With the classic protocol, the process typically includes:

1. `FindCoordinator`: locate the coordinating broker.
2. `JoinGroup`: consumer registers to join the group and declares subscription/assignor metadata.
3. Coordinator identifies members and selects the group leader.
4. Group leader calculates partition assignments per the negotiated assignor and sends the assignments.
5. `SyncGroup`: coordinator distributes assignments to members.
6. Consumers begin reading their assigned partitions.

Request names and exchange details can differ when using the new consumer group protocol, yet the goal remains establishing consistent membership and assignments.

### 3.2. Heartbeats and detecting departed members

Consumers send periodic heartbeats to the coordinator to confirm they are still active. If heartbeats fail to arrive within the configured interval or a consumer explicitly leaves the group, the coordinator can remove the member and initiate a rebalance. Failure detection time depends on timeout configurations, network conditions, and the protocol in use.

Do not set timeouts too low solely to detect failures quickly. Consumers processing records for a long time, experiencing JVM pauses, high CPU load, or flaky networks can delay heartbeats and cause continuous rebalances. Distinguish record processing time from consumer liveness heartbeats; Spring Kafka has its own listener/container mechanisms to coordinate polling and heartbeats.

### 3.3. Rebalance

Rebalancing is the process of redistributing partitions among members. It occurs when members join/leave the group, subscriptions change, partitions are added, or when the coordinator needs to recover the group after a failure.

| Rebalance style | Characteristics | Impact |
|---|---|---|
| Eager | Revokes current assignments before granting new assignments | Can cause the entire group to pause processing during the rebalance |
| Cooperative/incremental | Revokes only partitions that need to be transferred incrementally | Reduces the number of partitions that must stop processing, but requires assignor and client support |

During a rebalance, consumers may temporarily stop receiving records. If rebalances happen continuously, throughput drops and lag rises. Common causes include consumers frequently restarting/stopping, taking too long to process a batch, unsuitable timeouts, subscription changes, or unstable brokers/networks.

### 3.4. Committing and fetching offsets

After processing records, consumers commit offsets so Kafka knows where to resume reading when a consumer restarts or a partition is handed to another member. Offset commits are managed by the group coordinator and stored in `__consumer_offsets`.

A committed offset is normally the position of the next record to read. If a consumer successfully processes the record at offset `41`, it typically commits `42`. Therefore, when inspecting group status, `CURRENT-OFFSET` is the position to continue reading from, not the sequence number of the last processed record.

Consumers can commit automatically or explicitly:

- `enable.auto.commit=true`: the client commits offsets periodically per configuration. This approach is simple, but applications must account for the gap between record processing time and commit time.
- `enable.auto.commit=false`: the application explicitly commits after successful processing, usually more appropriate when clear control over acknowledgment timing is required.

If committing before processing finishes and the application stops, records may be skipped on re-read because the offset already advanced. If processing finishes but the commit fails to complete, records may be re-read after a restart/rebalance. This is why consumers often must support idempotency and coordinate data updates with offset commits when business guarantees are required.

## 4. Internal topic `__consumer_offsets`

`__consumer_offsets` is an internal Kafka topic used to store consumer group information and committed offsets. Kafka manages this topic automatically; applications must not create a substitute topic or write records directly into it.

Conceptually, the topic holds two important groups of data:

| Data | Typical contents | Purpose |
|---|---|---|
| Group metadata | Group ID, members, generation/protocol metadata, subscriptions, and related assignments | Recover group state and coordinate members |
| Offset commits | Group ID, topic, partition, committed offset, metadata, and commit timestamp | Recover consumer read positions |

Kafka partitions data by group so operations for a given group are coordinated consistently via a single partition and a single coordinator. This is the basis for locating the coordinator from `group.id`.

### 4.1. Log compaction and retention

`__consumer_offsets` uses log compaction to retain the latest state per key instead of keeping every offset commit as an unbounded history. When a consumer commits a new offset for the same group/topic/partition, the new record supersedes the old state during compaction. Tombstones can mark keys for deletion.

In addition to compaction, Kafka has a retention policy for offsets of inactive groups. If a group does not commit offsets for a long enough period, offsets can expire according to `offsets.retention.minutes`. When the group returns, the consumer may no longer have committed offsets and initial behavior depends on `auto.offset.reset`.

`auto.offset.reset` is used only when there is no valid offset (for example, a new group, expired offsets, or offsets no longer in the log). Common values:

| Value | Behavior |
|---|---|
| `earliest` | Start from the earliest offset still retained in the partition |
| `latest` | Start from new records written after the consumer establishes its read position |
| `none` | Raise an error if no valid committed offset exists |

Do not confuse `auto.offset.reset` with resetting offsets for a group that already has offsets. When a group already has a valid committed offset, Kafka resumes from that offset; changing `auto.offset.reset` does not automatically rewind the group to the beginning of the topic.

### 4.2. Related broker configurations

| Configuration | Meaning |
|---|---|
| `offsets.topic.num.partitions` | Number of partitions for the consumer offsets topic; affects coordinator distribution across brokers |
| `offsets.topic.replication.factor` | Replication factor of `__consumer_offsets` |
| `offsets.retention.minutes` | Duration to retain offsets of inactive groups per retention rules |
| `offsets.topic.segment.bytes` | Segment size of the offsets topic |
| `group.initial.rebalance.delay.ms` | Initial delay giving consumers time to join before the first rebalance |

These values are broker configurations, and some are applied when the internal topic is first created. Do not arbitrarily change the partition count of `__consumer_offsets` on a running cluster: changing it can alter group-to-coordinator mappings and must follow the operational guide for your exact Kafka version.

The replication factor of internal topics must match the broker count. In a multi-broker production cluster, replication is normally needed for fault tolerance. In a single-broker lab, if the replication factor exceeds the broker count, Kafka may fail to create the internal topic; a single-broker dev environment needs `offsets.topic.replication.factor=1` set before consumer groups are used. Do not use a replication factor of 1 in production merely to avoid startup errors.

## 5. Internal topic `__transaction_state`

Kafka transactions allow producers to write data across multiple partitions and coordinate commit/abort atomically per transaction. The transaction coordinator manages a `transactional.id`; it is a separate role from the group coordinator.

`__transaction_state` is the internal topic storing transaction state and metadata related to transactional producers. Broker transaction coordinators use this topic to recover transaction state after failures. When a producer sends data in a transaction, Kafka writes transaction markers to the involved partitions after commit or abort. Consumers using `isolation.level=read_committed` read only records belonging to committed transactions and skip records belonging to aborted transactions.

| Configuration | Meaning |
|---|---|
| `transaction.state.log.num.partitions` | Number of partitions of the transaction state topic |
| `transaction.state.log.replication.factor` | Replication factor of the transaction state topic |
| `transaction.state.log.min.isr` | Minimum ISR required to write to the transaction state topic |

In a multi-broker cluster, replication and min ISR must be configured so the transaction coordinator can recover state when a broker fails. For a single-broker lab cluster, set replication factor and min ISR matching the broker count before initiating transactions; reducing values to 1 is only for local development.

**Do not confuse the two coordinators:** the group coordinator manages consumer group membership and offsets; the transaction coordinator manages transactions by `transactional.id`. A consumer can simultaneously belong to a consumer group and read data in `read_committed` mode, yet the two coordination mechanisms still have separate purposes and metadata.

## 6. Internal topics of Kafka Streams and Kafka Connect

Beyond internal topics managed directly by brokers, Kafka libraries and platforms can create internal topics for application state. These topics are typically named after the application ID or connector name and managed by the application's configuration.

### 6.1. Kafka Streams

Kafka Streams creates internal topics when the topology needs to store state or redistribute data:

| Topic type | Example name | Purpose |
|---|---|---|
| Changelog | `orders-enricher-customer-store-changelog` | Records state store changes to recover state after restart or task migration |
| Repartition | `orders-enricher-repartition` | Redistributes records by new key to perform joins/groupBy/aggregations |

Actual names depend on `application.id`, store names, and topology. The replication factor for Streams internal topics is controlled by the `replication.factor` setting; this setting must fit the broker count and fault-tolerance requirements. These topics are part of the Streams application's state, so deleting them can lose state recovery capability or force the application to reprocess input data.

### 6.2. Kafka Connect

Kafka Connect distributed mode uses three internal topics to share configurations, connector/task offsets, and worker status:

| Connect configuration | Stored content |
|---|---|
| `config.storage.topic` | Connector and task configurations |
| `offset.storage.topic` | Offsets that source connectors have read from source systems |
| `status.storage.topic` | Connector and task statuses |

These topics must have appropriate replication and cleanup policies. In distributed mode, they are normally configured as compacted to retain the latest state per key. Do not share a single internal topic across independent Connect clusters unless you want them sharing metadata and state. For critical connectors, deleting `offset.storage.topic` can cause source connectors to re-read data or change their resume position, depending on the connector.

### 6.3. Distinguishing internal topics by owner

| Topic | Owner | What not to do |
|---|---|---|
| `__consumer_offsets` | Kafka broker / group coordinator | Manually write, delete, or arbitrarily change cleanup policy |
| `__transaction_state` | Kafka broker / transaction coordinator | Delete to "reset" transactions while the cluster is active |
| Streams changelog/repartition | Kafka Streams application | Delete without understanding the impact on state and topology |
| Connect config/offset/status | Kafka Connect cluster | Rename or delete while connectors still depend on that metadata |

The KRaft metadata log is also critical internal cluster data, yet it belongs to the controller quorum and is managed via a separate metadata log mechanism. Do not treat the KRaft metadata log as an application topic to manipulate with `kafka-topics.sh`.

## 7. Hands-on observation of the group coordinator and internal topics

The lab uses a running KRaft Kafka cluster with at least one broker. Commands run from a broker container in Docker Compose; if using another environment, replace `broker-1:19092` with an appropriate bootstrap address.

### 7.1. Create a topic and send test data

Create topic `orders` with three partitions:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-1:19092 --create --if-not-exists --topic orders --partitions 3 --replication-factor 1
```

In a single-broker lab, a replication factor of 1 is appropriate. In a multi-broker cluster, use a replication factor matching fault-tolerance goals.

Open a producer:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server broker-1:19092 --topic orders --property parse.key=true --property key.separator=:
```

Enter the following lines, each being a keyed record:

```text
order-1001:created
order-1002:created
order-1001:paid
order-1003:created
```

Press `Ctrl+C` to close the producer.

### 7.2. Create a group and read records

Open a console consumer with group ID `billing-service`:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server broker-1:19092 --topic orders --group billing-service --from-beginning --property print.key=true --property key.separator=:
```

The consumer reads the records and joins group `billing-service`. To observe committed offsets, let the consumer run long enough for an auto-commit cycle, then press `Ctrl+C`. The console consumer may use auto-commit per its default configuration; in real applications, configure commit timing explicitly based on how records are processed.

### 7.3. List and describe groups

List known groups:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --list
```

Inspect committed offsets, log end offsets, and lag:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --describe --group billing-service
```

Common columns:

| Column | Meaning |
|---|---|
| `GROUP` | Consumer group |
| `TOPIC`, `PARTITION` | Partition tracked by the group |
| `CURRENT-OFFSET` | Committed offset, i.e., the expected next read position |
| `LOG-END-OFFSET` | End-of-log position reported by the broker for the partition at query time |
| `LAG` | Distance between log end offset and committed offset |
| `CONSUMER-ID`, `HOST`, `CLIENT-ID` | Information about the member assigned the partition if the group is active |

Zero lag does not always mean business processing has completed all external tasks outside Kafka; it only reflects the gap between the log end offset and committed offset observed by Kafka. If a consumer commits before finishing a database write or calling another service, lag can still be zero while business work remains incomplete.

### 7.4. Inspect members and group state

While the consumer is running, run:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --describe --group billing-service --members --verbose
```

Inspect group state:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --describe --group billing-service --state
```

A group can be in `Stable`, `PreparingRebalance`, `CompletingRebalance`, `Empty`, or other states depending on timing and version. To see members, run the command while consumers are still running; once all members stop, the group may be in `Empty` state while still retaining committed offsets.

### 7.5. Inspect internal topics

List topics and describe the offsets topic:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-1:19092 --list
docker compose exec broker-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server broker-1:19092 --describe --topic __consumer_offsets
```

In a cluster that has used consumer groups, you can see `__consumer_offsets`. Some CLI or permission settings may hide or restrict operations on internal topics; this is necessary behavior to protect Kafka metadata. You can view topic configuration with:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-configs.sh --bootstrap-server broker-1:19092 --entity-type topics --entity-name __consumer_offsets --describe
```

Do not use a console producer to write to `__consumer_offsets`, do not delete this topic, and do not alter its cleanup policy with normal topic administration commands. Let the coordinator manage record structure and data lifecycle.

### 7.6. Reset offsets in a test environment

Only reset offsets when all consumers belonging to the group have stopped. First run a dry run to see what offsets will change:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --group billing-service --topic orders --reset-offsets --to-earliest --dry-run
```

If the result matches the lab goal, execute:

```bash
docker compose exec broker-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server broker-1:19092 --group billing-service --topic orders --reset-offsets --to-earliest --execute
```

Then restart the consumer group and observe records being re-read. Resetting offsets can cause the application to re-apply business side effects; perform only in a lab or when an appropriate replay and idempotency plan is in place.

## 8. Observing coordinator failure

In a multi-broker cluster with replication for `__consumer_offsets`, you can simulate stopping the broker acting as the leader of the offsets partition. Before testing, identify the leader broker of the internal partition and ensure replication/ISR is sufficient for the partition to elect a new leader.

Observation scenario:

1. Record the output of `kafka-consumer-groups.sh --describe --group billing-service` and the list of running brokers.
2. Stop the broker acting as the group's coordinator (the broker leading the corresponding `__consumer_offsets` partition).
3. Observe consumers receiving coordinator errors or retrying requests; the group may rebalance depending on timing and protocol.
4. Once the `__consumer_offsets` partition has a new leader, consumers discover the new coordinator and resume committing/fetching offsets.
5. Re-run `--describe` to verify committed offsets and lag.

You cannot infer the coordinator broker solely from the leader broker of the `orders` partition. You must check the leader of the `__consumer_offsets` partition that the group ID maps to. In a lab, if the CLI cannot display internal topics, use broker logs and appropriate metadata/admin tools; do not guess the coordinator by broker name.

If `__consumer_offsets` has no surviving replicas in ISR or the cluster loses necessary quorum, the group may be unable to commit/fetch offsets until metadata and partitions recover. A new leader broker cannot reconstruct lost offsets on its own if all copies containing that data are lost.

## 9. Spring Kafka configuration related to groups and offsets

Example Spring Boot consumer configuration:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:29092,localhost:39092,localhost:49092
    consumer:
      group-id: billing-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: record
```

`group-id` determines which group coordinator is discovered. `enable-auto-commit: false` allows the Spring Kafka container to manage commit timing based on the acknowledgment mode. `ack-mode: record` instructs committing after the listener processes each record successfully, provided the container and transactions are configured accordingly. If the listener throws an exception, retry/recovery handling is determined by the error handler and container configuration.

Listener example:

```java
@KafkaListener(topics = "orders", groupId = "billing-service")
public void handle(ConsumerRecord<String, String> record) {
    // Perform idempotent business processing.
    // Container manages acknowledgment/commit per configuration.
    System.out.printf(
            "topic=%s partition=%d offset=%d key=%s value=%s%n",
            record.topic(),
            record.partition(),
            record.offset(),
            record.key(),
            record.value()
    );
}
```

When using `@KafkaListener` with a specific `groupId`, ensure it matches the subscription intent. Each service needing to independently receive the full event stream typically uses its own group ID; instances of the same service share one group ID to divide partitions.

## 10. Common errors and diagnostic guidance

| Symptom | Possible cause | What to check |
|---|---|---|
| `NOT_COORDINATOR` or `COORDINATOR_NOT_AVAILABLE` | Coordinator just changed, client is using a stale address, or broker is not ready | Check broker logs, partition leader of `__consumer_offsets`; let client refresh coordinator and retry |
| Group continuously rebalances | Consumers restarting, delayed heartbeats, slow processing, or subscription changes | Check members, group state, client logs, and timeout/poll configurations |
| `CURRENT-OFFSET` does not advance | Listener failing, consumer not polling/committing, or offset commits failing | Check exceptions, acknowledgment mode, coordinator, and broker logs |
| Lag grows while consumers are still running | Processing throughput lower than write rate, uneven partition distribution, or slow downstream | Compare lag per partition, processing duration, consumer count, and partition count |
| Group returns and reads from earliest or latest | No valid committed offset remains or group ID changed | Check group ID, offset retention, and `auto.offset.reset` |
| Cannot create `__consumer_offsets` | Replication factor larger than available brokers or cluster not ready | Check `offsets.topic.replication.factor`, broker logs, and ISR |
| Consumer receives duplicate records | Processing finished before commit completed, rebalance, or retry | Use event ID/idempotency and commit after successful processing |
| Connect/Streams internal topic loses data | Topic deleted, weak replication, or wrong cleanup policy | Restore from appropriate backup/source; verify config, offsets, and changelog before restarting |

## 11. Operational checklist

- [ ] Each application has a stable, intentional `group.id`; avoid changing group IDs outside planned replays.
- [ ] Partition count, consumer count, and assignor strategy match throughput requirements.
- [ ] Heartbeat, session/poll timeouts, and processing duration are balanced to avoid continuous rebalances.
- [ ] Offsets are committed after successful processing; consumers have idempotency for redelivery scenarios.
- [ ] `__consumer_offsets` has a replication factor and ISR suitable for the cluster.
- [ ] Monitor group state, committed offsets, lag, rebalances, and coordinator errors.
- [ ] Plans exist for offset retention, replays, and offset resets.
- [ ] Streams/Connect internal topics are protected, backed up, and configured with the right cleanup policies.
- [ ] Do not manually write to, delete, or arbitrarily modify Kafka's internal topics.

## 12. Self-check questions

1. Why does a consumer group need a group coordinator? Why don't clients simply pick a fixed broker to coordinate?
2. How does Kafka determine the coordinator broker from `group.id` and `__consumer_offsets`?
3. How does the group coordinator differ in role from the group leader in the classic protocol?
4. Why can the group coordinator be a different broker from the leader of the data partition the consumer reads?
5. Does `CURRENT-OFFSET` normally indicate the last processed record or the next record to be read?
6. What happens if an offset is committed before a database update completes?
7. What kinds of metadata does `__consumer_offsets` store, and why is log compaction needed?
8. Does `auto.offset.reset` automatically rewind a group that already has a valid committed offset to the start of the topic?
9. How does the transaction coordinator differ from the group coordinator in purpose and identifying key?
10. What needs do Kafka Streams changelog/repartition topics and Kafka Connect config/offset/status topics serve?

## References

- [Apache Kafka — Consumer configurations](https://kafka.apache.org/documentation/#consumerconfigs): group ID, auto commit, offset reset, and consumer protocol configurations.
- [Apache Kafka — Broker configurations](https://kafka.apache.org/documentation/#brokerconfigs): offsets topic, retention, group, and transaction state log configurations.
- [Apache Kafka — Design: Consumer Position](https://kafka.apache.org/documentation/#design_consumerposition): read positions, committed offsets, and how consumers resume after restart.
- [Apache Kafka — Kafka Streams configuration](https://kafka.apache.org/documentation/#streamsconfigs): topic and replication configurations for state stores/changelogs.
- [Apache Kafka — Kafka Connect configuration](https://kafka.apache.org/documentation/#connectconfigs): internal topic configurations for Connect distributed mode.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): listener containers, acknowledgments, commits, and error handling.

> This lesson focuses on consumer group coordination mechanics and internal topics. In production, control ACLs, replication, backups, retention, and configuration change procedures according to the exact Kafka version in operation.
