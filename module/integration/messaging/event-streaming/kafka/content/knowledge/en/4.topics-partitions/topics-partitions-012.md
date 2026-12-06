# Topic Auto-Creation Policy and Topic Configuration Management

## Lesson Objectives

Kafka can automatically create a topic when a client references a non-existent topic if the broker and request allow it. While convenient for experiments, production systems require topics with deliberate partition counts, replication, retention, cleanup policies, and access permissions matching operational requirements. This lesson explains how Kafka creates topics, where defaults come from, and how to manage topics under control.

After this lesson, you will be able to:

- Distinguish topic auto-creation from proactive topic creation via administrative tools or management apps.
- Explain broker settings that govern auto-created topics.
- Choose appropriate topic creation strategies across local, test, and production environments.
- Create and inspect topics using Kafka CLI, Java `AdminClient`, and Spring Kafka.
- Manage topic-level configurations, distinguishing defaults from overrides.
- Distinguish modifying topic configs from changing partition counts or replica assignments.

## 1. When Are Topics Created?

### 1.1. Proactive Topic Creation

Proactive topic creation means an explicit administrative action defining the topic name, partition count, replication factor, and required settings upfront. This can be executed via Kafka CLI, `AdminClient`, Spring Kafka `KafkaAdmin`, or infrastructure management tooling.

For example, an order events topic might be provisioned with:

- Name `orders`.
- 6 partitions to distribute load and enable parallel consumer group processing.
- Replication factor 3 for three copies of every partition.
- Time-based retention suited to replay needs.
- `min.insync.replicas` aligned with durability policy when producers use `acks=all`.

These numbers are examples only. Partition counts must reflect throughput, consumer counts, key ordering, and growth. Replication factor must reflect broker count, failure domains, and storage capacity.

### 1.2. Topic Auto-Creation

Kafka brokers expose `auto.create.topics.enable` to control whether auto-creation is permitted. When a client sends a metadata request referencing a topic that does not yet exist and the request allows auto-creation, the broker can create the topic using cluster defaults.

On the consumer side, `allow.auto.create.topics` controls whether the consumer's metadata requests may trigger auto-creation. Setting it to `false` prevents consumers from accidentally creating topics due to typos or undeployed topics. Actual behavior still depends on broker config and the client/request type used.

General flow:

```text
Client references topic "orders"
              |
              v
      Topic already exists?
         /         \
       Yes          No
       |             |
       v             v
Return metadata  Broker allows auto-create?
                   /       \
                 Yes        No
                 |           |
                 v           v
      Create from defaults  Client lacks topic metadata
                 |           |
                 v           v
          Return metadata  Request may fail
```

Auto-creation does not guarantee every send operation succeeds immediately. The broker still must process metadata, create partitions and elect leaders, enforce permissions, and meet cluster conditions. Clients may encounter transient errors while the topic is initialized or leaders are elected.

### 1.3. Defaults Used During Auto-Creation

When a broker auto-creates a topic, primary defaults typically involve:

| Broker Configuration | Role |
|---|---|
| `auto.create.topics.enable` | Enables/disables broker auto-creation of topics |
| `num.partitions` | Default partition count for auto-created topics |
| `default.replication.factor` | Default replication factor for auto-created topics |
| `log.retention.*` | Broker-level default retention if the topic defines no override |
| `log.cleanup.policy` | Broker-level default cleanup policy if the topic defines no override |
| `min.insync.replicas` | Broker-level default ISR threshold if the topic defines no override |

In many Kafka setups, `num.partitions` defaults to 1 and `default.replication.factor` defaults to 1. Such defaults are usually unsuitable for production. Never assume a running cluster uses stock defaults; operators may customize them, and managed Kafka providers often enforce their own policies.

Important detail: defaults are read from broker/cluster configuration at the moment the topic is created. Changing broker defaults later does not automatically update all existing topics. Check topic-level configs and actual config sources whenever confirming behavior.

