# Listing Consumer Groups, Reading Offsets, and Calculating Lag

The Kafka Admin API lets an administrative application list consumer groups, inspect member states, read committed offsets, and fetch the start/end offsets of each partition. From this data, the application can calculate consumer lag and detect inactive groups, partitions without committed offsets, and cases where a consumer has fallen behind the log start due to retention.

This lesson builds a Java tool using Kafka `AdminClient` to list groups, describe members and assignments, read committed offsets, fetch the log start offset, log end offset, and Last Stable Offset (LSO), and compute lag per topic-partition. It also explains the measurement limitations: the Admin API reads committed offsets rather than a consumer's current in-memory position, and offset-based lag does not always equal the actual number of records waiting to be processed.

## 1. Consumer groups and the Admin API

A consumer group is a set of consumers sharing a group ID to split reading from topics. Kafka distributes partitions among members in the group. Each partition has a separate committed offset for the group; this offset is the next position the group will read upon recovery.

The Admin API provides key operations:

| API | Returned data | Purpose |
|---|---|---|
| `listConsumerGroups()` | List of groups and basic metadata | List groups in the cluster |
| `describeConsumerGroups(groupIds)` | State, coordinator, assignor, and members | Inspect whether a group is stable, rebalancing, or empty |
| `listConsumerGroupOffsets(groupId)` | Map of topic-partition to `OffsetAndMetadata` | Read committed offsets |
| `listOffsets(partitions, options)` | Offsets per `OffsetSpec` | Fetch earliest, latest, or timestamp offsets |
| `describeTopics(topicNames)` | Partition, leader, and replica metadata | Cross-check topic topology |

`AdminClient` is an administrative client independent of `KafkaConsumer`. It does not join the group, receive partition assignments, or alter committed offsets when calling read-only APIs.

## 2. Distinguishing committed offset, consumer position, and log end offset

Three types of offsets are frequently confused:

| Concept | Meaning | Who knows/can read it? |
|---|---|---|
| Committed offset | Next position confirmed by the group for recovery after restart | Readable by the Admin API from the group coordinator |
| Consumer position | Next position a consumer instance will read in the current session; may have been polled but not committed | Readable via `KafkaConsumer.position()` inside that consumer instance |
| Log end offset (LEO) | Next position to be appended to the partition log | Readable via Admin API `listOffsets(latest)` |

The Admin API cannot read the in-memory consumer position of another instance. Therefore, calculations using committed offsets reflect the distance from the confirmed offset to the end of the log, which is not necessarily the number of records the consumer has never polled or processed.

Example:

| Component | Offset |
|---|---:|
| Consumer has polled and processed up to | 120 |
| Consumer position | 121 |
| Committed offset | 110 |
| Log end offset | 150 |

Committed-offset lag is `150 - 110 = 40`. However, the consumer has already processed up to offset 120; the 10-offset difference is work already done but not yet committed. If the application commits in batches, lag seen from the Admin API can appear higher than the actual pending backlog.

## 3. Consumer lag formula

For a topic-partition:

~~~text
committedOffset = committed offset of the consumer group
logEndOffset    = OffsetSpec.latest() with READ_UNCOMMITTED
consumerLag     = logEndOffset - committedOffset
~~~

For example, if the committed offset is 120 and the log end offset is 175:

~~~text
consumerLag = 175 - 120 = 55 offsets
~~~

This value is an offset distance; it does not guarantee that exactly 55 records still exist. Compacted topics or topics with records deleted by retention can have offset gaps. If you need to count the actual readable records remaining, you must scan the data or use appropriate metrics/telemetry; you cannot deduce the exact record count from offset subtraction alone.

### 3.1. Log start, LEO, and LSO

In addition to committed offsets, read three more markers:

| Marker | How to fetch | Meaning |
|---|---|---|
| Log start offset | `OffsetSpec.earliest()` | Earliest offset still retained in the partition |
| Log end offset (LEO) | `OffsetSpec.latest()` with `READ_UNCOMMITTED` | End boundary of the log, including uncommitted transactional data |
| Last Stable Offset (LSO) | `OffsetSpec.latest()` with `READ_COMMITTED` | Safe boundary for `read_committed` consumers; does not advance past open transactions |

This gives two ways to observe lag:

~~~text
logEndLag        = LEO - committedOffset
readCommittedLag = LSO - committedOffset
~~~

