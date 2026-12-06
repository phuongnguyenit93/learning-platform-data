# Static, Dynamic Broker Configuration, and Topic-Level Overrides

## Lesson Objectives

Kafka has multiple layers of configuration: broker properties declared in the configuration file at startup, dynamic broker config changed while the cluster is running, and per-topic configurations. These three layers have different scopes, storage mechanisms, precedence orders, and operational impacts. Without understanding precedence, an operator may edit `server.properties` without the effective value changing, or set a topic override that causes a topic to continue differing from the broker default.

After this lesson, you will be able to:

- Distinguish between static broker config, dynamic broker config, and topic-level config.
- Understand cluster defaults, per-broker overrides, and per-topic overrides.
- Read the effective configuration source using `kafka-configs.sh`.
- Change dynamic config without restarting brokers when the property supports dynamic updates.
- Identify which configurations require a rolling restart.
- Create, modify, delete, and roll back topic configs safely.
- Understand precedence across configuration files, dynamic overrides, and topic overrides.
- Use the Admin API to read and update configurations in Java.
- Manage ACLs, audits, change records, and production operational workflows.
- Avoid common mistakes when tuning retention, replication, min ISR, and message limits.

## 1. Three Configuration Scopes in Kafka

Kafka can receive configurations from broker files, dynamic cluster metadata, and topic metadata. A more specific scope can generally override default values at a broader scope.

```text
                 Kafka cluster
                       |
           +-----------+-----------+
           |                       |
           v                       v
   Static broker config     Dynamic broker config
   server.properties        (cluster default / per broker)
           |                       |
           +-----------+-----------+
                       |
               Effective broker config
                       |
             +---------+---------+
             |                   |
             v                   v
          Topic A             Topic B
       Topic overrides     Topic overrides
             |                   |
             v                   v
      Effective config     Effective config
        for Topic A          for Topic B
```

### 1.1. Static broker configuration

Static config is declared in the broker configuration file, usually `server.properties` or a file passed to the startup script. Settings such as listeners, bind addresses, log directories, and certain identity/metadata settings must be read by the broker at startup.

To change a static config, the operator edits the file on the corresponding node and restarts the broker following a rolling procedure. Changing a file on disk does not cause a running process to automatically reload every property.

### 1.2. Dynamic broker configuration

Dynamic config is updated while the cluster is running using administrative tools such as `kafka-configs.sh` or the Admin API. Kafka stores these overrides in cluster metadata and applies them to brokers according to the configuration scope. Supported dynamic configs can be changed without restarting the broker.

Dynamic config can be:

- **Cluster default:** a dynamic default value applied to brokers that do not have their own override.
- **Per-broker override:** a value specific to a single broker.

Not every broker property supports dynamic updates. Kafka publishes the update mode for each property in the broker config reference for the version in use.

### 1.3. Topic-level configuration

Topic config overrides certain broker default values for a specific topic. For example, topic A retains data for 30 days, while topic B retains it for only 3 days; both topics still run on the same cluster and share broker defaults for properties without overrides.

Topic config is typically managed with `kafka-configs.sh --entity-type topics` or the Admin API. Changing topic config does not require restarting brokers, though the data effects may take place gradually according to segment/retention/compaction cycles.

## 2. How Effective Configuration Is Selected

### 2.1. Broker config precedence

For broker properties that support dynamic cluster defaults and per-broker overrides, the precedence order is typically:

1. Dynamic per-broker override for that broker.
2. Dynamic cluster default if the broker does not have its own override.
3. Static value in the broker configuration file.
4. Kafka default value if no value is declared.

Example:

| Source | A property with update mode `per-broker-cluster-wide` |
|---|---:|
| Kafka default | 7 units |
| Static in `server.properties` | 4 units |
| Dynamic cluster default | 3 units |
| Dynamic override on broker 2 | 2 units |

Result:

- Broker 1 and broker 3 use 3 units.
- Broker 2 uses 2 units.

The example only illustrates precedence; confirm that the specific property has an appropriate update mode in the running Kafka version.

### 2.2. Topic config precedence

For properties that support topic overrides, the topic-level override value is used for that topic. If a topic has no override, Kafka uses the corresponding broker-level default/effective config.

Example:

| Scope | `retention.ms` |
|---|---:|
| Broker effective default | 7 days |
| Topic `orders` override | 30 days |
| Topic `telemetry` override | 2 days |
| Topic `audit` without override | Uses broker default 7 days |

A topic override does not change the broker default and does not affect other topics.

### 2.3. Not every broker property has a topic equivalent

Some properties only make sense at the broker level, such as listeners, thread pools, networking, log directories, or controller settings. You cannot create topic overrides for them.

Conversely, topic configs such as `retention.ms`, `cleanup.policy`, or `max.message.bytes` are scoped specifically to the topic's log. Read the config reference to see which scopes a property supports.

## 3. Static Config: Declaring in `server.properties`

### 3.1. Broker configuration example

```properties
node.id=1
listeners=PLAINTEXT://0.0.0.0:9092
advertised.listeners=PLAINTEXT://broker-1.internal:9092
log.dirs=/var/lib/kafka/data

num.network.threads=3
num.io.threads=8
socket.send.buffer.bytes=102400
socket.receive.buffer.bytes=102400

log.retention.ms=604800000
log.segment.bytes=1073741824
min.insync.replicas=2
```

This is an excerpt of a few properties, not a complete KRaft startup file. `node.id` is used in KRaft; legacy ZooKeeper clusters use `broker.id`. KRaft configurations also require appropriate role/controller properties. Do not copy this snippet verbatim to a production cluster.

### 3.2. Properties that usually require a restart

Properties that configure the process or startup infrastructure usually require a restart to take effect, for example:

- `log.dirs` or broker storage layout.
- `process.roles`, `node.id`, and certain KRaft bootstrap/controller settings depending on version.
- JVM options such as heap, GC, Java agents, and system properties.
- Properties marked `read-only` or startup-only in the config reference.

`listeners`, `advertised.listeners`, and certain listener/security settings may support dynamic updates depending on the Kafka version and listener type. Do not classify them as static solely by name; check the update mode and listener-change procedure for the exact release.

### 3.3. Procedure for modifying static config

1. Identify the property and its update mode for your Kafka version.
2. Identify the affected brokers/nodes and listener/storage dependencies.
3. Save the current configuration and record the new value.
4. Check syntax, paths, filesystem permissions, ports, and connectivity.
5. Choose one broker to roll out first if the change allows a rolling restart.
6. Restart the broker per cluster procedure, maintaining sufficient replicas/ISR and controller quorum.
7. Verify the broker returns, partition leaders/replicas are healthy, and clients can connect.
8. Repeat with the next broker.
9. Check effective config and metrics after the rollout.

Do not restart all brokers simultaneously just to change a property. For controller-only nodes or KRaft metadata/bootstrap changes, follow the dedicated upgrade/maintenance procedure for that Kafka version.

## 4. Dynamic Broker Config

### 4.1. Why use dynamic config?

Dynamic config allows changing supported properties without restarting brokers. This is useful when adjusting retention defaults, quotas, or certain limits/runtime behaviors while the cluster is serving traffic.

Dynamic config does not mean changes are risk-free. Some values can immediately affect throughput, disk usage, request admission, or replication. You must measure, roll out within a controlled scope, and have a rollback plan.

### 4.2. Dynamic cluster default

Cluster defaults apply to brokers without a per-broker override, for properties that support cluster-wide dynamic config. Example of setting a dynamic retention default:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-default \
  --alter --add-config log.retention.ms=604800000
```

The command above illustrates cluster default syntax. Before running it, confirm that `log.retention.ms` supports dynamic updates on the deployed version and that the value fits the storage policy.

Read it back:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-default --describe
```

### 4.3. Dynamic per-broker override

Set a specific value for a broker whose entity name is the broker ID. `num.io.threads` is an example often supported for per-broker dynamic reconfiguration; confirm the update mode in the exact release before running:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 2 \
  --alter --add-config num.io.threads=12
```

Broker 2 uses 12 I/O threads; other brokers keep their own effective values. This example illustrates per-broker scope—do not use it to change retention. The property must have an update mode that allows per-broker dynamic overrides.

Read it back:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 2 --describe
```

### 4.4. Deleting a per-broker override

To have a broker drop its specific value and use the next configuration layer:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 2 \
  --alter --delete-config num.io.threads