## 2. When to Enable or Disable Auto-Creation

### 2.1. Local and Sandbox Environments

Auto-creation can be helpful when:

- Learners want to run producers/consumers quickly without a separate topic creation step.
- Demo or sandbox environments are frequently recreated from scratch.
- Experimental topics need no custom retention, replication, or ACLs.

Even in labs, creating topics explicitly has real value: you directly observe the actual partition count, replication factor, and settings rather than relying silently on broker defaults.

### 2.2. Production Environments

Production should normally provision topics proactively before deploying producers and consumers. This lets teams review partitions, replication, retention, cleanup, and security decisions.

When auto-creation is left broadly enabled, issues arise:

- Typos in topic names spawn unintended unmanaged topics.
- Topics get created with one partition and lower replication than required.
- Topics inherit inappropriate retention or cleanup policies for their data.
- There is no clear gate for attaching ACLs, quotas, schemas, and ownership.
- Topic sprawl increases metadata and operational overhead.

A standard policy disables `auto.create.topics.enable` in production and creates topics through governed pipelines. Consumers should also set `allow.auto.create.topics=false` unless there is a specific reason to allow it. Provision topics before applications start using them; otherwise, clients may receive topic-not-found errors.

### 2.3. Authorizing Topic Creation

Creating topics is a cluster administrative operation. Restrict creation and modification rights to a dedicated principal or pipeline. Runtime producers and consumers should receive only permissions needed to write, read, and manage consumer groups per security design.

Exact ACLs and authorization behavior depend on cluster security setup. In some configurations, topic creation can be scoped at the topic or cluster level. Never grant broad topic creation rights to every service merely to work around `UNKNOWN_TOPIC_OR_PARTITION` errors.

When troubleshooting errors, distinguish among:

- Topic does not exist yet or metadata is unavailable.
- Principal lacks permission to create or access the topic.
- Brokers are not ready or a partition lacks a leader.
- Client configuration misspells the provisioned topic name.

## 3. Managing Topics as Declared Resources

### 3.1. Declaring Desired Configuration

Every production topic should have an explicit definition covering:

| Attribute | Questions to Answer |
|---|---|
| Name | Which naming convention applies, and which team/service owns it? |
| Partitions | What parallelism and peak throughput are expected? |
| Replication factor | How many broker/rack failures must it tolerate? |
| `min.insync.replicas` | Minimum in-sync replicas required when writing with `acks=all`? |
| `retention.ms` / `retention.bytes` | How long must consumers replay, and how much disk does the cluster have? |
| `cleanup.policy` | Retain log by time/size or compact by key? |
| `compression.type` | Which broker/topic compression policy applies? |
| `max.message.bytes` | Does max record/batch size match producer and consumer limits? |
| ACLs | Which principals may write, read, create, or describe the topic? |

Storing this declaration in configuration management or Infrastructure as Code enables change review, audit trails, and repeatable environment provisioning. You can use Terraform, Ansible, Helm, custom pipelines, or your organization's standardized admin tooling; what matters is a single owned source of truth.

### 3.2. Separating Broker Defaults and Topic Overrides

Kafka applies configuration at multiple levels. Broker configs establish cluster/broker defaults. Topic configs can override specific properties for an individual topic.

Example:

```text
Broker defaults:
  log.retention.hours = 168
  log.cleanup.policy = delete
  min.insync.replicas = 1

Topic "orders" overrides:
  retention.ms = 2592000000
  min.insync.replicas = 2
```

In this example, topic `orders` has custom retention and requires at least two ISRs. Other properties continue inheriting broker defaults unless overridden. Exact property names and precedence should be confirmed on your Kafka version.

Common topic configs:

| Topic Config | Meaning |
|---|---|
| `retention.ms` | Time-based log retention |
| `retention.bytes` | Per-partition log size cap |
| `cleanup.policy` | `delete`, `compact`, or combined `compact,delete` |
| `min.insync.replicas` | Minimum ISR threshold to accept writes with `acks=all` |
| `compression.type` | Broker-side record batch compression policy |
| `max.message.bytes` | Maximum record batch size accepted by the topic |
| `segment.bytes` | Target size of log segments |
| `message.timestamp.type` | Selects `CreateTime` or `LogAppendTime` |

Do not override every setting needlessly. Every override adds decisions to review and track. Add overrides only where requirements intentionally differ from cluster defaults.

### 3.3. Understand Cleanup Policy Before Choosing Retention

`cleanup.policy=delete` keeps logs within time or size retention limits and deletes eligible segments. It is standard for event streams needing historical retention over a window.

`cleanup.policy=compact` retains the latest value per key via background compaction. It suits topics representing current state by key, such as device configs or account states. Compaction runs asynchronously; it does not instantaneously erase every old version upon new writes.

`cleanup.policy=compact,delete` combines compaction with retention limits. Understand recovery goals and retention horizons before choosing this combination.

A tombstone is a record with a key and `null` value, used to signify key deletion in compacted topics. Tombstones are retained only per related settings such as `delete.retention.ms`; consumers must have sufficient time to observe tombstones if reconstructing state.

## 4. Creating Topics with Kafka CLI

### 4.1. Explicit Topic Creation

On Linux/macOS, the command typically looks like:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders \
  --partitions 6 \
  --replication-factor 3
```

On Windows, use `kafka-topics.bat` if your Kafka distribution ships `.bat` wrappers. Replace the bootstrap server with a listener reachable from the CLI host.

The replication factor cannot exceed the number of brokers available to host replicas. On a single-broker cluster, the command above will fail; in a single-node lab, use replication factor 1 for practice while keeping in mind it does not represent production fault tolerance.

### 4.2. Inspecting Topics and Partition Assignments

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
```

The output lists partition count, replication factor, leader, replicas, and ISR for each partition. Verify every partition has a valid leader and expected replica count. Declared replication factor is the target replica allocation; actual ISR count can drop below it if brokers disconnect or replicas lag.

### 4.3. Inspecting and Altering Topic Configs

View topic configuration:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
```

Certain topic settings can be updated via alter:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.ms=2592000000,min.insync.replicas=2
```

Exact flags and mutable configs depend on Kafka version and principal permissions. Re-run `--describe` afterward to confirm values took effect. In IaC-managed environments, update declarative definitions simultaneously so subsequent deployments do not overwrite manual edits.

## 5. Creating Topics with Java AdminClient

`AdminClient` provides administrative APIs to create topics, describe topics, and update configurations. It fits provisioning tools or management services holding appropriate permissions.

### 5.1. Creating a Topic

```java
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.ExecutionException;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.common.errors.TopicExistsException;

Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");

try (AdminClient admin = AdminClient.create(props)) {
    NewTopic orders = new NewTopic("orders", 6, (short) 3)
        .configs(Map.of(
            "retention.ms", "2592000000",
            "min.insync.replicas", "2",
            "cleanup.policy", "delete"
        ));

    try {
        admin.createTopics(List.of(orders)).all().get();
        System.out.println("Topic orders created");
    } catch (ExecutionException ex) {
        if (ex.getCause() instanceof TopicExistsException) {
            System.out.println("Topic already exists; verify its actual configuration");
        } else {
            throw ex;
        }
    }
}
```

This Java example illustrates the API; you need a cluster-compatible `kafka-clients` dependency and TLS/SASL settings if the cluster enforces security. `Map.of` requires Java 9 or newer.

`createTopics` is not a full state reconciliation call. If the topic already exists, Kafka throws `TopicExistsException`; applications must not treat that as proof the existing topic matches desired specs. Follow up with `describeTopics` and `describeConfigs` to verify partition counts, replica placement, and settings.

### 5.2. Describing Topics and Configurations