LEO lag shows the distance to the end of the log. LSO lag is closer to the amount of data a `read_committed` consumer can read at measurement time. When an open transaction exists, LSO can be lower than LEO; the gap is the unstable region that `read_committed` cannot cross yet.

If the committed offset is less than the log start offset, the consumer has fallen behind data already removed by retention. If the committed offset is greater than LEO, investigate log truncation, manual offset resets, or abnormal state; do not force negative lag to 0 to hide the issue.

## 4. Preparing Java and Maven

Requirements:

| Component | Recommended version |
|---|---|
| JDK | 17 or higher |
| Maven | 3.8 or higher |
| Kafka client | 3.9.1 in examples |
| Kafka cluster | Broker with a listener reachable from the machine running the tool |

Create a Maven project and add the dependency:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>3.9.1</version>
</dependency>
~~~

Choose a Kafka client compatible with your cluster and project dependency management. The examples use modern Kafka client APIs; if your project uses an older client, check the API signatures for your exact version before applying.

## 5. Configuring AdminClient

`AdminClient` requires bootstrap servers and security settings similar to producers and consumers. Keep endpoints and credentials outside source code.

~~~java
Properties properties = new Properties();
properties.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
        System.getenv().getOrDefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"));
properties.put(AdminClientConfig.CLIENT_ID_CONFIG, "consumer-group-lag-reporter");
properties.put("security.protocol",
        System.getenv().getOrDefault("KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"));
properties.put(AdminClientConfig.REQUEST_TIMEOUT_MS_CONFIG, "30000");
properties.put(AdminClientConfig.DEFAULT_API_TIMEOUT_MS_CONFIG, "30000");
~~~

For secured clusters, also configure SASL/SSL, truststores, or credentials from a secret manager. Do not commit passwords, JAAS configs, or private keys to Git, and do not dump full `Properties` to logs.

## 6. Listing all consumer groups

The `listConsumerGroups()` API returns a collection of `ConsumerGroupListing` objects. Results may include active groups as well as groups with no members that still retain committed offsets.

~~~java
try (Admin admin = Admin.create(properties)) {
    Collection<ConsumerGroupListing> groups =
            admin.listConsumerGroups()
                    .all()
                    .get(30, TimeUnit.SECONDS);

    for (ConsumerGroupListing group : groups) {
        System.out.printf("groupId=%s%n", group.groupId());
    }
}
~~~

`all()` returns a `KafkaFuture`; `get(timeout)` waits for the result with a time bound. In administrative applications, specify explicit timeouts and handle `TimeoutException`, `ExecutionException`, and `InterruptedException`.

Do not equate "no running members" with "group does not exist." A group in `EMPTY` state can still have committed offsets and consumer lag that need monitoring.

## 7. Viewing state and member assignments

Once you have a group ID, call `describeConsumerGroups`:

~~~java
Map<String, ConsumerGroupDescription> descriptions =
        admin.describeConsumerGroups(List.of(groupId))
                .all()
                .get(30, TimeUnit.SECONDS);

ConsumerGroupDescription description = descriptions.get(groupId);
System.out.printf("group=%s state=%s coordinator=%s assignor=%s%n",
        description.groupId(),
        description.state(),
        description.coordinator(),
        description.partitionAssignor());

for (MemberDescription member : description.members()) {
    System.out.printf("member=%s clientId=%s host=%s assignment=%s%n",
            member.consumerId(),
            member.clientId(),
            member.host(),
            member.assignment().topicPartitions());
}
~~~

Member info shows which consumers are participating and which partitions are assigned to them. It does not provide consumer positions or the number of records queued in application worker queues.

Common states include:

| State | General meaning |
|---|---|
| `STABLE` | Group has completed partition distribution |
| `PREPARING_REBALANCE` | Group is preparing to rebalance |
| `COMPLETING_REBALANCE` | Group is finalizing assignments |
| `EMPTY` | No active members; committed offsets may still exist |
| `DEAD` | Group has been deleted or no longer exists in the coordinator |
| `UNKNOWN` | Client could not determine the state |

State names and sets of states can expand across Kafka versions and group protocols. While a group is rebalancing, assignments and offsets may change while the tool is reading; re-sample after the group stabilizes.

## 8. Reading committed offsets via the Admin API

