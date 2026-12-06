# Describing Clusters, Brokers, and Replica Distribution

When operating Kafka, you need to answer three questions: which brokers are in the cluster, which broker acts as the controller, and on which brokers do the topic partitions have their leaders, replicas, and ISRs? The Java Admin API provides `AdminClient` to retrieve this information directly from the cluster without parsing logs manually or querying individual brokers.

Three essential operations are `describeCluster()` to inspect cluster and broker information, `describeTopics()` to inspect partition and replica distribution, and `describeConfigs()` to inspect broker/topic configurations that affect replication. When you need to investigate replica disk usage, you can use `describeLogDirs()`.

## 1. Components to distinguish

A Kafka cluster consists of multiple brokers. Each broker has an ID and serves client requests. Topics are divided into partitions; each partition has a replica assignment across one or more brokers.

| Component | Meaning |
|---|---|
| Cluster | Group of brokers jointly managing Kafka metadata and data |
| Broker | Server storing partition logs and serving producer/consumer requests |
| Controller | Component coordinating metadata, leader election, and topology changes |
| Topic | Logical data stream divided into partitions |
| Partition | Ordered log stored on one or more brokers |
| Leader replica | Replica handling write requests and serving reads per configuration |
| Follower replica | Replica replicating data from the leader |
| ISR (In-Sync Replicas) | Replicas keeping up with the leader under Kafka's synchronization criteria |
| Offline replica | Replica currently unavailable according to metadata |

Broker ID is the numeric identifier of a broker in the cluster. Host and port are connection addresses; a single broker can advertise multiple listeners. Therefore, do not treat `host:port` as a durable identifier in place of the broker ID.

## 2. What is AdminClient?

`AdminClient` is the Java client for Kafka administrative operations such as:

- Describing clusters, brokers, and the controller.
- Listing topics and describing partitions.
- Reading broker/topic configurations.
- Inspecting log directories and replicas on brokers.
- Creating, deleting, adding partitions, or altering configurations when the application holds administrative permissions.

This lesson focuses on state-describing APIs. Operations that alter configurations or topology require dedicated operational procedures and ACL permissions.

`AdminClient` is an asynchronous client. Most APIs return a result object containing `KafkaFuture`; applications can wait with `get()` or compose futures for parallel processing. In these learning examples, `get(timeout, unit)` is used to make wait bounds explicit.

## 3. Connecting to the cluster

Example creating `AdminClient` in Java:

~~~java
import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;

