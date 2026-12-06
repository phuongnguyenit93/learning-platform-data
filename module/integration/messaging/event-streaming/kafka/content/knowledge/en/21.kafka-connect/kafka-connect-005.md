# Internal Topics Storing Configs, Offsets, and Status

## Kafka Connect Distributed needs to store state in Kafka

Kafka Connect has two common execution modes: **standalone** and **distributed**. Standalone workers typically store configurations/offsets using files and fit simple jobs or testing. Distributed workers coordinate into a cluster, can run across multiple machines, and automatically assign connectors/tasks when workers join or leave.

So that multiple workers can recover and manage a cluster together, Kafka Connect Distributed stores operational metadata in three internal topics:

- **Config topic** (`config.storage.topic`): stores connector and task configurations.
- **Offset topic** (`offset.storage.topic`): stores source offsets recorded by source connectors.
- **Status topic** (`status.storage.topic`): stores connector, task, and worker statuses.

These three topics are not business event topics. They are the foundation that lets the Connect cluster recover configurations, resume source connectors from saved positions, and track status after worker restarts. Misconfiguring partitions, replication, or cleanup policies can prevent the cluster from starting properly, break recovery, or cause connectors to restart from an unwanted position.

## 1. Roles of the three internal topics

### 1.1 Config topic: connector and task configurations

The config topic is declared by `config.storage.topic`. Kafka Connect writes connector and task configurations here so every worker in the same cluster can read the same configuration state.

The config topic must have **exactly one partition**. Configuration update order matters: workers must observe the same sequence of configuration changes in a consistent order. Therefore, do not increase the partition count of the config topic and do not use this topic for business data.

This topic must have log compaction enabled. When a connector configuration is updated, the new value replaces the old state by key; compaction retains the latest value per key and periodically cleans up older versions.

### 1.2 Offset topic: reading position of source connectors

The offset topic is declared by `offset.storage.topic`. It stores offsets recorded by **source connectors** as they read data from external systems and publish records to Kafka.

For example, a source connector reads the `orders` table from a database. After emitting corresponding changes into Kafka, the connector records the read position such as log sequence, binlog position, timestamp, or source partition key depending on the connector. When a task restarts or moves to another worker, Connect can retrieve the source offset from this topic to resume.

The offset topic has multiple partitions to distribute offset keys across many connectors/source partitions. This topic also needs log compaction to retain the latest offset state per key.

**Note on sink connectors:** sink connectors read data from Kafka topics. Sink connector consumer progress is managed as a Kafka consumer group and stored in `__consumer_offsets` by `group.id`; `offset.storage.topic` primarily stores source offsets of source connectors. Do not confuse these two offset types.

### 1.3 Status topic: connector and task statuses

The status topic is declared by `status.storage.topic`. It stores operational state such as whether a connector is running or paused, tasks are initialized, tasks have failed, or which worker owns a task.

Workers use this state to observe and coordinate connector/task management in the cluster. The status topic typically has multiple partitions to distribute data and also requires log compaction to retain the latest status per key.

The status topic helps Connect recover coordination state, but it does not replace a monitoring system. You still need to monitor the REST API, worker logs, task metrics, connector errors, and partition/replica health of internal topics.

### 1.4 Comparison table

| Topic | Worker property | Stored data | Partitions | Cleanup policy |
|---|---|---|---:|---|
| Config | `config.storage.topic` | Connector/task configurations | Exactly 1 | `compact` |
| Offset | `offset.storage.topic` | Connector source offsets | Multiple partitions | `compact` |
| Status | `status.storage.topic` | Connector/task/worker statuses | Multiple partitions | `compact` |

All three topics should have strong enough replication to tolerate broker failures. Production environments commonly use replication factor 3 when the cluster has enough brokers, while also considering an appropriate `min.insync.replicas` matching durability policies.

## 2. Why must internal topics use log compaction?

### 2.1 They store latest state, not event history

Configs, source offsets, and statuses are key-value data representing current state. For example, a connector's config may be updated many times; Connect needs the latest configuration value to recover, not a replay of every old version like a business event stream.

Log compaction retains the latest record per key after compaction runs. Older records may remain temporarily until the cleaner processes segments. Thus, compaction does not delete records immediately and does not guarantee the log holds strictly one record per key at every instant.

### 2.2 Tombstones represent key deletion

In a compacted topic, a record with a key and a `null` value is called a tombstone. A tombstone marks a key as deleted and is retained for a period according to `delete.retention.ms`, after which it can be removed during log compaction.

Kafka Connect uses key-value and tombstone semantics to manage state updates and deletions. Do not manually send records to internal topics or delete tombstones; doing so can cause workers to recover incorrect state.

