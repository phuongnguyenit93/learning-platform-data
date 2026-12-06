# Changelog Topics and State Store Restoration

## Lesson Objectives

Kafka Streams maintains local state to perform aggregations, joins, windowing, and stateful processing. State stores typically reside on each instance's disk, but local disk can be lost when a process restarts, a container is replaced, or a task moves to another instance. To recover state, Kafka Streams writes store changes to an internal changelog topic in Kafka.

This lesson explains the relationship between state stores, changelog topics, and tasks; how Kafka Streams restores state after restarts or rebalances; the role of standby replicas; configuring logging, replication, and local state directories; how to monitor restoration; and how to handle state store or changelog failures.

After this lesson, learners will be able to:

- Explain why stateful Kafka Streams applications need state stores and changelogs.
- Distinguish between local state stores, changelog topics, and repartition topics.
- Understand how Kafka Streams writes state changes and restores stores from changelogs.
- Explain changelog compaction, tombstones, and retention.
- Configure state store logging, replication factor, and state directories.
- Use standby replicas to reduce recovery time during task failover.
- Monitor task status, restore progress, lag, and RocksDB/local disk.
- Handle topology changes, application IDs, store names, and state schemas.
- Plan safe state resets or rebuilds.

## 1. Why Does Kafka Streams Need State Stores?

Some processing only needs to inspect each record independently—for example, filtering events whose amount exceeds a threshold. However, operations like `count`, `aggregate`, `join`, or windowed aggregation must remember previously processed data.

For example, an application counting orders per customer:

~~~text
Customer A: order-1, order-2, order-3
Customer B: order-4, order-5
~~~

When receiving a new order for Customer A, the application must read the current count and update it to the new value. The count value is stored in a state store.

~~~mermaid
flowchart LR
    A[orders topic] --> B[Kafka Streams task]
    B --> C[State store<br/>customer-order-count]
    C --> D[Changelog topic]
    B --> E[Output topic]
    D --> F[Restore local state]
~~~

A state store holds the data serving Kafka Streams processing. It can be backed by RocksDB on local disk or another store implementation. Local state enables fast access, but by itself it is not the sole durable source of data.

## 2. What Is a Changelog Topic?

A changelog topic is an internal Kafka topic storing changes to a state store. When a stateful processor updates a key in the store, Kafka Streams can write a corresponding record to the changelog topic. If local state is lost or a task moves to another instance, Kafka Streams reads the changelog to rebuild the state.

For example, a state store with key `customer-7`:

| Time | State Change | Changelog Record |
|---|---|---|
| T1 | count = 1 | customer-7 → 1 |
| T2 | count = 2 | customer-7 → 2 |
| T3 | count = 3 | customer-7 → 3 |

For compacted key-value stores, Kafka can retain the latest value per key for restoration. After compaction, consumers do not need to read all older versions of a key once they have been safely removed from the log.

Kafka Streams can cache and coalesce state updates before flushing them to the changelog on commit intervals or when the cache fills up. Therefore, the changelog is a log sufficient to recreate committed state, not necessarily containing a one-to-one record for every input record.

### 2.1. The Changelog Is the Recovery Source for State Stores

When a task starts:

1. Kafka Streams identifies the state stores that need restoration.
2. If valid local state still exists, the application can resume from the saved checkpoint.
3. If state is missing or no longer valid, Kafka Streams reads the corresponding changelog partition.
4. Changelog records are deserialized and applied to the local store.
5. Once restoration catches up to the required point, the task can transition to normal input processing.

~~~mermaid
sequenceDiagram
    participant T as Kafka Streams task
    participant L as Local state store
    participant C as Changelog partition
    T->>L: Check local state/checkpoint
    alt Valid local state
        L-->>T: State and checkpoint
        T->>C: Read missing changelog portion
    else Local state missing or invalid
        T->>C: Read changelog to restore
        C-->>T: State change records
        T->>L: Apply each record
    end
    T->>T: Complete restore and process input