Properties properties = new Properties();
properties.put(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
properties.put(
    AdminClientConfig.REQUEST_TIMEOUT_MS_CONFIG,
    10_000
);
properties.put(
    AdminClientConfig.DEFAULT_API_TIMEOUT_MS_CONFIG,
    30_000
);

try (AdminClient admin = AdminClient.create(properties)) {
    String clusterId = admin.describeCluster()
        .clusterId()
        .get(10, TimeUnit.SECONDS);

    System.out.println("Cluster ID: " + clusterId);
}
~~~

`bootstrap.servers` is only the initial list of addresses for the client to discover the cluster. Once connected, `AdminClient` fetches metadata and routes requests to the appropriate brokers.

Key configurations to note:

| Configuration | Role |
|---|---|
| `bootstrap.servers` | Broker addresses used for bootstrapping |
| `request.timeout.ms` | Time the client waits for a response to a single request |
| `default.api.timeout.ms` | Default timeout for Admin APIs |
| `security.protocol` | Connection protocol, e.g., `PLAINTEXT`, `SSL`, `SASL_SSL` |
| `sasl.mechanism` | SASL mechanism when the cluster uses SASL |
| `ssl.truststore.location` | Truststore for TLS verification under the corresponding configuration |

In production environments, load credentials from a secret or configuration provider. Do not hardcode passwords, private keys, or JAAS secrets in source code or logs.

## 4. Describing the cluster and broker list

`describeCluster()` provides the cluster ID, list of nodes, and current controller:

~~~java
import java.util.Collection;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.DescribeClusterResult;
import org.apache.kafka.common.Node;

DescribeClusterResult clusterResult = admin.describeCluster();

String clusterId =
    clusterResult.clusterId().get(10, TimeUnit.SECONDS);

Node controller =
    clusterResult.controller().get(10, TimeUnit.SECONDS);

Collection<Node> brokers =
    clusterResult.nodes().get(10, TimeUnit.SECONDS);

System.out.println("Cluster ID: " + clusterId);
if (controller != null) {
    System.out.printf(
        "Controller: id=%d host=%s port=%d%n",
        controller.id(),
        controller.host(),
        controller.port()
    );
} else {
    System.out.println("Controller: unavailable");
}

for (Node broker : brokers) {
    System.out.printf(
        "Broker: id=%d host=%s port=%d rack=%s%n",
        broker.id(),
        broker.host(),
        broker.port(),
        broker.rack()
    );
}
~~~

The returned information identifies the cluster ID (distinguishing dev, staging, and production clusters), the broker ID, host, port, and rack of brokers returned by the API, and the current controller according to cluster metadata.

The controller can change after a failover. Administrative applications should not store the controller ID as a static value; re-query it whenever needed.

In KRaft, distinguish between the broker role and controller role. A cluster may use combined nodes (a node acting as both broker and controller) or dedicated controllers. `describeCluster()` provides a cluster/broker view from the Admin API perspective; to inspect KRaft metadata quorum state such as leader, voters, observers, and high watermark, use the corresponding metadata quorum API/CLI if supported by your Kafka version. The metadata quorum is not the topic replica assignment.

## 5. Describing topics and partitions

`describeTopics()` shows which partitions a topic has and how each partition's replicas are distributed.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

import org.apache.kafka.clients.admin.TopicDescription;
import org.apache.kafka.common.Node;
import org.apache.kafka.common.TopicPartitionInfo;

Map<String, TopicDescription> descriptions =
    admin.describeTopics(List.of("orders.events"))
        .allTopicNames()
        .get(15, TimeUnit.SECONDS);

TopicDescription topic = descriptions.get("orders.events");

System.out.println(
    "Topic: " + topic.name()
        + ", internal=" + topic.isInternal()
);

for (TopicPartitionInfo partition : topic.partitions()) {
    String leaderId = partition.leader() == null
        ? "none"
        : Integer.toString(partition.leader().id());
    List<Integer> replicaIds = partition.replicas().stream()
        .map(Node::id)
        .collect(Collectors.toList());
    List<Integer> isrIds = partition.isr().stream()
        .map(Node::id)
        .collect(Collectors.toList());
    List<Integer> offlineIds = partition.offlineReplicas().stream()
        .map(Node::id)
        .collect(Collectors.toList());

    System.out.printf(
        "Partition=%d leader=%s replicas=%s isr=%s offline=%s%n",
        partition.partition(),
        leaderId,
        replicaIds,
        isrIds,
        offlineIds
    );
}
~~~

The code assumes the `admin` variable was created in the connection section and resides in the same `try` block. It uses `allTopicNames()` from modern Kafka clients. For older Kafka clients, check the corresponding `DescribeTopicsResult` API; some versions use the older `all()` method. Examples using `List.of()` require Java 9 or later.

`TopicPartitionInfo` provides key fields:

| Field | Meaning |
|---|---|
| `partition()` | Partition index |
| `leader()` | Broker currently serving as leader; may be `null` when no leader is available |
| `replicas()` | List of brokers assigned replicas for the partition |
| `isr()` | List of brokers whose replicas are currently in the ISR |
| `offlineReplicas()` | Replicas currently offline according to metadata |

The replica assignment is the intended placement of replicas. The ISR is the subset of replicas currently meeting synchronization conditions; the ISR can be smaller than the `replicas` list.

## 6. Reading replica distribution results

Example of a topic with three partitions and a replication factor of 3:

| Partition | Leader | Replicas | ISR | Offline |
|---:|---:|---|---|---|
| 0 | 1 | 1, 2, 3 | 1, 2, 3 | — |
| 1 | 2 | 2, 3, 1 | 2, 3, 1 | — |
| 2 | 3 | 3, 1, 2 | 3, 1 | 2 |

This table can be read as follows:

- Partition 0 has three replicas and all three are in the ISR.
- Partition 1 has leader broker 2, and all three replicas are in sync.
- Partition 2 has leader broker 3, but broker 2 is offline and no longer in the ISR.

For partition 2, the replication factor is still 3 per assignment, but only 2 replicas remain in the ISR. If broker 3 fails, Kafka can only elect a leader from eligible replicas according to election policies and current state.

### Under-replicated partition

A partition is considered under-replicated when the number of replicas in the ISR is less than the number of assigned replicas:

\[
ISR\_count < Assigned\_replica\_count
\]

In the partition 2 example, the ISR has 2 brokers while the assignment has 3 replicas, so the partition is under-replicated.

### Under-min-ISR

Producers using `acks=all` require the ISR count to satisfy the topic/broker `min.insync.replicas`. If the ISR falls below this threshold, the broker can reject writes with `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend` depending on when the error occurs.

Example:

| `min.insync.replicas` | Current ISR | Write outcome with `acks=all` |
|---:|---:|---|
| 2 | 3 | Can write if other conditions are met |
| 2 | 2 | Can write, right at the threshold |
| 2 | 1 | Insufficient ISR to accept writes |

`min.insync.replicas` is not the target replica count; it is the minimum threshold for `acks=all` writes. Set the replication factor greater than or equal to this threshold and keep enough brokers running to maintain availability.

### Aggregating leaders and replicas per broker

After obtaining the `TopicDescription` collection, you can count the number of partition leaders and assigned replicas per broker:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Integer, Integer> leadersByBroker = new HashMap<>();
Map<Integer, Integer> replicasByBroker = new HashMap<>();

for (TopicDescription description : descriptions.values()) {
    for (TopicPartitionInfo partition : description.partitions()) {
        Node leader = partition.leader();
        if (leader != null) {
            leadersByBroker.merge(leader.id(), 1, Integer::sum);
        }

        for (Node replica : partition.replicas()) {
            replicasByBroker.merge(replica.id(), 1, Integer::sum);
        }
    }
}

System.out.println("Leader count by broker: " + leadersByBroker);
System.out.println("Replica count by broker: " + replicasByBroker);
~~~

These are two different perspectives. Leader count reflects how many partitions a broker serves as leader; replica count reflects total partition replicas assigned to that broker, including both leaders and followers. Counts alone do not accurately reflect bytes or request rates, so production dashboards should combine log size, bytes in/out, request latency, and CPU.

## 7. Inspecting broker and topic configurations

Replica distribution should be read alongside replication configurations. Use `describeConfigs()` to inspect settings such as:

- `default.replication.factor`: default replication factor when creating topics without specifying one.
- `min.insync.replicas`: minimum ISR count for `acks=all` writes.
- `unclean.leader.election.enable`: whether out-of-ISR replicas may be elected as leader.
- `broker.rack`: rack information used for rack-aware replica assignment.

Example reading select broker configs:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.Config;
import org.apache.kafka.clients.admin.ConfigEntry;
import org.apache.kafka.common.config.ConfigResource;

// brokerId obtained from Node.id() in describeCluster() results.
ConfigResource brokerResource = new ConfigResource(
    ConfigResource.Type.BROKER,
    Integer.toString(brokerId)
);

Map<ConfigResource, Config> brokerConfigs =
    admin.describeConfigs(List.of(brokerResource))
        .all()
        .get(15, TimeUnit.SECONDS);

Config config = brokerConfigs.get(brokerResource);
for (String key : List.of(
        "broker.rack",
        "unclean.leader.election.enable"
)) {
    ConfigEntry entry = config.get(key);
    if (entry != null) {
        System.out.printf("%s=%s source=%s%n",
            key, entry.value(), entry.source());
    }
}
~~~

To read topic configurations, create a `ConfigResource` with `ConfigResource.Type.TOPIC` and the topic name. `describeConfigs()` returns effective configurations along with their sources depending on the API version; some configurations may be sensitive or have their values hidden.

Example reading topic configs:

~~~java
ConfigResource topicResource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    "orders.events"
);