`listConsumerGroupOffsets(groupId)` returns a map of topic-partitions to `OffsetAndMetadata`:

~~~java
Map<TopicPartition, OffsetAndMetadata> committed =
        admin.listConsumerGroupOffsets(groupId)
                .partitionsToOffsetAndMetadata()
                .get(30, TimeUnit.SECONDS);

for (Map.Entry<TopicPartition, OffsetAndMetadata> entry : committed.entrySet()) {
    TopicPartition partition = entry.getKey();
    OffsetAndMetadata metadata = entry.getValue();
    System.out.printf("topic=%s partition=%d committedOffset=%d metadata=%s%n",
            partition.topic(),
            partition.partition(),
            metadata.offset(),
            metadata.metadata());
}
~~~

`OffsetAndMetadata.offset()` is the next position to read. For example, if a consumer has processed record offset 99 and committed successfully, the committed offset is typically 100.

The map may be empty if the group has not committed offsets for any partition. Do not default to offset 0 in this case; the consumer may apply `auto.offset.reset` as `earliest`, `latest`, or `none`. The Admin API cannot deduce a consumer's reset policy from committed offsets alone.

## 9. Fetching log end offsets with listOffsets

To compute lag, fetch the latest offsets of the partitions. The Kafka Admin API supports querying multiple partitions in a single request:

~~~java
Set<TopicPartition> partitions = committed.keySet();

Map<TopicPartition, OffsetSpec> request = new HashMap<>();
for (TopicPartition partition : partitions) {
    request.put(partition, OffsetSpec.latest());
}

Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> latest =
        admin.listOffsets(request).all().get(30, TimeUnit.SECONDS);

for (Map.Entry<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> entry
        : latest.entrySet()) {
    System.out.printf("%s latestOffset=%d%n",
            entry.getKey(), entry.getValue().offset());
}
~~~

By default, `listOffsets` uses `READ_UNCOMMITTED`. To distinguish LEO and LSO, pass `ListOffsetsOptions` with the corresponding isolation level. With modern Kafka clients:

~~~java
ListOffsetsOptions uncommittedOptions = new ListOffsetsOptions()
        .isolationLevel(IsolationLevel.READ_UNCOMMITTED);

ListOffsetsOptions committedOptions = new ListOffsetsOptions()
        .isolationLevel(IsolationLevel.READ_COMMITTED);
~~~

`READ_UNCOMMITTED` retrieves latest at the end of the log; `READ_COMMITTED` retrieves latest at the Last Stable Offset. Both markers can be equal when no transactions are open.

## 10. Complete Java program to calculate lag

The following example performs these steps:

1. List groups.
2. Describe each group to obtain its state and partition assignments.
3. Read committed offsets.
4. Merge currently assigned partitions with partitions that have committed offsets.
5. Fetch log start, LEO, and LSO.
6. Compute lag per partition and print abnormal statuses.

~~~java
package com.example.kafkaadmin;

import org.apache.kafka.clients.admin.*;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.IsolationLevel;
import org.apache.kafka.common.TopicPartition;

import java.util.*;
import java.util.concurrent.TimeUnit;