~~~

Checkpoints avoid having to re-read the entire changelog on every restart. If local state is deleted, the checkpoint no longer matches, or the store needs rebuilding, Kafka Streams may need to restore significantly more data.

### 2.2. Changelog Topic Name

For explicitly named state stores, the changelog topic is typically named following this pattern:

~~~text
<application.id>-<store-name>-changelog
~~~

Example:

~~~text
orders-state-app-customer-order-count-changelog
~~~

`application.id` is the identifier of the Kafka Streams application and is also used as the consumer group ID. Instances belonging to the same logical application must use the same `application.id`. Independent applications must use different `application.id` values so they do not contend over tasks and internal topics.

Exact changelog naming is an internal detail of Kafka Streams. Business applications should not publish records directly to this topic or depend on its internal key/value structure.

### 2.3. Changelog Partitions

Changelog topics are partitioned so tasks can write and restore state in parallel. The partition count typically aligns with the number of task partitions for the state store, which depends on the partition count of the input or repartition topic preceding the stateful operation. Each task is responsible for a slice of state and its corresponding changelog partition.

Therefore, changing the partition count of input/repartition topics or modifying the topology can affect task mapping and how state is distributed. Do not manually increase or decrease changelog topic partitions; let Kafka Streams manage internal topics based on topology and version.

## 3. How Do Changelog Topics Differ from Repartition Topics?

Kafka Streams has multiple types of internal topics. The two most easily confused are changelog topics and repartition topics.

| Criterion | Changelog topic | Repartition topic |
|---|---|---|
| Purpose | Store state store changes for state recovery | Redistribute input records by a new key |
| Data | State updates, tombstones, and records for restore | Intermediate records after rekey/grouping operations |
| Primary consumer | Kafka Streams restore/standby tasks | Downstream tasks in the topology |
| Typical cleanup policy | `compact`; windowed stores may use `compact,delete` | `delete` |
| Role on restart | Rebuild local state | Not a copy of the state store |

Examples:

- `selectKey` changes a record's key and `groupByKey` may require a repartition topic so records with the same key land in the same partition.
- `count` or `aggregate` creates a state store; that store uses a changelog topic for state recovery.

Do not manually delete repartition or changelog topics while the application is running. These are internal topics managed by Kafka Streams.

## 4. Kafka Streams Creates State Stores and Changelogs

The Kafka Streams DSL creates state stores when a topology contains stateful operations such as `count`, `aggregate`, `reduce`, `join`, or windowed aggregations. Stores can be explicitly named for easier observation and querying.

Example:

~~~java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;
import org.apache.kafka.streams.state.KeyValueStore;

KStream<String, OrderEvent> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderEventSerde)
    );

KTable<String, Long> customerOrderCounts = orders
    .selectKey((ignoredKey, event) -> event.customerId())
    .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
    .count(
        Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
            "customer-order-count"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(Serdes.Long())
    );

customerOrderCounts.toStream().to(
    "customer-order-counts",
    Produced.with(Serdes.String(), Serdes.Long())
);
~~~

This example illustrates a topology where events are rekeyed by `customerId`, and `groupByKey` plus `count` create a state store named `customer-order-count`. Kafka Streams manages the changelog topic for the store if logging is enabled.

Because the key changes from the original key to `customerId`, the topology may create a repartition topic before the aggregation step to ensure records for the same customer arrive at the same task. Repartition topics and changelog topics serve two different stages.

### 4.1. Why Should Stores Be Explicitly Named?

Stable store names help:

- Locate the changelog topic in Kafka.
- Inspect state stores via Interactive Queries.
- Read restore logs/metrics more easily.
- Manage migrations when the topology changes.

If unnamed, Kafka Streams generates internal store names based on the topology. Auto-generated names can change when the topology is edited, making monitoring and recovery difficult.

### 4.2. Default Logging and Disabling Changelogs