Map<ConfigResource, Config> topicConfigs =
    admin.describeConfigs(List.of(topicResource))
        .all()
        .get(15, TimeUnit.SECONDS);

Config topicConfig = topicConfigs.get(topicResource);
for (String key : List.of(
        "min.insync.replicas",
        "unclean.leader.election.enable"
)) {
    ConfigEntry entry = topicConfig.get(key);
    if (entry != null) {
        System.out.printf("%s=%s source=%s%n",
            key, entry.value(), entry.source());
    }
}
~~~

`default.replication.factor` only affects topics created afterward; changing this value does not automatically change the replica assignments of existing topics. To change the replication factor of an existing topic, plan a separate partition reassignment.

When `broker.rack` is configured per broker, Kafka can use rack-aware replica assignment to spread replicas across different racks. Inspect broker racks and actual replica lists; do not infer rack fault tolerance solely from the replication factor.

## 8. Inspecting replicas and log directory sizes

When you need to know which replicas a broker stores in each log directory, use `describeLogDirs()`:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.DescribeLogDirsResult;
import org.apache.kafka.clients.admin.LogDirDescription;
import org.apache.kafka.clients.admin.ReplicaInfo;
import org.apache.kafka.common.TopicPartition;

DescribeLogDirsResult result =
    admin.describeLogDirs(List.of(brokerId));