public final class ConsumerGroupLagReporter {
    private static final long TIMEOUT_SECONDS = 30;

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                System.getenv().getOrDefault(
                        "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"));
        properties.put(AdminClientConfig.CLIENT_ID_CONFIG,
                "consumer-group-lag-reporter");
        properties.put(AdminClientConfig.REQUEST_TIMEOUT_MS_CONFIG, "30000");
        properties.put(AdminClientConfig.DEFAULT_API_TIMEOUT_MS_CONFIG, "30000");
        properties.put("security.protocol",
                System.getenv().getOrDefault(
                        "KAFKA_SECURITY_PROTOCOL", "PLAINTEXT"));

        try (Admin admin = Admin.create(properties)) {
            List<ConsumerGroupListing> groups = new ArrayList<>(
                    admin.listConsumerGroups().all()
                            .get(TIMEOUT_SECONDS, TimeUnit.SECONDS));
            groups.sort(Comparator.comparing(ConsumerGroupListing::groupId));

            if (groups.isEmpty()) {
                System.out.println("No consumer groups found.");
                return;
            }

            for (ConsumerGroupListing group : groups) {
                reportGroup(admin, group.groupId());
            }
        }
    }

    private static void reportGroup(Admin admin, String groupId) {
        System.out.printf("%n=== GROUP %s ===%n", groupId);

        try {
            ConsumerGroupDescription description =
                    admin.describeConsumerGroups(List.of(groupId))
                            .all()
                            .get(TIMEOUT_SECONDS, TimeUnit.SECONDS)
                            .get(groupId);

            System.out.printf("state=%s coordinator=%s assignor=%s%n",
                    description.state(),
                    description.coordinator(),
                    description.partitionAssignor());

            Map<TopicPartition, OffsetAndMetadata> committed =
                    admin.listConsumerGroupOffsets(groupId)
                            .partitionsToOffsetAndMetadata()
                            .get(TIMEOUT_SECONDS, TimeUnit.SECONDS);

            Set<TopicPartition> partitions = new TreeSet<>(
                    Comparator.comparing(TopicPartition::topic)
                            .thenComparingInt(TopicPartition::partition));
            partitions.addAll(committed.keySet());

            for (MemberDescription member : description.members()) {
                Set<TopicPartition> assignment =
                        member.assignment().topicPartitions();
                partitions.addAll(assignment);
                System.out.printf("member=%s clientId=%s host=%s assignment=%s%n",
                        member.consumerId(), member.clientId(),
                        member.host(), assignment);
            }

            if (partitions.isEmpty()) {
                System.out.println(
                        "No assigned partitions and no committed offsets.");
                return;
            }

            Map<TopicPartition, Long> logStart = readOffsets(
                    admin, partitions, OffsetSpec.earliest(),
                    IsolationLevel.READ_UNCOMMITTED);
            Map<TopicPartition, Long> logEnd = readOffsets(
                    admin, partitions, OffsetSpec.latest(),
                    IsolationLevel.READ_UNCOMMITTED);
            Map<TopicPartition, Long> lastStable = readOffsets(
                    admin, partitions, OffsetSpec.latest(),
                    IsolationLevel.READ_COMMITTED);

            for (TopicPartition partition : partitions) {
                OffsetAndMetadata metadata = committed.get(partition);
                long start = logStart.get(partition);
                long leo = logEnd.get(partition);
                long lso = lastStable.get(partition);

                if (metadata == null) {
                    System.out.printf(
                            "topic=%s partition=%d status=NO_COMMITTED_OFFSET "
                                    + "logStart=%d LSO=%d LEO=%d "
                                    + "earliestBacklogOffsetDistance=%d%n",
                            partition.topic(), partition.partition(),
                            start, lso, leo, leo - start);
                    continue;
                }

                long committedOffset = metadata.offset();
                long leoLag = leo - committedOffset;
                long lsoLag = lso - committedOffset;
                String status = classify(committedOffset, start, leo);

                System.out.printf(
                        "topic=%s partition=%d committed=%d "
                                + "logStart=%d LSO=%d LEO=%d "
                                + "LEO_lag=%d LSO_lag=%d status=%s%n",
                        partition.topic(), partition.partition(),
                        committedOffset, start, lso, leo,
                        leoLag, lsoLag, status);
            }
        } catch (Exception exception) {
            System.err.printf("group=%s report_failed=%s%n",
                    groupId, rootMessage(exception));
        }
    }

    private static Map<TopicPartition, Long> readOffsets(
            Admin admin,
            Set<TopicPartition> partitions,
            OffsetSpec spec,
            IsolationLevel isolationLevel) throws Exception {

        Map<TopicPartition, OffsetSpec> request = new HashMap<>();
        for (TopicPartition partition : partitions) {
            request.put(partition, spec);
        }

        ListOffsetsOptions options = new ListOffsetsOptions()
                .isolationLevel(isolationLevel);
        Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> response =
                admin.listOffsets(request, options)
                        .all()
                        .get(TIMEOUT_SECONDS, TimeUnit.SECONDS);

        Map<TopicPartition, Long> offsets = new HashMap<>();
        response.forEach((partition, info) ->
                offsets.put(partition, info.offset()));
        return offsets;
    }

    private static String classify(long committed, long logStart, long logEnd) {
        if (committed < logStart) {
            return "COMMITTED_BEHIND_LOG_START";
        }
        if (committed > logEnd) {
            return "COMMITTED_AHEAD_OF_LOG_END";
        }
        return "OK";
    }

    private static String rootMessage(Throwable throwable) {
        Throwable current = throwable;
        while (current.getCause() != null) {
            current = current.getCause();
        }
        return current.getClass().getSimpleName() + ": " + current.getMessage();
    }
}
~~~