For state stores with logging enabled, Kafka Streams writes state changes to a changelog topic for recovery. Store logging can be configured via `Materialized` or `StoreBuilder`.

Example disabling logging:

~~~java
Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
    "temporary-order-count"
)
.withKeySerde(Serdes.String())
.withValueSerde(Serdes.Long())
.withLoggingDisabled();
~~~

When logging is disabled, the state store no longer has a changelog for recovery. If local state is lost, the application may have to rebuild from source topics if the topology and source data permit. If source topics have already deleted old data or only retain state insufficient to recreate results, state may be unrecoverable.

Only disable logging after clearly evaluating trade-offs and establishing a rebuild strategy. For business state requiring recovery after disk loss or failover, keeping changelog logging enabled is the standard choice.

## 5. Changelog Compaction, Tombstones, and Retention

Changelog topics typically use log compaction to retain the latest state per key. When a key is updated multiple times, the log cleaner can remove older versions and keep the latest one.

~~~mermaid
flowchart LR
    A["customer-7 → 1"] --> B["customer-7 → 2"]
    B --> C["customer-7 → 3"]
    C --> D["Compaction"]
    D --> E["customer-7 → 3"]
~~~

Compaction runs in the background; it does not remove old records immediately after each update. The log may temporarily hold multiple versions of the same key.

### 5.1. Tombstones

When a state store deletes a key, Kafka Streams can write a record with that key and a `null` value to the changelog. This record is called a tombstone. A tombstone tells the log cleaner that the key should be deleted from the compacted state.

Without tombstones, a key deleted from the local store could reappear when restoring from an older changelog.

Tombstones also have a lifetime governed by Kafka's delete retention configuration. Do not alter internal changelog cleanup configs arbitrarily, as this can impair recoverability.

### 5.2. Key-Value Stores and Window Stores

Key-value stores typically need to keep the latest state per key, so their changelogs use `compact`.

Window stores hold multiple versions by key and window timestamp. Old data can expire according to window retention. Internal topics for windowed stores may use a cleanup policy combining `compact` and `delete` to both compact updates and purge expired retention data.

Kafka Streams manages these internal configurations by store type and topology. When configuring window retention via `Materialized`/window store APIs, ensure retention aligns with business needs and restoration requirements.

### 5.3. Window Store Retention

Example declaring retention for a windowed aggregation:

~~~java
import java.time.Duration;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.state.WindowStore;

Materialized.<String, Long, WindowStore<Bytes, byte[]>>as(
    "customer-hourly-count"
)
.withKeySerde(Serdes.String())
.withValueSerde(Serdes.Long())
.withRetention(Duration.ofDays(7));
~~~

The example requires imports for `Duration`, `WindowStore`, and `Bytes`. Retention settings must match window size, grace period, late-event policy, and the Kafka Streams version. Do not set retention lower than the duration needed to retain window state for processing late events.

## 6. State Store Restoration After Restart

Local state stores reside under `state.dir`. With RocksDB, each task/store has a local data directory and an offset checkpoint so Kafka Streams knows which portion of the changelog has already been applied.

### 6.1. When Local State Is Still Valid

If an instance restarts on the same node and the state directory remains intact:

1. Kafka Streams locates the local task state.
2. Reads the checkpoint offset.
3. Identifies the changelog portion newer than the checkpoint.
4. Restores the missing portion.
5. Transitions the task to active processing once caught up.

This is usually a faster recovery path than rebuilding the store from scratch.

### 6.2. When Local State Is Lost

If a pod is replaced and local disk is ephemeral, the state directory may be lost. Kafka Streams must read the changelog to rebuild local state.

Restore time depends on:

- State store size.
- Number of records to read from the changelog.
- Broker/network throughput.
- Disk write throughput and RocksDB compaction.
- Number of tasks restoring concurrently.
- Broker load and replica count.

Large state stores can take significant time before the application is ready to process tasks.