Map<Integer, Map<String, LogDirDescription>> descriptions =
    result.allDescriptions().get(20, TimeUnit.SECONDS);

Map<String, LogDirDescription> brokerDirs =
    descriptions.get(brokerId);

for (Map.Entry<String, LogDirDescription> dir : brokerDirs.entrySet()) {
    System.out.println("Log directory: " + dir.getKey());

    for (Map.Entry<TopicPartition, ReplicaInfo> replica
            : dir.getValue().replicaInfos().entrySet()) {
        ReplicaInfo info = replica.getValue();
        System.out.printf(
            "%s size=%d bytes offsetLag=%d%n",
            replica.getKey(),
            info.size(),
            info.offsetLag()
        );
    }
}
~~~

This API shows which replicas reside in which directory, their sizes, and replica offset lag as reported by the broker. It is useful when investigating disk imbalance or problematic log directories.

Each `LogDirDescription` also carries a directory error status. Check the `error` field before treating `replicaInfos` as complete data; an offline directory or I/O error can cause the broker to return an error state instead of a normal replica list.

The `describeLogDirs()` result is a point-in-time snapshot at the moment of the query. Do not confuse `offsetLag` here with consumer lag; this is the replica's lag behind its leader. Consumer lag is the gap between a consumer group's reading progress and the log end offset.

## 9. Checking the KRaft metadata quorum

In KRaft, cluster metadata is stored and synchronized via the controller quorum's metadata log. This is a separate replication/quorum mechanism, distinct from topic data replicas.

To observe the metadata quorum, use the CLI tool:

~~~bash
bin/kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
bin/kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --replication
~~~

The `status` command reports the leader and quorum state; the `replication` command provides metadata log progress for voters/observers depending on the Kafka version.

In supported versions of the Kafka Java Admin API, `describeMetadataQuorum()` provides quorum details such as leader ID/epoch, high watermark, voters, and observers. Check client/broker versions and ACLs before using it.

Do not use topic ISRs to conclude that the metadata quorum is healthy. A cluster can have healthy topic replicas while the KRaft metadata quorum has issues, or vice versa.

## 10. Cross-checking with Kafka CLI

The Admin API fits well when integrating into administrative applications or dashboards. During manual operations, the CLI helps verify results quickly.

### View topic, leader, and replica assignments

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders.events
~~~

Output typically includes Leader, Replicas, and Isr columns for each partition.

### View broker configurations

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 --entity-type brokers --entity-name 1 --describe --all
~~~

### View broker log directories

~~~bash
bin/kafka-log-dirs.sh --bootstrap-server localhost:9092 --describe --broker-list 1
~~~

### View KRaft metadata quorum

~~~bash
bin/kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
~~~

On Windows, use the corresponding `.bat` scripts in `bin/windows`. Some CLI options vary by version; check `--help` for your installed Kafka distribution.

## 11. Error handling when calling the Admin API