### 2.3 Do not use `delete` as the sole cleanup policy

If config/offset/status topics only use `cleanup.policy=delete`, Kafka can purge old segments based on retention without keeping the full latest state per key. Newly started workers might fail to recover required configurations or offsets.

For these internal topics, the cleanup policy must include `compact`. Typically `cleanup.policy=compact` is used; do not arbitrarily add `delete` without understanding its impact on state data and Connect version requirements.

## 3. Partition count and replication factor

### 3.1 Config topic has only one partition

The config topic must have one partition to preserve the ordering of configuration updates. If the topic was created with multiple partitions, simply changing `config.storage.topic` in the worker is not enough to keep using it; you must create a properly configured cluster/internal topic set and migrate following supported procedures.

Do not increase the partition count of the config topic after it is in use. This is a structural requirement, not an ordinary tuning parameter.

### 3.2 Offset topic has multiple partitions

The offset topic needs multiple partitions to distribute source connector offsets. The partition count is configured via `offset.storage.partitions` when workers auto-create the topic, or set beforehand prior to starting the cluster.

Choose the partition count based on the number of connectors/source partitions, offset update throughput, and broker capacity. More importantly, **do not change the partition count of the offset topic once it contains data**. Kafka distributes keys to partitions based on hashing and partition count; when the partition count changes, keys can map to different partitions, causing Connect to miss old offsets and potentially start source connectors from the wrong or default position.

If you need more capacity, evaluate a migration procedure to a new set of internal topics per your Kafka Connect version's documentation, back up/reconcile source offsets, and test recovery before switching production.

### 3.3 Status topic also has multiple partitions

The status topic has multiple partitions to distribute connector/task status. Partition count is configured via `status.storage.partitions`. Choose a partition count suited to cluster scale and task count; do not use it as a substitute for the single-partition config topic.

Avoid arbitrarily changing the partition count of any internal topic after Connect is active. For the status topic, check your running version's requirements and behavior before changing it; prefer planning from cluster creation.

### 3.4 Replication factor

Each internal topic should have a replication factor sufficient to tolerate broker failures. A common production setup is RF=3 if the cluster has at least three brokers. You can set `min.insync.replicas=2` when RF=3 to require at least two replicas in ISR for writes requiring `acks=all`.

The replication factor must not exceed the number of brokers capable of hosting replicas. If a cluster has only two brokers and is configured with RF=3, topic creation can fail or the topic will not reach the desired state. Avoid using RF=1 for critical state data in production if broker fault tolerance is needed.

## 4. Distributed worker configuration

### 4.1 Three internal topics must be uniform across workers

Workers belonging to the same Connect cluster must use the same:

- `group.id`
- `config.storage.topic`
- `offset.storage.topic`
- `status.storage.topic`

Example worker configuration:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092

# All workers in the same Connect cluster share the same group ID
group.id=connect-prod-a

# Three internal topics for this cluster
config.storage.topic=connect-prod-a-configs
offset.storage.topic=connect-prod-a-offsets
status.storage.topic=connect-prod-a-status

# Replication for internal topics
config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3

# Partition counts for offset and status topics
offset.storage.partitions=25
status.storage.partitions=5

key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=false
value.converter.schemas.enable=false
plugin.path=/opt/kafka/plugins
```

The values `25` and `5` are configuration examples, not fixed requirements for every cluster. Choose partition counts based on scale and deployment version. Every worker in the same cluster must use the exact same set of values.

### 4.2 Do not share internal topics between Connect clusters

Two independent Connect clusters must never share config/offset/status topics. Sharing them can cause connector/task states and source offsets to collide, or workers in one cluster to read state belonging to the other cluster.

Each cluster should have its own group ID and three dedicated internal topics, for example:

| Cluster | `group.id` | Config topic | Offset topic | Status topic |
|---|---|---|---|---|
| Production A | `connect-prod-a` | `connect-prod-a-configs` | `connect-prod-a-offsets` | `connect-prod-a-status` |
| Production B | `connect-prod-b` | `connect-prod-b-configs` | `connect-prod-b-offsets` | `connect-prod-b-status` |
| Staging | `connect-staging` | `connect-staging-configs` | `connect-staging-offsets` | `connect-staging-status` |

Do not just change `group.id` while keeping the same three topics. The set of internal topics is part of the Connect cluster's identity and durable state.

### 4.3 Every worker must have compatible configurations

When adding a new worker, verify bootstrap servers, group ID, internal topic names, converters, plugin path, and security properties. If one worker uses different topics or incompatible converter/plugin settings, connectors may fail to recover properly or tasks may fail when moved to that worker.

`plugin.path` must contain the same compatible set of plugins/connector versions on every worker. Internal topics store connector configurations, not plugin binaries; new workers must still have the corresponding plugins installed.

## 5. Pre-creating internal topics

In production, pre-create the three topics to control partition counts, replication factors, and cleanup policies. This helps catch misconfigurations before workers start.

Example for a cluster with at least three brokers, RF=3, min ISR=2:

```bash
# Config topic: must have exactly one partition
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-prod-a-configs \
  --partitions 1 --replication-factor 3 \
  --config cleanup.policy=compact \
  --config min.insync.replicas=2