### 6.3. Task Migration and Rebalance

When a consumer group rebalances or an instance leaves the group, Kafka Streams may move tasks to other instances. The new instance must have valid local state or restore from the changelog.

If tasks move frequently across instances, repeated restoration can increase processing latency. Stabilize deployments, avoid continuous restarts, and consider standby replicas.

## 7. Standby Replicas Reduce Failover Time

Kafka Streams can maintain standby tasks on other instances. A standby task does not process input like an active task, but it consumes the changelog to keep its state store nearly synchronized.

When an active task fails, the standby can be promoted to active with far less data needing restoration.

~~~mermaid
flowchart TB
    I[Input topic] --> A[Active task on instance A]
    A --> S[Active local state store]
    S --> C[Changelog topic]
    C --> R[Standby task on instance B]
    R --> RS[Standby local state store]
    A -.-> X[Instance A fails]
    RS --> P[Promote standby to active]
    P --> O[Continue processing]
~~~

Configure standby count:

~~~properties
num.standby.replicas=1
~~~

The standby count is the number of backup task state copies Kafka Streams tries to maintain, not the replication factor of the changelog topic.

### 7.1. Standby Replicas vs. Broker Replicas

These two mechanisms protect two different layers:

| Mechanism | Protects |
|---|---|
| Changelog topic replication factor | Changelog data when a broker or broker disk fails |
| `num.standby.replicas` | Local state store of a Kafka Streams task when an application instance fails |

Having standbys with a low changelog topic replication factor still risks data loss during broker failures. Conversely, a changelog topic with multiple broker replicas but no standbys may force a new task to restore large amounts of data upon failover.

### 7.2. Conditions for Standbys to Be Useful

- Sufficient application instances to place active and standby tasks on different processes.
- Standbys must have time to read the changelog and catch up state.
- Brokers must have enough capacity to serve changelog consumers.
- Assignment should avoid placing active and standby copies of the same task on the same failure domain if node/rack fault tolerance is the goal.
- Monitor recovery lag to verify standbys are actually staying nearly synchronized.

If running only one instance, `num.standby.replicas=1` cannot place a standby on a separate process. True HA requires deploying multiple instances of the same `application.id` across appropriate nodes/failure domains.

## 8. Configuring Kafka Streams for State Store Recovery

Key configurations:

| Configuration | Role |
|---|---|
| `application.id` | Identifies the logical Streams application and internal topics namespace |
| `state.dir` | Local directory storing state stores and task metadata |
| `replication.factor` | Replication factor for internal topics created by Kafka Streams |
| `num.standby.replicas` | Number of standby tasks to maintain |
| `processing.guarantee` | Selects at-least-once or exactly-once processing |
| `commit.interval.ms` | Commit/flush interval depending on processing guarantee and config |
| `acceptable.recovery.lag` | Recovery lag threshold used in task assignment decisions on supported versions |
| `state.cleanup.delay.ms` | Wait duration before deleting state directories of old apps/tasks per lifecycle |

Example configuration:

~~~properties
application.id=orders-state-app
bootstrap.servers=localhost:9092
state.dir=/var/lib/kafka-streams/orders-state-app
replication.factor=3
num.standby.replicas=1
processing.guarantee=exactly_once_v2
commit.interval.ms=1000
~~~

`replication.factor=3` fits clusters with at least three brokers. For a single-broker lab, `1` can be used; do not use that setting in production requiring broker fault tolerance.

### 8.1. `state.dir`

`state.dir` holds Kafka Streams local data. In production:

- Choose a path with adequate disk capacity.
- Use local SSDs if the workload requires high RocksDB I/O.
- Ensure each instance/process has its own state directory.
- Do not let multiple independent Kafka Streams processes share a single state directory.
- If using ephemeral storage, account for restore time after every pod replacement.
- Monitor disk usage and RocksDB compaction.

