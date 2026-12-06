# Creating Topics and Inspecting Metadata with Command-Line Tools

A topic is where Kafka stores a stream of records. Before producers send events or consumers read data, operators typically need to create a topic with an appropriate partition count and replication factor, then inspect metadata to confirm the topic was created properly.

In this lab, you use the command-line tools bundled with the Apache Kafka distribution. The commands use `--bootstrap-server`, which fits modern Kafka clusters running KRaft. You will create the `orders` topic, inspect partition counts, leaders, replicas, and ISRs, and read topic configurations.

## 1. Preparing to Connect to the Kafka Cluster

Assume Kafka is running on the local machine and a broker is reachable at `localhost:9092`. If your cluster uses another address, replace this value in the commands below with a reachable bootstrap server.

`--bootstrap-server` only needs one or a few broker addresses for the client to initiate a connection and fetch cluster metadata. After connecting, the Kafka client discovers the required brokers and partition leaders. This does not have to be an exhaustive list of every broker in the cluster.

Open a terminal in the Kafka installation directory or use the full path to the `bin` directory:

**Linux/macOS:**

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
```

**Windows PowerShell:**

```powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --list
```

If the command succeeds, the tool returns the list of existing topics; an empty list can also be valid when the cluster has no user-created topics yet. If the connection fails, verify the broker has started, check listener addresses and ports, firewalls, and the advertised listener configuration the client needs to reach.

For clusters with authentication or TLS, pass a client configuration file via `--command-config`, for example:

```bash
bin/kafka-topics.sh --bootstrap-server kafka.example.internal:9093 \
  --command-config client.properties --list
```

The `client.properties` file must contain security settings appropriate for the cluster, such as the security protocol, SASL mechanism, or truststore. Never put passwords directly into shell history or share configuration files containing secrets.

## 2. Creating a Topic

Create the `orders` topic with three partitions and a replication factor of one:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic orders \
  --partitions 3 \
  --replication-factor 1
```

On Windows, replace `bin/kafka-topics.sh` with `bin\windows\kafka-topics.bat`, and you can write the command on one line in PowerShell:

```powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --if-not-exists --topic orders --partitions 3 --replication-factor 1
```

Option meanings:

| Option | Meaning |
|---|---|
| `--bootstrap-server` | Broker address used to initiate connection and query metadata |
| `--create` | Requests topic creation |
| `--if-not-exists` | Does not fail solely because the topic already exists; does not automatically update an existing topic's configuration |
| `--topic orders` | Name of the topic to create |
| `--partitions 3` | Creates three partitions: 0, 1, and 2 |
| `--replication-factor 1` | Each partition has one copy |

The replication factor must be less than or equal to the number of brokers eligible to host replicas in the cluster. The configuration above fits a practice cluster with only one broker. In a three-broker cluster, you can use a replication factor of three so each partition has three copies across different brokers:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic payments \
  --partitions 6 \
  --replication-factor 3
```

The second example only succeeds when the cluster has enough eligible brokers and can place replicas as requested. Increasing the replication factor improves data fault tolerance, but also increases storage usage and replication traffic. A replication factor of one provides no backup copy if the single broker fails.

### Choosing the Partition Count

A partition is the unit of storage and parallel processing for a topic. Partition count affects consumer group scalability and load distribution. Within a consumer group, at any point in time, each partition is assigned to at most one consumer in that group; therefore, useful consumer parallelism is bounded by the number of assigned partitions.

Do not choose the partition count based solely on the expected number of consumers. Consider target throughput, record size, broker count, disk capacity, open file and metadata overhead, key selection strategy, and growth capacity. Too many partitions can increase operational overhead as well as recovery or rebalance times.

## 3. Listing and Describing Topics

List topics in the cluster:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
```

Inspect metadata of the newly created topic:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
```

The output usually includes a topic summary line and one line per partition. Example illustration on a single-broker cluster:

```text
Topic: orders  TopicId: ...  PartitionCount: 3  ReplicationFactor: 1  Configs: ...
  Topic: orders  Partition: 0  Leader: 1  Replicas: 1  Isr: 1
  Topic: orders  Partition: 1  Leader: 1  Replicas: 1  Isr: 1
  Topic: orders  Partition: 2  Leader: 1  Replicas: 1  Isr: 1
```

Topic ID is the topic's internal identifier; the actual value is generated by the cluster. Broker ID `1` in the example is also illustrative, not a mandatory ID for every cluster.

Key fields:

| Field | How to Read |
|---|---|
| `Topic` | Topic name |
| `TopicId` | Unique identifier of the topic within the cluster |
| `PartitionCount` | Total number of partitions in the topic |
| `ReplicationFactor` | Configured number of replicas per partition |
| `Partition` | Partition ID; normally starts at 0 |
| `Leader` | Broker currently serving as the partition leader; clients send write and read requests to the leader per the Kafka protocol |
| `Replicas` | List of brokers assigned to store replicas of the partition |
| `Isr` | List of replicas currently in In-Sync Replicas, meaning replicas keeping up with the leader according to Kafka's sync criteria |

The leader is the primary coordinator for the partition. Follower replicas fetch data from the leader. The ISR represents replicas sufficiently in sync to be considered in durability decisions and leader elections. When all replicas are healthy, the `Isr` list normally contains all brokers in `Replicas`.

If `Replicas` lists three brokers but `Isr` has only two, one replica may be lagging or unavailable. If `Leader` shows `-1`, the partition currently has no available leader. Check broker status, broker logs, inter-broker connectivity, and replication health before putting the topic into service.

## 4. Checking Replica Status

You can ask the tool to show only partitions missing in-sync replicas:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --under-replicated-partitions
```