```

Deleting an override does not necessarily return the property to the Kafka default. The broker will use the next configuration layer in precedence, such as the dynamic cluster default if the property supports that scope, the static file value, or the Kafka default.

### 4.5. Deleting a dynamic cluster default

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-default \
  --alter --delete-config log.retention.ms
```

After deletion, a broker uses its per-broker override if one exists; otherwise, it uses the static broker config or the Kafka default.

### 4.6. Where is dynamic config stored?

Dynamic config is cluster metadata, not merely contents inside `server.properties`.

- In KRaft, cluster metadata is managed in the metadata log/quorum.
- In legacy Kafka clusters using ZooKeeper, dynamic broker/topic configs are stored via metadata in ZooKeeper according to that version's mechanism.

Do not directly edit the metadata log or ZooKeeper znodes to change config. Use the CLI/Admin API so Kafka validates, persists, and distributes the change.

## 5. Reading Config Sources and Effective Values

### 5.1. `--describe` and `--all`

Read dynamic broker configs:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 1 --describe
```

Read both default configs and config sources that the CLI supports displaying:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 1 --describe --all
```

Depending on the Kafka version, the output can indicate the config source such as dynamic broker config, dynamic default broker config, static broker config, or default config. This is an important way to know where a value originates.

### 5.2. Distinguishing configured value and effective value

A dynamic override may appear only on broker 2. Broker 1 has no override yet still has an effective value from static config or defaults. When investigating, you need to answer:

- At which scope is the property configured?
- Which value is currently effective on the specific broker?
- Is that value overridden by a higher-precedence scope?
- Does the broker version support dynamic updates for that property?

Do not conclude a broker is using the Kafka default just because `--describe` does not show a dynamic override.

### 5.3. Checking topic configuration

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders --describe
```

View defaults/effective sources as well when supported by the version:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders --describe --all
```

If a topic has no override for `retention.ms`, it uses the corresponding broker default. If `DYNAMIC_TOPIC_CONFIG` is present, the topic-level value is overriding the broader default.

## 6. Topic-Level Configuration

### 6.1. Creating a topic with overrides

Topic config can be set when creating a topic:

```bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic audit-events \
  --partitions 12 --replication-factor 3 \
  --config retention.ms=2592000000 \
  --config cleanup.policy=delete
```

Topic `audit-events` has a 30-day retention in this example. This configuration applies only to that topic; broker defaults remain unchanged.

### 6.2. Changing topic config after creation

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name audit-events \
  --alter --add-config retention.ms=777600000
```

This example changes retention to 9 days. Then verify:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name audit-events --describe
```

### 6.3. Deleting a topic override

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name audit-events \
  --alter --delete-config retention.ms
```

After deletion, the topic reverts to using the broker default for that property. This does not mean old data is restored if a shorter retention previously deleted segments.

### 6.4. Common topic configs

| Property | Meaning | Considerations when changing |
|---|---|---|
| `retention.ms` | Log retention duration by time | Old segments are deleted periodically; not an exact per-record expiration deadline |
| `retention.bytes` | Log size limit per partition | Can delete old segments when threshold is exceeded; understand it is calculated per partition |
| `cleanup.policy` | `delete`, `compact`, or combined | Changes data storage semantics; check consumer/replay contracts |
| `min.insync.replicas` | Minimum ISR for produces with `acks=all` | Increases durability requirement but may reduce write availability |
| `max.message.bytes` | Limit on record batch size accepted for the topic | Producer, broker, and consumer must have compatible size limits |
| `segment.bytes` | Log segment size | Affects segment count, retention granularity, and file count |
| `segment.ms` | Maximum time before rolling a segment by policy | Affects retention/compaction timing |
| `compression.type` | Storage/output codec configured for the topic | Impacts CPU and network/storage; depends on the codec sent by the producer |
| `message.timestamp.type` | Choose CreateTime or LogAppendTime | Affects timestamp semantics and event-time consumers |
| `unclean.leader.election.enable` | Allow an out-of-ISR replica to become leader | Can lose acknowledged data; enable only when trade-offs are understood |

The list of properties supported at topic level and valid values must follow the topic config reference for the exact Kafka version. Not every broker property can be set on a topic.

## 7. Config Design Examples by Workload

### 7.1. Business event topic requiring 30-day retention

Requirements:

- Events need long-term replay.
- Replication factor 3.
- Producers use `acks=all`.
- Require at least two replicas in sync before accepting writes.

Example topic config:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config retention.ms=2592000000,min.insync.replicas=2
```