Persisting `state.dir` on a volume can shorten same-node restarts, but it does not replace changelog replication or standbys because the volume can still be lost with the node.

### 8.2. `replication.factor`

`replication.factor` controls the replication factor for internal topics such as changelog and repartition topics created by Kafka Streams. The default in many versions is `1`, which is insufficient for broker fault tolerance. A value too low reduces state log durability; a value higher than the broker count can cause internal topic creation to fail or prevent the application from starting.

Changing this config does not automatically increase the replication factor of already-existing internal topics. Check metadata and use a separate reassignment procedure if replicas of existing topics need updating.

### 8.3. Exactly-Once Processing

With `processing.guarantee=exactly_once_v2`, Kafka Streams uses Kafka transactions to coordinate input offsets, output records, and changelog updates inside Kafka. Downstream consumers must use `isolation.level=read_committed` if they only want to see committed outputs.

Kafka Streams exactly-once does not automatically cover side effects outside Kafka such as calling REST APIs or writing to arbitrary databases. If a processor writes to an external database, an outbox/inbox pattern or separate idempotency mechanism is required.

## 9. Customizing State Store Logging

State store builders can enable/disable changelog logging or configure topic overrides depending on the API and version.

Example enabling logging with additional topic configs:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.state.KeyValueStore;

Map<String, String> changelogConfig = new HashMap<>();
changelogConfig.put("min.insync.replicas", "2");

Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
    "customer-order-count"
)
.withKeySerde(Serdes.String())
.withValueSerde(Serdes.Long())
.withLoggingEnabled(changelogConfig);
~~~

Topic overrides must be supported by the broker and compatible with the replication factor/ISR. Do not set `cleanup.policy=delete` on a key-value store changelog if compaction is still needed to recover state. Verify actual internal topic configs after the topology creates the topic.

If logging is disabled via `withLoggingDisabled`, Kafka Streams has no corresponding changelog to restore the store. This choice directly affects fault tolerance.

## 10. State Schema Evolution and Topology Changes

Changelogs contain serialized state values. When the application restarts, the new version must be able to deserialize older data in the changelog. If you change a Serde or state value structure without migration, restoration can fail.

Changes to evaluate:

- Changing the key Serde or value Serde.
- Changing state classes/records.
- Changing Avro/Protobuf/JSON schemas.
- Changing the store name in `Materialized.as`.
- Changing `application.id`.
- Changing partition counts or topologies in ways that alter task mapping.

### 10.1. Maintaining State Value Compatibility

If state values use Avro/Protobuf, verify schema compatibility of changelog data. State restore consumers must be able to read older writer schemas for as long as the changelog holds necessary data.

If using Java class serialization or custom Serdes, changing classes/packages/fields can break deserialization. Prefer schema formats with clear evolution rules and test restoration against older data.

### 10.2. Changing Store Names

The store name is typically part of the changelog topic name. Renaming a store can cause Kafka Streams to look for a new changelog topic and miss older state. The application may start with an empty state store and rebuild from input if sufficient source data remains.

Do not treat renaming a store as a minor refactor when the store holds large state. Plan it as a formal migration, estimate rebuild time, and test outputs during restoration.

### 10.3. Changing `application.id`

A new `application.id` creates a new consumer group and internal topics namespace. The new application does not automatically inherit local state/changelogs from the old application ID.

Changing `application.id` can be a way to run parallel versions or perform an intentional reset, but you must decide on input offsets, `auto.offset.reset`, output topics, and the risk of replaying data.

## 11. Recovering When Local State or Changelog Fails

### 11.1. Local State Store Lost

If local state is lost while the changelog remains intact:

1. Stop/let Kafka Streams mark the failed instance per lifecycle.
2. Reassign tasks to an instance capable of recovery.
3. The new instance restores from the changelog.
4. Monitor restore progress and task state.
5. Only route traffic/queries to the store once tasks are ready.

Do not delete a state directory currently in use by a running process. If local state cleanup is needed, stop `KafkaStreams` first and use the lifecycle-appropriate cleanup API.