The program merges current assignments and committed offsets so it does not miss partitions that were just assigned but have not been committed yet. If a group is `EMPTY`, with no assignments but still holding committed offsets, the program still computes lag for partitions with stored offsets. If a group has never committed and has no members, the Admin API lacks enough information to know which topic-partitions the group intends to read.

## 11. Reading results and handling edge cases

Example output:

~~~text
=== GROUP order-service ===
state=STABLE coordinator=broker-1 assignor=range
member=consumer-1 clientId=order-app-1 host=/10.0.0.11 assignment=[orders-0, orders-1]
topic=orders partition=0 committed=120 logStart=0 LSO=175 LEO=175 LEO_lag=55 LSO_lag=55 status=OK
topic=orders partition=1 committed=80 logStart=0 LSO=100 LEO=100 LEO_lag=20 LSO_lag=20 status=OK
~~~

Interpretation:

- The group is `STABLE` and has one member.
- Partition 0 has a gap of 55 offsets from committed offset to LEO.
- Partition 1 has a gap of 20 offsets.
- LSO equals LEO, so at measurement time there is no open transactional region lowering the `read_committed` boundary.

If LSO is less than LEO, check for open transactions or a slow transaction coordinator. `read_committed` consumers only advance up to LSO; `read_uncommitted` consumers can advance closer to LEO.

If LSO lag is negative while LEO lag remains positive, the committed offset may have moved past LSO. This can happen when a group uses `read_uncommitted` consumers and committed across an unstable transactional region. This is not automatically an offset error; the Admin API does not reveal the `isolation.level` configured in each consumer instance. Cross-check application configuration before interpreting LSO lag. If the group is confirmed to use `read_committed`, re-sample after transactions complete and inspect the committed offset.

### 11.1. Group with no committed offset

When status is `NO_COMMITTED_OFFSET`, do not calculate lag by assuming `committed=0`. The consumer may start from `earliest` or `latest` per `auto.offset.reset`; if set to `none`, the consumer may fail when no valid offset is found.

The program prints `earliestBacklogOffsetDistance = LEO - logStart` to express the readable offset span from the beginning of the log. This is not the group's consumer lag because the actual starting offset is unknown.

### 11.2. Committed offset behind log start

If the committed offset is smaller than log start, earlier data has been removed by retention or the log was modified. Upon restart, the consumer may encounter `OffsetOutOfRangeException`; handling depends on `auto.offset.reset`.

Do not automatically reset offsets to `earliest`/`latest` inside a reporting tool. Emit an alert, determine business requirements, and let operational procedures decide whether to reset.

### 11.3. Committed offset ahead of log end

This is a condition requiring investigation. Causes may include log truncation, topic data changes, offset resets, or a snapshot taken while metadata changed. Do not clamp negative lag to 0; preserve `committed`, `LEO`, and `status` for investigation.

### 11.4. EMPTY group with remaining offsets

When all consumers stop, a group can enter `EMPTY` state while committed offsets remain stored in Kafka. Lag is still calculated as LEO minus committed offset. This is how you detect a growing backlog for a service that currently has no running instances.

## 12. Offset lag vs. unprocessed record count

The calculation `LEO - committed offset` is an offset distance. It can differ from the number of records a consumer will actually receive because:

- Compacted topics can remove older key versions while leaving offset gaps.
- Retention can delete older segments.
- Transaction control records also occupy offsets in the log.
- Consumers may have polled/processed records without committing yet.
- `read_committed` consumers are bounded by LSO, not LEO.

Therefore, dashboards should explicitly label the metric as committed offset lag or offset distance. If you want to display readable record counts, account for isolation level, log start, and topic policy; for compacted topics, scanning the data remains more accurate.

## 13. Filtering groups by topic or state

After reading the group list, you can filter by state or assignment:

~~~java
import org.apache.kafka.common.ConsumerGroupState;