`min.insync.replicas=2` works together with producer `acks=all`. If ISR drops below two replicas, writes may be rejected rather than accepting lower durability.

### 7.2. Telemetry topic retained for 48 hours

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name telemetry \
  --alter --add-config retention.ms=172800000
```

This topic can use broker defaults for other properties. Before shortening retention, verify consumer outage windows, replay requirements, Connect/Streams lag, and audit policies.

### 7.3. Compacted topic storing latest state per key

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name customer-state \
  --alter --add-config cleanup.policy=compact,delete.retention.ms=86400000
```

This example uses compaction; `delete.retention.ms` is a separate property. If you need to combine `cleanup.policy=compact,delete`, escape the comma in the value according to the `kafka-configs.sh` syntax of your version or use the Admin API so the parser does not misinterpret the comma as a config separator. Compaction retains the latest value per key; delete policy can remove old segments by time. You must understand tombstone semantics, `delete.retention.ms`, min cleanable ratio, and consumer requirements for reading from the beginning.

Do not switch an append-only event log topic to compact solely to save disk if downstream consumers need the full event history.

### 7.4. Larger message limit for one topic

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name media-metadata \
  --alter --add-config max.message.bytes=2097152
```

This example allows batches up to about 2 MiB on the topic. You must align producer limits such as `max.request.size`, broker request limits, and consumer fetch limits (`max.partition.fetch.bytes`, `fetch.max.bytes`) so records can travel end-to-end. Large messages increase memory footprint, latency, retry cost, and head-of-line blocking risk.

## 8. How Broker Defaults and Topic Overrides Interact

Suppose the cluster has broker default `min.insync.replicas=2` and topic `telemetry` has an override of 1:

| Topic | Topic override | Effective value |
|---|---:|---:|
| `orders` | None | 2 |
| `payments` | 3 | 3 |
| `telemetry` | 1 | 1 |

Changing the broker default from 2 to 3 affects topics without overrides. `payments` still uses 3 because its topic override happens to match; `telemetry` still uses 1. Deleting the override on `telemetry` will cause the topic to use the new broker default of 3.

This is why topic configs must be managed as part of the operational contract. Changing a broker default may not affect topics that already have overrides, leading to topics having different semantics even within the same cluster.

## 9. Dynamic Config via the Admin API

The CLI suits manual operations. For automation, you can use the Kafka Admin API to read and update configs.

### 9.1. Reading config in Java

```java
try (Admin admin = Admin.create(Map.of(
        AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092"))) {

    ConfigResource resource = new ConfigResource(
        ConfigResource.Type.TOPIC,
        "orders"
    );

    Config config = admin.describeConfigs(List.of(resource))
        .all()
        .get()
        .get(resource);

    for (ConfigEntry entry : config.entries()) {
        System.out.printf("%s=%s source=%s sensitive=%s%n",
            entry.name(),
            entry.value(),
            entry.source(),
            entry.isSensitive());
    }
}
```

The snippet illustrates reading topic config. For a broker resource, use `ConfigResource.Type.BROKER` and the corresponding broker ID; to read cluster defaults, API/resource support depends on the Kafka client version. Check the API docs before automating.

### 9.2. IncrementalAlterConfigs

The Kafka Admin API supports `incrementalAlterConfigs()` to SET, DELETE, APPEND, or SUBTRACT config entries depending on the property type. Example of setting retention for a topic:

```java
ConfigResource resource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    "orders"
);

Map<ConfigResource, Collection<AlterConfigOp>> changes = Map.of(
    resource,
    List.of(new AlterConfigOp(
        new ConfigEntry("retention.ms", "2592000000"),
        AlterConfigOp.OpType.SET
    ))
);

admin.incrementalAlterConfigs(changes).all().get();
```

`SET` changes the override value. `DELETE` removes the override to fall back to the next config layer. APPEND/SUBTRACT are suitable only for configs with list/set semantics supported by Kafka; do not use them for every scalar property.

### 9.3. Why prefer the incremental API?

IncrementalAlterConfigs modifies specified entries without resending the entire configuration. The legacy `alterConfigs()` API has replace semantics and can easily delete other overrides accidentally if the caller does not send everything. Use the incremental API when supported by the Kafka client/broker version.

### 9.4. Handling per-resource results

A request altering multiple resources can have separate results per resource. Automation must:

- Wait for futures to complete.
- Check errors per resource.
- Read back the config after the change.
- Not treat a successfully sent request as proof that every broker/topic has applied it.
- Record old value, new value, actor, timestamp, and change ID.

## 10. How to Determine Whether a Property Supports Dynamic Updates

### 10.1. Read the version-specific config reference

Kafka documentation describes the update mode for each broker property. Common modes:

- **read-only:** read only at broker startup; changes require a restart or are not permitted at runtime.
- **per-broker:** dynamic update specific to a single broker.
- **cluster-wide:** dynamic update at cluster scope.
- **per-broker-cluster-wide:** supports both cluster default and per-broker override.

Update mode names and interpretation must be cross-checked against the documentation for the specific release. Do not infer a property is dynamic just because `kafka-configs.sh` accepts the syntax.

### 10.2. Test in staging

Before changing production config:

1. Use the same Kafka version and metadata mode.
2. Read the current config/source.
3. Change one property with a verified update mode.
4. Observe broker logs and effective config.
5. Verify actual behavior on topics/requests.
6. Test rollback via DELETE or restoring the old value.

### 10.3. Commonly confused properties

`log.retention.ms` and certain log/topic defaults may support dynamic updates within their documented scopes. Listener, log directory, node identity, and JVM properties typically require a restart. `num.io.threads`/`num.network.threads` have update modes that vary across versions; do not use them as general dynamic examples without checking the config reference.

## 11. Operational Impact of Key Topic Configs

### 11.1. `retention.ms` and `retention.bytes`

Retention applies at the log segment level and does not delete individual records at the exact timestamp expiration. Segments must be closed/eligible and retention checks run periodically. Therefore, data may remain longer than the retention threshold for some time.

Shortening retention can make segments eligible for deletion, leaving long-offline consumers or replay pipelines without data. Before reducing it, check:

- Consumer group lag and maximum outage window.
- Kafka Connect source/sink and Kafka Streams restore/replay requirements.
- Mirror/replication pipelines.
- Audit/compliance and backups.
- Current disk usage and ingress rate.

Increasing retention increases storage requirements. Calculate capacity based on post-compression ingress, retention, and replication factor, plus headroom.

### 11.2. `cleanup.policy`

- `delete`: deletes old segments by retention time/size.
- `compact`: retains the latest record per key via log compaction; tombstones represent key deletions.
- `compact,delete`: combines compaction with retention limits.

Changing cleanup policy can change data semantics. A compacted topic is not a full event archive; older versions of the same key may be removed after compaction.

### 11.3. `min.insync.replicas`

`min.insync.replicas` sets the minimum ISR required for produce requests using `acks=all`. Higher values increase replication requirements before acknowledging writes but reduce write availability when replicas fail.

Example RF=3, min ISR=2:

- When ISR has 3 replicas, `acks=all` produces can succeed.
- When ISR has 2 replicas, produces can still succeed.
- When ISR drops to 1 replica, produces are rejected with an insufficient ISR error.

Do not lower min ISR during an incident just to let producers send unless durability trade-offs are evaluated and approved by the data owner.

### 11.4. `max.message.bytes`

Topic limits must be compatible with producer requests and consumer fetches. Large record batches increase memory, network bursts, and processing time. Before increasing it, check limits across all hops, compression, retries, and downstream parsers.

### 11.5. `compression.type`

Topic config can define the final codec for stored/replicated data. With `compression.type=producer`, brokers retain the codec used by the producer; if set to a specific codec such as `lz4` or `zstd`, brokers may decompress and recompress batches using the topic codec. Producers also have `compression.type`; measure CPU, ingress/egress bytes, storage, and consumer decompression before changing.

## 12. Rollout, Rollback, and Change Management

### 12.1. Before making a change

- Identify the property, scope, and update mode.
- Record the current value and config source.
- Identify impacted topics/brokers/clients.
- Estimate storage, availability, throughput, and latency impact.
- Define the rollback value/command.
- Obtain owner approval and a change window if the change is high risk.
- Check ACLs and administrative permissions.

### 12.2. Changing dynamic broker config

1. Test on one broker or cluster default at the smallest appropriate scope.
2. Run `kafka-configs.sh --alter` or the Admin API.
3. Read back the config source and value.
4. Check broker logs/metrics and runtime behavior.
5. Expand scope if results are satisfactory.
6. Record the config change and application timestamp.

When changing a cluster default, verify whether brokers have per-broker overrides; overrides can prevent some nodes from receiving the new value.

### 12.3. Changing topic config

1. Check current topic config with `--describe --all`.
2. Identify the topic owner and dependent consumers/downstream systems.
3. Change a related group of configs within the same change record.
4. Read back effective topic config.
5. Monitor disk, retention, ISR, producer errors, and consumer lag.
6. Assess whether data has been deleted or semantics have changed.

### 12.4. Rollback

Rollback must return to the exact initial configuration layer:

- If a dynamic per-broker override existed before, restore the old value or DELETE the override as planned.
- If a cluster default was used before, restore the old cluster default.
- If the topic had an override, restore the old value or DELETE to inherit the broker default.
- If a static file was edited, restore the file and perform a rolling restart.

Do not use DELETE mechanically if an override already existed before the change. Deleting the override could cause the value to fall back to a static/default value different from the original value.

### 12.5. Audit and drift detection

Store desired config in Git/IaC and periodically compare it against the cluster's actual config. Record:

- Resource type and resource name.
- Property name.
- Desired value and actual value.
- Config source.
- Person/automation executing the change.
- Timestamp, ticket/change ID.
- Verification and rollback results.

Do not put secrets in Git or audit logs in plaintext. For sensitive configs, record only metadata and protected status.

## 13. ACLs and Config Modification Permissions

Reading config and altering config are two separate permissions. Grant least-privilege permissions by resource type and operation supported by the Kafka authorizer.

Operators may need permissions to:

- Describe cluster/broker/topic to read configs.
- Alter configs on the corresponding cluster/broker/topic to modify them.
- Create topics if topic creation belongs to the same automation.
- Other administrative permissions per organizational procedure.

Do not grant cluster-wide alter config permissions to every application principal. Separate application principals from operational principals and maintain an audit trail for config changes.

## 14. Troubleshooting

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Edited `server.properties` but value did not change | A dynamic override has higher precedence; broker not restarted | `kafka-configs --describe --all`, check config source |
| `kafka-configs --alter` reports invalid config | Wrong property name, wrong scope, or dynamic updates not supported | Check version-specific broker/topic config reference |
| Broker does not pick up new cluster default | Per-broker override exists | Describe individual broker and delete override if appropriate |
| Topic does not use new broker default | Topic has a dynamic override | Describe topic config and inspect source |
| Deleted override but value did not return to Kafka default | Static config or cluster default exists at the next layer | Check precedence and config source |
| Topic retention changed but disk has not decreased | Retention deletes by segment/cleanup cycle; consumer/segment still active | Check segment age, log cleaner, and retention check |
| Producers start failing after raising min ISR | ISR is lower than the new threshold | Check RF, ISR, and replica health |
| Producers fail sending large messages | Incompatible producer/broker/topic/consumer limits | Check `max.request.size`, `max.message.bytes`, fetch limits |
| Cluster default applied unevenly | Per-broker overrides or differing broker versions/configs | Compare effective config per broker |
| Dynamic config lost after migration | Incorrect metadata/cluster identity migration or incomplete import | Check metadata and migration runbook; do not edit metadata directly |
| Insufficient permissions to alter config | ACL missing permission on the right resource scope | Check principal and authorizer audit log |

When investigating, save `--describe --all` output, broker version, executed commands, and relevant broker logs. Do not share credentials or secret configs in tickets.

## 15. Common Anti-Patterns

| Anti-pattern | Consequence | Appropriate practice |
|---|---|---|
| Assuming all broker configs are dynamic | Changes fail to apply or CLI rejects them | Check update mode per property |
| Editing file only without restarting | Process keeps using loaded value | Rolling restart if property is static |
| Setting cluster default while forgetting per-broker overrides | Some brokers do not get the new value | Audit effective config on all brokers |
| Deleting overrides without saving old values | Broker/topic inherits an unexpected value | Record current config/source before change |
| Using topic overrides instead of common broker policy | Many topics drift, hard to govern | Set broker defaults first; override only with justification |
| Shortening retention to free disk immediately | Consumers/replay may lose data | Calculate recovery window and verify with data owner |
| Lowering min ISR during replication failure | Producers may write with lower durability | Recover replicas first or accept controlled trade-off |
| Raising max message bytes across the board | Higher memory/network usage and OOM/latency risk | Increase only on needed topics, tune entire pipeline |
| Modifying dynamic config directly outside IaC | Desired/actual drift, hard to audit | Manage via change pipeline and reconcile |
| Manually editing ZooKeeper/KRaft metadata | Can corrupt cluster metadata | Use Kafka CLI/Admin API |
| Assuming topic config change deletes data immediately | Misunderstanding retention/compaction timing | Monitor segment and cleaner behavior |

## 16. Production Checklist

- Kafka version and corresponding config reference identified.
- Property update mode and supported scopes verified.
- Static configs managed in files/IaC with a rolling restart plan.
- Dynamic cluster defaults and per-broker overrides clearly distinguished.
- Topic overrides used only when a topic needs semantics different from broker defaults.
- `--describe --all` output captured before and after changes.
- Config source and precedence checked.
- Current value, desired value, and rollback command recorded.
- ACLs granted only to responsible operational principals.
- Retention changes evaluated for consumer lag, replay, audit, and disk capacity.
- Min ISR changes evaluated for RF, ISR, and producer `acks`.
- Max message bytes changes evaluated across producer/broker/consumer limits.
- Post-change monitoring in place: request latency, error rate, ISR, disk, and consumer freshness.
- Audit log/change ID and drift detection in place.
- No direct edits to KRaft metadata logs or ZooKeeper znodes.
- Staging validation performed for high-risk changes.

## 17. Self-Check Questions

1. How do static broker config, dynamic broker config, and topic config differ in scope?
2. When must a broker be restarted to apply a config change?
3. How do dynamic cluster defaults and per-broker overrides differ?
4. What layers make up broker config precedence?
5. Why does deleting a dynamic override not necessarily revert to the Kafka default?
6. How does a topic override affect broker defaults and other topics?
7. Which command reads the config source and effective values?
8. Why should you not directly edit KRaft metadata or ZooKeeper znodes?
9. Does changing `retention.ms` delete segments immediately?
10. How does `cleanup.policy=compact` differ from `delete`?
11. How does `min.insync.replicas` combined with `acks=all` affect write availability?
12. Why does increasing `max.message.bytes` require checking both producer and consumer?
13. When should `incrementalAlterConfigs()` be used?
14. What information should be recorded before changing a production config?
15. How can broker config drift be detected?

## 18. References

- Apache Kafka — [Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs)
- Apache Kafka — [Topic Configs](https://kafka.apache.org/documentation/#topicconfigs)
- Apache Kafka — [Dynamic Broker Configuration](https://kafka.apache.org/documentation/#dynamicbrokerconfigs)
- Apache Kafka — [kafka-configs.sh](https://kafka.apache.org/documentation/#operations_basic_kafka_operations)
- Apache Kafka Java API — [Admin](https://kafka.apache.org/documentation/#adminapi)
- Apache Kafka Java API — [IncrementalAlterConfigs](https://kafka.apache.org/documentation/#adminapi_incrementalalterconfigs)

## Conclusion

Kafka has three configuration layers that must be managed separately: static broker config in startup files, dynamic broker config at cluster or broker scope, and topic-level overrides per log. Effective values depend on precedence and the update mode of each property. Static properties require a rolling restart; dynamic properties can only be hot-updated when supported by the Kafka version; topic overrides do not affect broker defaults. Use `kafka-configs.sh` or the Admin API to make changes, `--describe --all` to inspect config sources, and record old values/rollbacks/audits before every change. In particular, changing retention, cleanup policy, min ISR, or message size can directly affect data, durability, and availability, so they must be evaluated together with consumers, producers, and downstream systems.