| Error | Common cause | Resolution |
|---|---|---|
| `TimeoutException` | Busy broker, slow network, or too-short API timeout | Check broker/network, set a reasonable timeout, and retry with backoff |
| `ClusterAuthorizationException` | Principal lacks permission to describe the cluster | Check cluster ACLs |
| `TopicAuthorizationException` | Principal lacks permission to describe the topic | Check topic ACLs |
| `UnknownTopicOrPartitionException` | Topic does not exist or metadata has not updated | Verify the topic name and topic creation status |
| `LeaderNotAvailableException` | Partition currently has no available leader | Check brokers, controller, and replica state |
| `UnsupportedVersionException` | Client invoked an API unsupported by the broker | Align client/broker versions or use a compatible API |
| `DisconnectException` | Broker connection closed or interrupted | Check listeners, firewall, DNS, and TLS/SASL |

Because the Admin API returns futures, one operation can succeed while another fails. When describing multiple topics or brokers, inspect individual future results or handle exceptions explicitly on aggregate calls.

Required permissions depend on the operation and typically include `DESCRIBE` on the cluster to view cluster info, `DESCRIBE` on topics to describe partitions, and `DESCRIBE_CONFIGS` on brokers/topics to read configurations. `describeLogDirs()` may require cluster describe permissions depending on the environment's ACL policy. Grant least-privilege permissions to administrative principals.

## 12. Workflow for investigating out-of-sync replicas

When detecting under-replicated partitions or offline replicas, follow this sequence:

1. Use `describeCluster()` to confirm active brokers and the current controller.
2. Use `describeTopics()` to see which partitions are missing ISRs, leaders, or have offline replicas.
3. Check `describeConfigs()` for `min.insync.replicas`, `unclean.leader.election.enable`, and `broker.rack`.
4. Use `describeLogDirs()` to inspect log directories and replicas on suspect brokers.
5. Correlate with broker logs, network, disk capacity, and GC pauses.
6. With KRaft, inspect the metadata quorum separately using the corresponding Admin API/CLI.
7. Once the broker recovers, continue monitoring ISRs and under-replicated partitions until replicas catch up.

Do not automatically alter replica assignments just because a replica is temporarily offline. First determine whether the cause is a disconnected broker, disk failure, or slow replica fetching; reassignment does not fix root causes and can add cluster load.

## 13. Integrating AdminClient into an administrative application

An administrative service can periodically capture cluster snapshots to display:

- Cluster ID and controller.
- Broker count, broker IDs, and racks.
- Topic and partition counts.
- Leader distribution per broker.
- Total replicas, ISRs, and offline replicas.
- Counts of under-replicated partitions and leaderless partitions.
- Key replication configurations.

When computing leader distribution, count partitions by `leader().id()`; when computing replica distribution, count each broker appearing in `replicas()`. Do not count `isr()` in place of replica assignment, because the ISR is only the subset currently in sync.

`AdminClient` is suited for snapshot queries and on-demand administrative tasks. For high-frequency continuous monitoring, combine broker metrics, JMX/Prometheus exporters, and logs; avoid tight Admin API polling loops that add load to the coordinator/brokers.

## 14. Self-check questions

1. What information does `describeCluster()` provide? Why can the controller ID change?
2. Distinguish `replicas()`, `isr()`, and `offlineReplicas()` in `TopicPartitionInfo`.
3. A partition has 3 assigned replicas but only 2 ISRs. What is the partition's state?
4. `min.insync.replicas=2`, ISR drops to 1, and a producer uses `acks=all`. What can happen?
5. Why does `default.replication.factor` not automatically change existing topics?
6. `describeLogDirs()` reports replica offset lag; how does it differ from consumer lag?
7. In KRaft, how does the metadata quorum differ from topic replicas?

## Conclusion

`AdminClient` provides structured APIs to describe clusters, brokers, and replica distributions. `describeCluster()` reports the cluster ID, brokers, and controller; `describeTopics()` reports leaders, replica assignments, ISRs, and offline replicas; `describeConfigs()` helps clarify replication thresholds; and `describeLogDirs()` reveals which replicas reside in which log directories.

In operations, combine broker state, leader distribution, ISRs, offline replicas, `min.insync.replicas`, and KRaft metadata quorum status. The Admin API supplies snapshots for investigation and dashboard integration, while broker metrics and the CLI provide time-series visibility and incident verification.