# Offset topic: multiple partitions, compacted
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-prod-a-offsets \
  --partitions 25 --replication-factor 3 \
  --config cleanup.policy=compact \
  --config min.insync.replicas=2

# Status topic: multiple partitions, compacted
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic connect-prod-a-status \
  --partitions 5 --replication-factor 3 \
  --config cleanup.policy=compact \
  --config min.insync.replicas=2
```

Topic names and partition counts must match worker properties. If topics are pre-created, the actual replication factor and partition count of the topic take effect; `*.replication.factor` properties are primarily used when workers auto-create internal topics.

If the cluster does not have enough brokers, adjust RF and min ISR according to actual durability policies. Do not copy RF=3 verbatim into a single-broker environment.

### 5.1 Verifying topics after creation

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic connect-prod-a-configs

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic connect-prod-a-offsets

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic connect-prod-a-status
```

Verify:

- Config topic has exactly one partition.
- Offset/status topics have the exact configured partition counts.
- Replication factor matches the target.
- Every partition has a leader and enough replicas in ISR.
- There are no offline partitions or prolonged under-replicated partitions.

Check cleanup policy using config describe:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name connect-prod-a-configs --describe
```

Repeat for offset and status topics. All three must have `cleanup.policy=compact`.

## 6. How Connect uses internal topics in operations

### 6.1 When creating or updating a connector

When an operator creates a connector via the REST API, the Connect worker validates the config, writes it to the config topic, and coordinates with other workers to create/reconfigure tasks. Workers watch config changes to converge on the cluster state.

If the config topic is unavailable or unwritable, creating/updating connectors can fail. If the config topic is lost or has the wrong cleanup policy, the cluster may fail to recover the right configs after a restart.

### 6.2 When a source connector reads an external system

A source connector reads data from a source system and creates Kafka records. The connector stores source offsets so subsequent runs continue from the processed position. Offsets are written to the offset topic under a key representing the connector and source partition.

If the offset topic is lost, loses data, or changes partition count so keys map to different partitions, the source connector may fail to find its old checkpoint. Subsequent behavior depends on the connector: it might re-read large amounts of data, start from a default position, or require manual offset reconfiguration. Protecting the offset topic is therefore essential to avoid duplicating or missing source data.

### 6.3 When a sink connector writes to a destination system

A sink connector reads Kafka topics and writes to a database, object store, or API. The Kafka consumer group stores sink reading progress in `__consumer_offsets`, not Connect's source `offset.storage.topic`.

If a sink task moves workers or restarts, it continues from the consumer group offset. Side effects in the destination system still require idempotency or upsert/deduplication mechanisms because records may be re-read depending on commit timing and errors.

### 6.4 When a worker restarts or leaves the cluster

Workers in the same group share state via internal topics. When a worker stops, tasks can be reassigned to another worker. The new worker reads config and status to know which connectors/tasks to restore, and source connectors read saved source offsets to resume.

Recovery is only as reliable as the replication, ISR, and retention/compaction of the three internal topics. If the broker holding the sole replica of an internal partition is lost, Connect may be unable to access the corresponding state.

## 7. Security and ACLs for internal topics

Connect workers need permission to read/write internal topics and join consumer groups. If workers auto-create topics, they also need topic creation permissions per cluster policy. In production environments, you can pre-create topics via a platform workflow and grant only the necessary usage permissions to Connect workers.

Permissions typically needing review:

- `READ`, `WRITE`, and `DESCRIBE` on config, offset, and status topics as needed by worker operations.
- `READ`/`WRITE` on business topics depending on source/sink connectors.
- Group permissions matching the Connect worker `group.id` and sink connector consumer groups.
- `CREATE` if workers are allowed to auto-create internal topics or connector topics.

Exact permissions depend on the authorizer, connector, and deployment model. Apply least-privilege ACLs, separate principals for Connect workers from business applications, enable TLS/SASL, and avoid granting superuser to workers unless necessary.

## 8. Monitoring internal topics

### 8.1 Kafka-level health

Monitor for all three topics:

- Whether partitions have leaders.
- ISR count and under-replicated partitions.
- Offline partitions.
- Bytes in/out and log size.
- Request latency, disk usage, and broker availability.
- Authorization errors or worker produce/fetch errors.

The offset topic can see steady write throughput as source connectors update checkpoints. The config topic usually has lower write rates but is critical during connector updates. The status topic fluctuates when tasks restart, rebalance, or change state.

### 8.2 Connect-level health

Monitor Connect's REST API to check connector/task statuses:

```bash
curl http://connect-1:8083/connectors