### 11.2. Changelog Partition Unavailable

Check:

- Brokers hosting the leader and replicas of the changelog partition.
- Whether ISR has sufficient replicas.
- Disk/network/controller health.
- Whether the topic was deleted or its config altered.
- ACLs of the application principal.
- Kafka Streams logs for restore/deserialization errors.

Do not manually create a topic with the same name and write arbitrary records into it. Changelogs have internal formats and semantics; creating an empty topic does not recover state.

### 11.3. Changelog Deleted or Required Data Lost

If the changelog no longer retains the data needed for restoration, you may need to rebuild state from source topics. Rebuild feasibility depends on:

- Whether source topics still hold enough history.
- Whether retention keeps all required events.
- Whether source topic compaction preserves the necessary final state.
- Whether the current topology can recreate equivalent state.
- Whether output side effects are protected against replay duplicates.

If source topics only retain a few days of data while state accumulates over years, rebuilding may be unable to recreate the original state. A separate state backup/export or business snapshot strategy is needed if recovery requirements exceed changelog capabilities.

### 11.4. Resetting the Application

Kafka Streams provides the Application Reset Tool for scenarios requiring resetting offsets and internal topics through a supported workflow. This tool can delete internal topics or adjust offsets depending on flags and version.

Before resetting:

- Stop all instances of the application.
- Back up or record necessary input offsets.
- Identify input topics, intermediate topics, and `application.id`.
- Carefully read the `--help` output for your exact Kafka version.
- Check impacts on outputs and downstream side effects.
- Run in a staging environment before applying to production.

Resetting is not a default troubleshooting step. If only local state is lost while the changelog is healthy, normal restoration is usually safer than resetting the entire application.

## 12. Monitoring State Restoration

A large restore can leave tasks unready for some time. Observe both Kafka Streams state and the broker side.

### 12.1. Application State

`KafkaStreams` has lifecycle states such as `CREATED`, `REBALANCING`, `RUNNING`, `PENDING_SHUTDOWN`, `NOT_RUNNING`, and `ERROR` depending on version. You can register a `StateListener` to log state transitions:

~~~java
KafkaStreams streams = new KafkaStreams(topology, props);

streams.setStateListener((newState, oldState) ->
    log.info(
        "Kafka Streams state changed old={} new={}",
        oldState,
        newState
    )
);

streams.start();
~~~

The `RUNNING` state indicates the instance has completed the necessary steps to run the current topology, but it does not replace checking individual tasks/stores or business readiness in all applications.

### 12.2. Restore Listeners and Metrics

Kafka Streams provides hooks/listeners for state restoration in corresponding APIs/versions, along with metrics for restored record counts, restore rates, and restore durations. Callback/config names may vary across versions; verify the Kafka Streams API you use before implementing.

`StateRestoreListener` receives callbacks such as restore start, batch restored, and restore end. Distinguish listeners for regular task stores from global state stores; configuration APIs and callback scope depend on the Kafka Streams version. For global state stores, `KafkaStreams` has the `setGlobalStateRestoreListener` API. Do not use global store callbacks to infer restoration progress of all task stores.

Monitor:

- Total restored records.
- Restore rate and restore latency.
- Changelog consumer lag.
- Whether tasks are `RESTORING` or `RUNNING`.
- Standby task recovery lag.
- RocksDB write/compaction latency.
- Local state directory disk usage.
- Time from application start to task ready.

### 12.3. Broker-Side Monitoring

For changelog topics, monitor:

- Partition leaders and ISR.
- Under-replicated partitions.
- Offline partitions.
- Produce/fetch request latency.
- Disk usage and log cleaner activity.
- Replication lag.
- Topic cleanup policy and retention configs.

If restoration is slow, distinguish whether the bottleneck is Kafka fetch, network, local disk/RocksDB, or the number of tasks restoring concurrently.