```java
var descriptions = admin.describeTopics(List.of("orders"))
    .allTopicNames()
    .get();

var description = descriptions.get("orders");
System.out.println("partitions=" + description.partitions().size());

for (var partition : description.partitions()) {
    System.out.printf(
        "partition=%d leader=%s replicas=%d isr=%d%n",
        partition.partition(),
        partition.leader(),
        partition.replicas().size(),
        partition.isr().size()
    );
}
```

This snippet inspects current partition assignments. To inspect topic configs, create a `ConfigResource` of type `TOPIC` with the topic name and call `describeConfigs`. When reading results, inspect the config source: values may originate from topic overrides, broker defaults, or built-in Kafka defaults. Sensitive configs may be redacted.

### 5.3. Altering Configurations

Modern Kafka clients support `incrementalAlterConfigs` to set, append, subtract, or delete individual config overrides. Conceptual example:

```java
ConfigResource topicResource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    "orders"
);

AlterConfigOp setRetention = new AlterConfigOp(
    new ConfigEntry("retention.ms", "2592000000"),
    AlterConfigOp.OpType.SET
);

admin.incrementalAlterConfigs(
    Map.of(topicResource, List.of(setRetention))
).all().get();
```

The example requires importing `ConfigResource`, `ConfigEntry`, and `AlterConfigOp` from the Kafka Admin API. Confirm that the property is dynamic and mutable on your cluster version. Some properties are read-only or must be modified at the broker level.

Removing a topic override with `DELETE` reverts the topic to inheriting the broker default. Deleting an override does not mean the setting becomes 0 or unlimited; re-read the config afterward to verify.

## 6. Creating Topics with Spring Kafka

Spring Kafka supports declaring `NewTopic` beans. When `KafkaAdmin` is configured in the application, these beans can trigger topic creation when the application context starts.

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
public class KafkaTopicConfiguration {