To find partitions without an available leader:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --unavailable-partitions
```

These two queries are useful during cluster health checks. If no output is returned, no partitions matched the filter at query time. On a single-broker cluster with a replication factor of one, having one broker in `Isr` only confirms that the single replica is in sync; it does not prove broker fault tolerance.

## 5. Reading Topic Configurations

Metadata describes partitions and replicas. Topic configurations such as retention duration or cleanup policy are queried separately with `kafka-configs`:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
```

This command displays configurations set specifically on the topic. Some settings may not appear because the topic inherits broker defaults. To determine an effective value, consider both topic-level overrides and corresponding broker defaults.

For example, set the topic's retention period to seven days:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config retention.ms=604800000
```

Read the configuration back to verify:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
```

`retention.ms` controls how long records are retained under the topic's retention policy; it is not a guarantee that data is deleted at the exact instant seven days elapse. Segment cleanup runs periodically and depends on broker storage conditions. Do not set a low retention in environments with long-term retention requirements without confirming the impact.

## 6. Increasing Partition Count When Needed

Kafka allows increasing a topic's partition count using the alter command:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --alter --topic orders --partitions 6
```

The new value must be greater than the current partition count. This command increases partitions to six; it cannot be used to reduce partition count. Increasing partitions also does not automatically redistribute existing records into the new partitions.

If an application uses keys to select partitions, changing the partition count can change the target partition for a key when the producer recalculates the mapping. This affects the relative ordering of events with the same key across the change boundary. Assess the impact on ordering, consumers, and data before increasing partitions on an active topic.

## 7. Topic Metadata in a KRaft Cluster

In KRaft mode, Kafka uses a controller quorum to manage cluster metadata instead of ZooKeeper. `kafka-topics --describe` queries topic metadata through brokers; operators do not need to pass a ZooKeeper address for the commands in this lesson.

If you need to inspect the KRaft metadata quorum status specifically, you can use `kafka-metadata-quorum` in supported Kafka versions:

```bash
bin/kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
```

This command provides metadata quorum state, such as the leader and voter synchronization details. This is the state of the KRaft metadata management layer, distinct from topic partition metadata displayed by `kafka-topics --describe`. If your Kafka version does not provide this tool or syntax, consult the documentation for that exact version.

## 8. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| `Connection to node ... could not be established` or timeout | Broker not running, wrong address/port, or unreachable listener | Check the broker process, listeners, advertised listeners, firewall, and network connectivity |
| `TopicExistsException` | A topic with the same name already exists | Use `--list` and `--describe`; verify whether the existing topic has the desired configuration |
| `InvalidReplicationFactorException` | Replication factor exceeds the number of brokers eligible to hold replicas | Check the number of active brokers and reduce the replication factor for small practice environments |
| `TopicAuthorizationException` or authorization error | Principal lacks permission to create or describe topics | Check ACLs/authorization policies and the client configuration file |
| Partition has no leader or ISR is missing replicas | Broker failure, lagging replica, or lost connectivity | Check broker status, logs, network, and replica synchronization progress |
| Topic exists without the configuration specified in the create command | `--if-not-exists` was used; the command does not update existing topics | Use `kafka-configs --describe` and intentionally update via `--alter` |

When working with an authenticated cluster, keep `--command-config client.properties` on the corresponding commands. If one broker in the bootstrap list is reachable while brokers advertised via metadata are not, check `advertised.listeners`; this is a common issue when running Kafka in containers or virtual machines.

## 9. Hands-On Exercise and Completion Criteria

Perform the following operations in order on your Kafka cluster:

1. Connect via `--bootstrap-server` and list existing topics.
2. Create topic `orders` with three partitions. Use a replication factor appropriate for the number of brokers in the cluster.
3. Run `--describe --topic orders` and record `TopicId`, `PartitionCount`, `ReplicationFactor`, `Leader`, `Replicas`, and `Isr`.
4. Run `--describe --under-replicated-partitions` and `--describe --unavailable-partitions`; explain the results.
5. Use `kafka-configs --describe` to inspect topic settings. Set `retention.ms` in your practice environment and read it back to confirm.
6. If the environment allows, increase the partition count and describe what changed in metadata.
7. If the cluster runs KRaft and the version supports it, inspect the metadata quorum with `kafka-metadata-quorum --describe --status`.

You have completed this lesson when you can create topics via CLI, explain partition counts and replication factors, correctly read leader/replicas/ISR in describe output, distinguish topic metadata from KRaft quorum metadata, and verify topic configuration after changes.

The commands in this lesson use modern Kafka CLI syntax. Option names, outputs, and available tools can vary by version; when results differ from the examples, rely on `--help` and the documentation for the exact Apache Kafka distribution you are running.