You can inspect changelog topics using read-only CLI commands:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders-state-app-customer-order-count-changelog

kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders-state-app-customer-order-count-changelog \
  --describe
~~~

Verify partition count, replication factor, leader, ISR, and cleanup policy. Do not use `kafka-configs` to arbitrarily change a changelog's cleanup policy; internal configs must remain compatible with the state store type.

## 13. Operations and Restore Optimization

### 13.1. Reduce State Size Requiring Restoration

- Choose stores matching business needs.
- Use window retention appropriate for requirements.
- Delete keys from state when no longer needed so the changelog records tombstones.
- Avoid retaining unbounded data in stores.
- Monitor changelog and local RocksDB sizes.

Do not reduce retention solely to save disk if older data is still needed for late events or recovery.

### 13.2. Use Standby Replicas Intentionally

Standbys reduce recovery time but increase:

- Consumer load on changelog topics.
- Local disk usage across instances.
- Network traffic and CPU.
- Number of tasks/stores to manage.

Choose the standby count based on RTO, instance count, and resources. A standby provides no benefit if it cannot keep up with the changelog or shares the same failure domain as the active task.

### 13.3. Stabilize Topology and Deployments

Frequent rolling restarts can trigger repeated rebalances and restorations. You should:

- Use a stable `application.id` for the same logical app.
- Name stores explicitly and avoid arbitrary renames.
- Provision sufficient CPU, memory, and disk for RocksDB.
- Configure graceful shutdown so tasks have time to close state and commit.
- Deploy multiple instances across separate nodes/failure domains.
- Avoid aggressive autoscaling oscillations that constantly migrate tasks.

### 13.4. Restoring from a Changelog Is Not Business Replay

Changelog restoration recreates state stores to resume processing. It does not mean re-emitting output events or re-invoking business side effects as if processing input from the beginning.

If you intentionally reset input offsets and replay source topics, that is a separate operation: the topology will reprocess inputs and may emit outputs/side effects again. Idempotency and output control plans are required.

## 14. Spring Kafka Streams Configuration Example

Spring Kafka supports configuring Kafka Streams via `@EnableKafkaStreams` and `KafkaStreamsConfiguration`.

### 14.1. Application Configuration

~~~java
import java.util.HashMap;
import java.util.Map;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.streams.StreamsConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.annotation.EnableKafkaStreams;
import org.springframework.kafka.config.KafkaStreamsConfiguration;
import org.springframework.kafka.config.KafkaStreamsDefaultConfiguration;

@Configuration
@EnableKafkaStreams
public class KafkaStreamsConfigurationBean {

    @Bean(name = KafkaStreamsDefaultConfiguration.DEFAULT_STREAMS_CONFIG_BEAN_NAME)
    KafkaStreamsConfiguration streamsConfig() {
        Map<String, Object> props = new HashMap<>();
        props.put(
            StreamsConfig.APPLICATION_ID_CONFIG,
            "orders-state-app"
        );
        props.put(
            StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            StreamsConfig.STATE_DIR_CONFIG,
            "/var/lib/kafka-streams"
        );
        props.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, 3);
        props.put(StreamsConfig.NUM_STANDBY_REPLICAS_CONFIG, 1);
        props.put(
            StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
            StreamsConfig.EXACTLY_ONCE_V2
        );
        props.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );

        return new KafkaStreamsConfiguration(props);
    }
}
~~~

`state.dir` is the root directory; Kafka Streams automatically creates subdirectories per `application.id` and task. Do not manually append the same `application.id` to `state.dir` unless you intentionally want that directory structure.

In Spring Kafka, `StreamsBuilderFactoryBean` manages the `KafkaStreams` lifecycle. Do not manually instantiate a second `KafkaStreams` instance for the same topology if the application already uses the factory bean.

### 14.2. Declaring Topology and State Store