    @Bean
    NewTopic ordersTopic() {
        return TopicBuilder.name("orders")
            .partitions(6)
            .replicas(3)
            .config("retention.ms", "2592000000")
            .config("min.insync.replicas", "2")
            .config("cleanup.policy", "delete")
            .build();
    }
}
```

The application needs `KafkaAdmin`/bootstrap server settings and topic creation permissions. Spring Boot normally auto-configures `KafkaAdmin` when Spring Kafka is on the classpath with connection properties configured; check your project's setup. Avoid letting every runtime microservice create or alter arbitrary topics if your organization relies on a centralized provisioning pipeline.

Declaring beans handles creating topics if missing. For existing topics, whether configurations are inspected or updated depends on Spring Kafka version and admin settings; verify actual behavior rather than treating beans as a complete migration tool for all topology changes.

## 7. What Can Be Changed After Topic Creation?

Not all topic attributes can be modified in the same way.

| Change | Handling and Notes |
|---|---|
| Dynamic topic-level configs like `retention.ms` | Updatable via Admin API/CLI if the config is dynamic |
| Partition count | Can be increased; direct partition reduction on an existing topic is unsupported |
| Replication factor | Changed via partition reassignment, not simply altering a topic config |
| Replica placement | Use partition reassignment to move replicas across brokers/racks |
| Topic name | No standard rename operation; typically create a new topic and migrate |
| Topic deletion | Destructive operation; requires governance checks and ownership confirmation |

### 7.1. Increasing Partitions

Increasing partitions adds consumer group parallelism and distributes write load. However, it can alter key-to-partition mappings for hash-based partitioners and route new events for a key to a different partition than older events, affecting key-based ordering.

Before increasing partitions:

- Measure throughput and lag to confirm partitions are the bottleneck.
- Check consumer count, processing limits, and broker load.
- Determine whether key-based ordering is required.
- Assess the partitioner and migration plan if key mappings change.
- Confirm downstream systems handle the new partition count.

### 7.2. Changing Replication Factor

Replication factor determines how many copies exist per partition. Increasing or decreasing replicas requires modifying assignments, which can generate heavy network and disk I/O during sync. Execute changes in batches while monitoring ISRs, disk, network, and broker health.

Do not confuse replication factor with `min.insync.replicas`. Replication factor is the allocated copy count; `min.insync.replicas` is the minimum synchronized replica threshold to accept writes under `acks=all`. For instance, RF=3 and min ISR=2 permit writes while at least two replicas remain in the ISR; if the ISR drops below 2, writes may be rejected until the cluster recovers or policy changes.

### 7.3. Changing Retention and Cleanup

Lowering `retention.ms` or `retention.bytes` can make segments eligible for earlier deletion, shrinking the replay window. Raising retention increases storage demand. On compacted topics, changing cleanup policy can affect how systems reconstruct state.

Before adjusting, estimate write rates, record sizes, replication factor, required replay duration, and available disk space. Afterward, monitor disk usage and deletion/compaction rates.

## 8. Managing Configuration Drift and Topic Lifecycle

A live topic can drift from its desired definition due to manual edits, failed deployment pipelines, or updated broker defaults. This is configuration drift.

A reconciliation workflow can include:

1. Read desired definitions from the repository or infrastructure management system.
2. Call the Admin API to describe current topics, partition assignments, and configs.
3. Compare safely mutable properties against desired values.
4. Create missing topics; for existing topics, verify changes are compatible and authorized.
5. Apply dynamic topic configs; schedule partition increases or replica reassignments separately.
6. Re-verify live state and log/audit results.

Never automatically delete a topic simply because it disappeared from a declarative file without explicit confirmation. Other consumers might still depend on it, or it may hold required historical data. Deleting a topic and recreating the same name does not recover lost data.

Document owner, purpose, data classification, retention, contacts, and decommissioning steps for each topic. When a service retires, confirm no producers or consumers remain dependent before revoking ACLs or deleting topics.

## 9. Topic Deployment Checklist

Before releasing a topic to production, verify:

- Topic name follows conventions, with an assigned owner and clear purpose.
- Partition count satisfies throughput, consumer parallelism, and per-key ordering.
- Replication factor matches broker count and failure domains.
- `min.insync.replicas` aligns with producer `acks` and durability targets.
- Retention and cleanup policies satisfy replay, compaction, and disk capacity.
- Message size, compression, and timestamp policies are compatible with producers and consumers.
- ACLs enforce least privilege per principal.
- Topics are provisioned before application startup when auto-creation is disabled.
- Topic configs are tracked in a declarative source of truth with drift detection.
- Dashboards and alerts cover under-replicated partitions, offline partitions, ISRs, disk usage, and request errors.

## 10. Self-Check Questions

1. Which broker config enables or disables topic auto-creation?
2. How do `num.partitions` and `default.replication.factor` affect auto-created topics?
3. Why is auto-creation convenient in labs yet risky in production?
4. What is the role of `allow.auto.create.topics` on the consumer?
5. What is the difference between broker defaults and topic-level overrides?
6. How does `cleanup.policy=delete` differ from `compact`?
7. Why does `createTopics` returning `TopicExistsException` not prove the existing topic has the desired configuration?
8. Can an existing topic's partition count be reduced? Why can increasing partitions affect key-based ordering?
9. How does replication factor differ from `min.insync.replicas`?
10. Why should manual topic configuration edits be synced back into declarative infrastructure definitions?

## Conclusion

Auto-creation uses broker defaults to help clients get started quickly, but it is no substitute for intentional topic design. For production systems, declare topics explicitly, size partitions and replication for requirements, set appropriate retention and cleanup policies, grant least-privilege ACLs, and verify state after every change. `AdminClient`, Spring Kafka, and Kafka CLI provide the execution mechanisms; a managed configuration source keeps topics consistent across environments and deployment lifecycles.