for (ConsumerGroupListing listing : groups) {
    String groupId = listing.groupId();
    ConsumerGroupDescription description =
            admin.describeConsumerGroups(List.of(groupId))
                    .all()
                    .get(30, TimeUnit.SECONDS)
                    .get(groupId);

    boolean hasMembers = !description.members().isEmpty();
    boolean isStable = description.state() == ConsumerGroupState.STABLE;

    if (!hasMembers || !isStable) {
        System.out.printf("attention group=%s state=%s members=%d%n",
                groupId, description.state(), description.members().size());
    }
}
~~~

To filter groups actively reading a specific topic, inspect each member's assignment:

~~~java
boolean consumesOrders = description.members().stream()
        .flatMap(member -> member.assignment().topicPartitions().stream())
        .anyMatch(partition -> partition.topic().equals("orders"));
~~~

An `EMPTY` group has no current assignment, so if you need to find groups that historically read a topic, rely on the committed offset map rather than looking only at member assignments.

## 14. Cross-checking with Kafka CLI

The Admin API should be cross-checked against Kafka command-line tools in the lab:

List groups:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
~~~

View details of a group:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-service
~~~

CLI output typically displays topic, partition, current offset, log end offset, and lag. Compare these columns against `committed`, `LEO`, and `LEO_lag` computed by the Java program.

The CLI also does not turn committed offsets into actual consumer positions. When applications commit in batches or process asynchronously, CLI lag can still include records already polled but uncommitted.

## 15. Security and ACL permissions

`AdminClient` must be granted permissions to read group and topic metadata. Depending on authorization configuration and Kafka version, the principal typically needs:

- `DESCRIBE` on resource `CLUSTER` to list consumer groups.
- `DESCRIBE` on resource `GROUP` to describe groups and read group offsets.
- `DESCRIBE` on resource `TOPIC` for topic-partitions whose offsets are queried.
- Appropriate permissions to access cluster metadata and broker listeners.

If you receive `GroupAuthorizationException` or `TopicAuthorizationException`, check the principal, ACLs, and resource patterns. Do not grant `ALTER` or `DELETE` if the application only needs reporting.

For `SASL_SSL`, configure `security.protocol`, `sasl.mechanism`, `sasl.jaas.config`, and truststore per cluster. Inject secrets from a secret manager or deployment environment rather than placing them in source code.

## 16. Non-atomic snapshots and obtaining stable metrics

Listing groups, describing groups, reading committed offsets, and `listOffsets` are separate Admin API requests. The cluster can change between requests:

- New members join or leave the group.
- A rebalance updates assignments.
- Consumers commit new offsets.
- Producers append more records.
- Retention or topic metadata changes.

Consequently, a single reporting pass is not an atomic snapshot of the entire cluster. When you need stable figures:

1. Read group state and mark a snapshot stable only when the group is `STABLE`.
2. Read committed offsets and LEO/LSO.
3. Re-read group state or offsets to detect changes during measurement.
4. If the group is rebalancing or numbers shift sharply, re-sample after a brief pause.
5. Attach the sampling timestamp to metrics and logs.

Do not lock consumer groups just to gather metrics. Monitoring tools should read without disrupting application operation.

## 17. Optimizing for clusters with many groups

When the number of groups and partitions is large:

- List groups once and process in reasonable batches.
- Call `listConsumerGroupOffsets` once per group rather than per partition.
- Batch multiple partitions into a single `listOffsets` request.
- Limit concurrent group processing to avoid generating excessive requests.
- Set timeouts on every API call and record clearly which group failed.
- Cache metadata briefly if dashboards refresh continuously, but include timestamps so viewers know data freshness.
- Avoid calling `describeConfigs` or scanning records if you only need committed lag.

For continuous reporting, run periodically and export metrics per group/topic/partition. Choose labels carefully; high-cardinality group IDs and topics can increase metric system cost.

## 18. Metrics to export to dashboards

| Metric | Meaning |
|---|---|
| `consumer_group_state` | Group state such as `STABLE`, `EMPTY`, or rebalancing |
| `consumer_group_members` | Current member count |
| `consumer_group_partition_count` | Number of assigned partitions |
| `committed_offset` | Committed offset per group/topic/partition |
| `log_start_offset` | Earliest retained offset |
| `log_end_offset` | LEO under `READ_UNCOMMITTED` |
| `last_stable_offset` | LSO under `READ_COMMITTED` |
| `consumer_group_lag_offsets` | LEO minus committed offset |
| `consumer_group_stable_lag_offsets` | LSO minus committed offset |
| `offset_out_of_range` | Committed offset before log start or after log end |
| `admin_api_request_latency` | Completion time of Admin API requests |
| `admin_api_error_count` | Timeouts, authorization errors, and broker errors |