~~~java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.serialization.Serde;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;
import org.apache.kafka.streams.state.KeyValueStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderCountTopology {

    @Bean
    KStream<String, OrderEvent> orderCountStream(
            StreamsBuilder builder,
            Serde<OrderEvent> orderEventSerde) {

        KStream<String, OrderEvent> orders = builder.stream(
            "orders",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

        var counts = orders
            .selectKey((key, event) -> event.customerId())
            .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
            .count(
                Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                    "customer-order-count"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
            );

        counts.toStream().to(
            "customer-order-counts",
            Produced.with(Serdes.String(), Serdes.Long())
        );

        return orders;
    }
}
~~~

`OrderEvent` and `Serde<OrderEvent>` are application-provided types. The store name `customer-order-count` helps identify the corresponding changelog. Because the key changes via `selectKey`, the topology may create a repartition topic before aggregation.

### 14.3. Inspecting Stores After the Application Runs

With Interactive Queries, the application can access local state stores owned by the instance. Query only when the store/task is ready and the current instance holds the appropriate assignment. If a key resides on another instance, discovery/routing to the host owning the corresponding partition is required.

Do not read RocksDB files directly while Kafka Streams is running. Use Kafka Streams APIs to query stores and lifecycle callbacks/metrics to check readiness.

## 15. Hands-On Exercises

### Exercise 1: Observing the Changelog Topic

1. Create a Kafka Streams application with a stateful count store named `customer-order-count`.
2. Run the topology and send several order events.
3. Use the Kafka CLI to list the changelog topic by application ID and store name.
4. Describe partition count, replication factor, and cleanup policy.
5. Verify the state store returns the latest count.

### Exercise 2: Restoring After Local State Loss

1. Run the application and populate state for multiple customers.
2. Stop the application cleanly according to its lifecycle.
3. Back up and then delete the local state directory in the lab environment.
4. Restart the application.
5. Observe restore progress and verify state recovers accurately.

Do not delete the state directory of a running process.

### Exercise 3: Standby Replicas

1. Run the same `application.id` across at least two instances.
2. Configure `num.standby.replicas=1`.
3. Populate a state store with sufficient data.
4. Observe standby tasks consuming the changelog.
5. Stop the active instance in the lab environment.
6. Observe task promotion and recovery time.

### Exercise 4: Comparing Logging Enabled vs. Disabled

1. Create a default store with a changelog.
2. Create another store with `withLoggingDisabled`.
3. Write data into both stores.
4. Delete local state in the lab and restart.
5. Compare the restoration/rebuild capability of each store.

### Exercise 5: Changing State Schema

1. Create state value schema v1 and write data to the store.
2. Keep the changelog from version v1.
3. Change the Serde/schema to v2.
4. Restart against the old changelog.
5. Verify compatibility and design a safe migration.

## 16. Self-Check Questions

1. What need do state stores solve in Kafka Streams?
2. What data does a changelog topic store?
3. Why is a local state store not the sole durable source of data?
4. How do changelog topics differ from repartition topics in purpose?
5. Why do key-value changelogs typically use compaction?
6. What role do tombstones play when deleting keys from a state store?
7. How does Kafka Streams use checkpoints to reduce restore time?
8. How do standby replicas differ from the changelog topic replication factor?
9. Why must `application.id` and store names remain stable?
10. How does disabling changelog logging affect recovery?
11. How does `exactly_once_v2` coordinate state changelogs, outputs, and input offsets?
12. When can changing a state Serde cause restoration to fail?
13. Why are PostgreSQL/DB side effects outside Kafka Streams' exactly-once guarantee?
14. When is rebuilding state from source topics necessary?
15. Why should you not delete internal changelog topics while an application is running?

A changelog topic is the recovery log for a state store in Kafka Streams. When local state is lost or a task moves between instances, Kafka Streams uses the changelog to rebuild state; standby replicas can shorten failover. Designing proper logging, replication, schema evolution, and monitoring ensures stateful stream processing recovers predictably.