curl http://connect-1:8083/connectors/orders-source/status
```

The REST API reports whether connectors/tasks are `RUNNING`, `PAUSED`, `FAILED`, or version-specific states. Combine this with worker logs and metrics to distinguish connector errors, task errors, internal topic errors, and downstream errors.

### 8.3 Do not delete internal topics to "reset" a connector

Deleting the config topic, offset topic, or status topic is not a normal way to restart a connector. Doing so can wipe cluster configurations, checkpoints, and state. To reset source offsets, use an offset management mechanism supported by the connector or a specific administrative procedure; to remove a connector, use the REST API or Connect administration tools.

## 9. Common configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Config topic has more than one partition | Violates Connect's config ordering requirement | Create a new config topic with exactly one partition and migrate via procedure |
| Internal topic lacks compaction | Latest state may be deleted by retention | Set `cleanup.policy=compact` |
| Offset topic has too few partitions | Increases load on a few partitions, limits scaling | Pick an appropriate partition count from the start |
| Increasing offset topic partition count after use | Keys may map to different partitions; Connect cannot find old offsets | Do not resize directly; plan a migration |
| RF larger than broker count | Topic fails to create or fails to reach desired replica assignment | Choose RF matching broker count and durability |
| Workers in same cluster use different topics/groups | Workers fail to share state properly | Synchronize group ID and all three topics across every worker |
| Two Connect clusters share internal topics | States and offsets can collide | Use dedicated topic sets per cluster |
| Deleting internal topics to reset | Loss of configs, offsets, or state | Use REST/API offset management appropriately |
| Confusing sink offsets with source offsets | Resetting the wrong topic, hard consumer recovery | Sinks use `__consumer_offsets`; sources use the offset storage topic |
| New worker missing plugins | Tasks fail when moved to the new worker | Synchronize plugins/versions across every worker |

## 10. Deploying a new Connect cluster

1. Define an independent Connect cluster and assign a dedicated `group.id`.
2. Choose distinct names for the cluster's config, offset, and status topics.
3. Choose partition counts: config strictly 1; offset/status based on scale and workload.
4. Choose replication factor based on broker count and durability target.
5. Pre-create the three topics with `cleanup.policy=compact` and appropriate min ISR.
6. Describe topics to verify partitions, replicas, ISR, and cleanup policy.
7. Configure all workers to use the same group ID and three topics.
8. Synchronize plugins, converters, TLS/SASL, and ACLs across all workers.
9. Start workers, check the REST API and logs to confirm cluster formation.
10. Create a test connector, restart one worker, and verify connector/task recovery.
11. Verify source offsets resume at the right position; check sink consumer group offsets separately.
12. Set up alerts for internal topic health and connector/task failures.

## 11. Production checklist

- Each Connect cluster has its own `group.id` and three dedicated internal topics.
- Config topic has exactly one partition.
- Offset/status topics have appropriate partition counts finalized before production.
- All three topics use `cleanup.policy=compact`.
- Replication factor and `min.insync.replicas` meet fault-tolerance targets.
- Every partition has a leader and healthy ISR.
- Worker properties are consistent across all workers.
- Never alter partition counts of config/offset topics once populated with data.
- Plugins and converters are compatible across all workers.
- Least-privilege ACLs for internal topics, groups, and business topics.
- Source offsets are protected; sink group offsets are monitored in `__consumer_offsets`.
- Backups/recovery procedures exist for connector configs and source offsets.
- Worker restarts, broker failovers, and task reassignments have been tested.

## Conclusion

Kafka Connect Distributed uses three internal topics to share state among workers: the config topic stores connector/task configurations, the offset topic stores source offsets, and the status topic stores connector/task/worker statuses. All three require log compaction and appropriate replication. The config topic must have exactly one partition; the offset topic has multiple partitions, but its partition count should not be changed once used because offset keys may map to different partitions.

When deploying Kafka Connect, create a dedicated set of internal topics for each cluster, finalize partitions/replication upfront, synchronize worker properties, check ACLs, and monitor ISR. Always distinguish source offsets in the Connect offset topic from sink consumer offsets in `__consumer_offsets`. Properly protecting these three internal topics is essential for the cluster to recover configurations, resume source connectors, and coordinate tasks reliably after restarts or broker failures.