Alert on both lag magnitude and lag duration. For example, a group with 10,000 offsets of lag that is draining rapidly may be less severe than a group with 500 offsets of lag growing steadily for hours. Combine lag with throughput, processing latency, and last commit timestamp to assess true health.

## 19. Common issues

| Symptom | Cause | Resolution |
|---|---|---|
| `listConsumerGroups` returns empty | Cluster has no groups or principal lacks permission | Check bootstrap servers, ACLs, and actual groups |
| Describing group fails after listing | Group was just deleted or coordinator changed | Retry with backoff and record that the group disappeared |
| No committed offset | Group has never committed or partition was newly assigned | Display `NO_COMMITTED_OFFSET`, check `auto.offset.reset` |
| Negative lag | Committed offset greater than LEO or inconsistent snapshot | Preserve values, re-sample, and investigate truncation/reset |
| Huge lag after retention | Committed offset fell behind log start | Alert on retention expiration and check reset policy |
| High LEO lag but low LSO lag | Open transaction exists | Check transaction duration, producer, and transaction coordinator |
| Lag does not drop despite `STABLE` members | Slow consumer processing, continuous errors, or infrequent commits | Inspect processing latency, retry/DLT, and commit interval |
| Slight mismatch between CLI and Admin API | Two tools sampled at different times | Sample closely together and compare using the same isolation level |
| Timeout reading offsets across many partitions | Large request, slow broker, or network error | Batch partitions, set bounded higher timeouts, and monitor brokers |

## 20. Lab: building a consumer group lag report

Perform the following steps:

1. Create topic `orders` with three partitions.
2. Start consumer group `order-service` and read several records.
3. Commit offsets in batches to observe how committed offsets differ from consumer position.
4. Run `ConsumerGroupLagReporter`; record group state, members, assignments, and per-partition lag.
5. Stop all consumers; confirm the group transitions to `EMPTY` while committed offsets persist and lag continues to be computed.
6. Produce additional records while consumers are stopped; observe LEO increasing while committed offsets remain unchanged.
7. Start a transactional producer and leave a transaction open in the lab; compare LEO against LSO and the two lag figures.
8. Create a new group with no committed offsets; confirm the tool reports `NO_COMMITTED_OFFSET`.
9. Use a short retention in a lab topic to reproduce a committed offset behind log start; observe the alert.
10. Cross-check Java output with `kafka-consumer-groups.sh --describe`.

Do not test short retention or offset resets on production topics. These actions are only for lab topics whose data can be regenerated.

## 21. Completion criteria

- List groups using `AdminClient.listConsumerGroups`.
- Read state, members, and assignments using `describeConsumerGroups`.
- Fetch per-partition committed offsets using `listConsumerGroupOffsets`.
- Fetch log start, LEO, and LSO using `listOffsets`.
- Compute LEO lag and distinguish it from LSO lag.
- Explain how committed offsets differ from consumer position.
- Handle `EMPTY` groups, partitions without committed offsets, and out-of-range offsets.
- Understand why offset distance does not necessarily equal remaining record count.
- Know ACL requirements and snapshot limitations of the Admin API.
- Cross-check results with the Kafka CLI.

## 22. Key takeaways

| API / concept | Role |
|---|---|
| `listConsumerGroups` | List groups |
| `describeConsumerGroups` | Read state and member assignments |
| `listConsumerGroupOffsets` | Read committed offsets |
| `listOffsets(earliest)` | Fetch log start offset |
| `listOffsets(latest, READ_UNCOMMITTED)` | Fetch LEO |
| `listOffsets(latest, READ_COMMITTED)` | Fetch LSO |
| `LEO - committed` | Committed-offset lag in offset distance |
| `LSO - committed` | Distance to the `read_committed` boundary |
| Consumer position | Client-side position, not directly readable by the Admin API |

The Admin API enables building consumer group observability tools without joining groups or modifying offsets. Read committed offsets, log start, LEO, and LSO per partition; distinguish offset distance from actual record count; and inspect group state together with sampling timestamps before concluding a service is lagging.
