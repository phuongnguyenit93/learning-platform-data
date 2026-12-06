# In-Memory and Disk-Backed State Stores

## Lesson Objectives

Kafka Streams supports stateful processing, such as counting events by key, summing revenue, maintaining account state, joining two data streams, or grouping events by time windows. To perform these operations, an application needs to store intermediate state. Kafka Streams provides State Stores to save and query that state, typically in memory or on local disk, while also supporting backing up changes to a Kafka changelog topic for recovery.

After this lesson, you will be able to:

- Explain State Stores and the relationship between tasks, partitions, and local state.
- Distinguish between in-memory stores, persistent stores, and changelog-backed fault tolerance.
- Choose `KeyValueStore`, `WindowStore`, or `SessionStore` based on the problem.
- Declare stores in the Kafka Streams DSL using `Materialized`.
- Manually create and attach stores using the Processor API.
- Understand RocksDB, `state.dir`, changelog topics, restoration, and standby replicas.
- Configure appropriate retention, caching, logging, and replication.
- Query local state and understand the limitations of Interactive Queries.
- Monitor storage size, restore time, disk, memory, and state store errors.
- Test restarts, rebalances, restoration, and state schema changes.

## 1. What Is a State Store?

A stateless transformation processes each record independently. For example, converting lowercase to uppercase does not require remembering the previous record. Conversely, stateful processing must retain information from previously arrived records:

- Counting orders by `customerId`.
- Summing amounts by account.
- Keeping the latest state of an entity.
- Joining an order stream with a customer table.
- Calculating total revenue over the last 5 minutes.
- Grouping events belonging to the same user session.

A State Store is the abstraction Kafka Streams uses to store and access state data during processing. Stores are attached to the topology and the tasks executing the topology. Each task typically owns a slice of state corresponding to the input partitions that the task processes.

```text
Input topic: orders (6 partitions)
                 |
                 v
          Kafka Streams topology
                 |
        +--------+--------+
        |        |        |
        v        v        v
      Task 0   Task 1   Task 2
        |        |        |
        v        v        v
   Local store Local store Local store
   partition 0 partition 1 partition 2
        |        |        |
        +--------+--------+
                 |
                 v
       Changelog topic in Kafka
```

The diagram simplifies task distribution. A single task can process multiple partitions and own multiple state stores; the actual number of tasks depends on the topology, source topics, and repartition topics.

### 1.1. Why Not Just Use a Java Variable or `HashMap`?

A variable or `HashMap` in a service exists only inside that process. It does not automatically know which partitions are moved to another instance during a rebalance, has no mechanism to restore from Kafka, and does not manage state lifecycle per task.

State Stores integrate with Kafka Streams to:

- Bind state to tasks and input partitions.
- Store data locally using an appropriate store implementation.
- Write a changelog to recover state after failures when logging is enabled.
- Hand off tasks/state when application instances change.
- Support stateful operations in the DSL and Processor API.
- Provide APIs to query state by store name/type.

### 1.2. A State Store Is Not a Kafka Topic

State Stores are typically read/written directly within the local process while a task processes records. A changelog topic is a Kafka log used for restoring and synchronizing state. Business topics hold input/output events, whereas changelog topics store state changes in Kafka Streams' internal format.

Do not use changelog topics as business data APIs, and do not modify records in a changelog using an application producer.

## 2. In-Memory Store vs. Persistent Store

Kafka Streams can use stores residing in memory or persistent stores on local disk.

### 2.1. In-Memory State Store

An in-memory store keeps keys/values in the process's RAM. For example, `Stores.inMemoryKeyValueStore("recent-orders")` creates a memory-based key-value store.

Advantages:

- Fast access, avoiding disk I/O overhead for basic store operations.
- Simple structure, suitable for small state.
- No need to manage local database file sizes.

Trade-offs:

- Capacity is limited by heap/RAM.
- State is lost when the process or machine stops.
- Large state can cause garbage collection, memory pressure, or `OutOfMemoryError`.
- If changelog is enabled, restarting can still restore state from Kafka, but it requires time and network/CPU resources.

In-memory does not mean state is unrecoverable. Recoverability depends on changelog logging and having a source capable of rebuilding state, not solely on local storage location.

### 2.2. Persistent State Store

A persistent store saves state on local disk. In Kafka Streams, default persistent key-value/window/session stores typically use RocksDB as the storage engine (a native library). The store retains data across process restarts if the local directory still exists.

Advantages:

- Can store state larger than the Java heap limit.
- Reduces pressure from holding all state in the Java heap.
- Suitable for aggregations, joins, and lookups with substantial state.
- Restarting on the same machine can reuse local state and reduce the amount of data needing restoration.

Trade-offs:

- Requires disk space, IOPS, and file management.
- Incurs serialization, RocksDB compaction, and native memory costs.
- A full disk or slow filesystem can stall tasks or increase latency.
- Local disk failure still requires a changelog for recovery.

A persistent store does not mean state is replicated across multiple machines. It only means data is stored locally on a persistent storage engine.

### 2.3. Comparison

| Criterion | In-memory | Persistent (typically RocksDB) |
|---|---|---|
| Local storage | RAM | Local disk, with RAM cache |
| Capacity | Limited by memory | Limited by disk and system resources |
| Latency | Typically low for small state | Adds storage/compaction overhead; cache can reduce disk reads |
| Java heap | Can grow with state | Can keep heap lower, but still uses native memory/cache |
| Process restart | Local state lost; typically restores from changelog if enabled | Can reopen existing local state; restores missing portion if needed |
| Machine/local disk loss | Must restore from changelog or rebuild source | Must restore from changelog or rebuild source |
| Best suited for | Small, temporary state, labs | Large state, common production applications |

Do not choose a store based solely on `get/put` operation benchmarks. You must also measure restore, compaction, write amplification, disk throughput, heap/native memory, and latency under realistic load.

## 3. Persistence and Fault Tolerance Are Two Different Concepts

This is the most important point when designing a State Store.

- **Local persistence:** state remains on disk after a process restarts on the same machine.
- **Changelog fault tolerance:** state changes are written to Kafka so state can be recovered when local state is lost or a task moves to another instance.
- **Rebuild from source:** the application can recreate state by replaying input topics if the topics still retain enough data and the topology is deterministic.

These three mechanisms can coexist, but they do not replace one another.

### 3.1. An In-Memory Store Can Be Fault-Tolerant

If an in-memory store has changelog logging enabled, every state change is written to the changelog topic via Kafka Streams mechanisms. When an instance is lost, a new task can rebuild the store by reading the changelog. The local in-memory copy is lost, but the logical state still has a recovery path.

If logging is disabled and there is no sufficient input source to rebuild, state can be permanently lost when the process/machine is lost.

### 3.2. A Persistent Store Still Needs a Changelog

RocksDB keeps state on local disk, but a disk can fail, a pod can be replaced, a volume can be deleted, or the instance may no longer be used for that task. The changelog provides a replayable copy from the Kafka cluster.

Do not treat a persistent local directory as the sole backup for production state.

### 3.3. When to Disable the Changelog?

You can disable logging for a store when the application accepts that the store will be recreated from another source or is merely a disposable cache. For example, a lookup cache can be reloaded from a database/source topic.

Before disabling logging, answer:

1. If all local state is lost, is there a source to rebuild it accurately?
2. Do the input topics have long enough retention to replay?
3. Will rebuilding produce side effects or duplicate outputs?
4. Does the rebuild time meet the RTO?
5. Does the state contain information that has already been deleted from the current source?

If there are no clear answers, keep changelog logging enabled.

## 4. Types of State Stores

Kafka Streams provides the following main abstractions for stateful processing.

### 4.1. KeyValueStore

Stores one current value per key. Suitable for:

- Event counts per customer.
- Current balance per account.
- Latest status per order ID.
- Unbounded aggregations over time (until explicit tombstones/cleanup).

The general API includes `get(key)`, `put(key, value)`, `delete(key)`, and range/all iterators depending on the implementation.

### 4.2. WindowStore

Stores multiple values by key and timestamp/window. Suitable for:

- Counting events over the last 5 minutes.
- Summing revenue in 1-minute windows.
- Storing data for windowed aggregations or time-based queries.

A window store has retention to purge old data outside the required scope. You must account for window size, grace period, and query/replay requirements.

### 4.3. SessionStore

Stores sessions per key, typically defined by start and end times. Suitable for grouping a user's activity into sessions based on an inactivity gap.

Session windows can be extended when new events arrive within the grace/merge rules. Therefore, the state store must manage multiple sessions for the same key and support merging sessions.

### 4.4. Timestamped and Versioned Stores

Some Kafka Streams APIs/versions provide stores that keep timestamps alongside values or maintain multiple versions over time, such as `TimestampedKeyValueStore` and `VersionedKeyValueStore`. They support semantics such as point-in-time queries or out-of-order handling in certain joins/tables.

Specific capabilities, retention, and APIs depend on the Kafka Streams version. When using versioned stores, check minimum version requirements and DSL operator semantics rather than assuming they behave identically to regular `KeyValueStore`s.

### 4.5. Choosing a Store Type

| Use Case | Typically Suitable Store |
|---|---|
| One current value per key | KeyValueStore |
| Aggregation by time window | WindowStore |
| Grouping activity by session | SessionStore |
| Need timestamp metadata or versions over time | Timestamped/Versioned store if supported by version |
| Small rebuildable cache | In-memory KeyValueStore, consider logging disabled |
| Large production state | Persistent store with changelog |

## 5. Declaring Stores in the Kafka Streams DSL

The DSL typically creates state stores automatically for aggregations, joins, and window operations. You can name and configure the store via `Materialized`.

### 5.1. Counting Events and Materializing into a Store

```java
StreamsBuilder builder = new StreamsBuilder();

KStream<String, String> events = builder.stream(
    "orders",
    Consumed.with(Serdes.String(), Serdes.String())
);

KTable<String, Long> orderCounts = events
    .groupByKey()
    .count(
        Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as("order-counts")
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
    );

orderCounts.toStream().to(
    "order-counts-output",
    Produced.with(Serdes.String(), Serdes.Long())
);
```

`Materialized.as("order-counts")` names the store. `withKeySerde` and `withValueSerde` specify how to serialize the state and changelog keys/values. The store name must be stable because it can participate in the changelog topic name and store queries.

### 5.2. Why Does `count()` Create State?

When receiving an event with key `ORD-101`, Kafka Streams must read the current count, increment it, and save it back. The state store holds the latest count per key. Without a store, the application cannot compute cumulative totals across multiple records and restarts.

A `KTable` represents the updated result per key; the output stream from `toStream()` emits changes to the table, not necessarily a full snapshot on every event.

### 5.3. Choosing a Persistent or In-Memory Store

For custom stores, you can choose a store supplier. Some DSL operators select a default implementation automatically; check the `Materialized` API for your version when specifying a particular supplier.

The manual store declaration example in the Processor API section below shows how to explicitly choose `Stores.inMemoryKeyValueStore()` or `Stores.persistentKeyValueStore()`.

### 5.4. Store Name Is Part of the Operational Contract

Renaming a store can cause Kafka Streams to treat it as a different store, create a new changelog topic, or require restoring/rebuilding state. Do not rename a store during a simple refactor if there is large production state without a migration plan.

Similarly, changing `application.id` creates a different application namespace for consumer groups and internal topics. This can cause the new application to reprocess inputs and create new state instead of continuing with the old state.

## 6. Manually Creating State Stores with the Processor API

When the DSL is not flexible enough, the Processor API lets you define processors and access state stores directly.

### 6.1. Creating a Persistent Store

```java
StoreBuilder<KeyValueStore<String, Long>> countsStore =
    Stores.keyValueStoreBuilder(
        Stores.persistentKeyValueStore("custom-counts"),
        Serdes.String(),
        Serdes.Long()
    );

builder.addStateStore(countsStore);
```

`persistentKeyValueStore` requests a persistent store; Kafka Streams typically uses the RocksDB implementation by default. `addStateStore` registers the store with the topology.

### 6.2. Choosing an In-Memory Store

Replace the supplier with:

```java
Stores.inMemoryKeyValueStore("custom-counts")
```

The rest—such as key/value Serdes and `addStateStore`—remains the same. If default changelogging is enabled for the store builder, the in-memory store can still be restored from Kafka.

### 6.3. Processor Using a Store

Illustrative example using the new Processor API:

```java
public class CountProcessor
        implements Processor<String, String, String, Long> {

    private ProcessorContext<String, Long> context;
    private KeyValueStore<String, Long> store;

    @Override
    public void init(ProcessorContext<String, Long> context) {
        this.context = context;
        this.store = context.getStateStore("custom-counts");
    }

    @Override
    public void process(Record<String, String> record) {
        String key = record.key();
        if (key == null) {
            return;
        }

        Long current = store.get(key);
        long next = current == null ? 1L : current + 1L;
        store.put(key, next);

        context.forward(new Record<>(key, next, record.timestamp()));
    }
}
```

Attaching the processor to the store:

```java
builder.stream("order-events", Consumed.with(Serdes.String(), Serdes.String()))
    .process(
        CountProcessor::new,
        Named.as("count-orders"),
        "custom-counts"
    )
    .to("order-counts", Produced.with(Serdes.String(), Serdes.Long()));
```

This is the new Processor API using generic input and output keys/values. Older versions have a different Processor API; do not mix the old `Processor` with the new `Processor<KIn,VIn,KOut,VOut>` in the same example. Use the API matching your Kafka Streams dependency.

### 6.4. How Is a Store Attached to a Processor?

The store name passed to `process(..., "custom-counts")` must match a store registered with `builder.addStateStore()`. Kafka Streams provides the store to the task/processor according to the topology. Do not create a global `HashMap` to replace a state store when partition isolation and recovery are needed.

### 6.5. Store Lifecycle

The framework manages opening, restoring, flushing, and closing the store according to the task lifecycle. In the Processor API, retrieve the store inside `init()` after the context is provided. Do not retain a store reference across task migrations or manually close the store from a processor if the framework owns that lifecycle.

## 7. Changelog Topics and State Recovery

### 7.1. What Is a Changelog?

When logging is enabled, Kafka Streams writes state changes to a changelog topic. For a `KeyValueStore`, the changelog typically stores updates by key; compaction retains the latest value per key, and tombstones represent deletions.

The changelog helps recreate local state by replaying recorded changes. It is the recovery source when local state is lost, a task moves to another instance, or the application starts on a new machine.

```text
Task processes input
      |
      +----> Local State Store
      |
      +----> Changelog topic (Kafka)
                    |
                    v
              Replicated log
                    |
          local state lost / task move
                    |
                    v
              Restore consumer
                    |
                    v
             Rebuild local store
```

### 7.2. Changelog Topics Are Managed Automatically

Kafka Streams typically creates internal changelog topics based on `application.id` and the store name. The exact naming is a framework detail; do not hard-code internal topic names in business code.

Changelog topics need appropriate replication and configuration. Kafka Streams has a `replication.factor` configuration for internal topics; set production values based on broker count and availability requirements, typically not leaving low lab-environment defaults.

Do not delete a changelog topic while the application still needs that state. If the changelog is lost, local stores may continue temporarily, but the ability to restore after local state loss will be compromised.

### 7.3. Logging Enabled/Disabled

With a store builder, you can control changelogging:

```java
StoreBuilder<KeyValueStore<String, Long>> recoverableStore =
    Stores.keyValueStoreBuilder(
        Stores.persistentKeyValueStore("recoverable-counts"),
        Serdes.String(),
        Serdes.Long()
    ).withLoggingEnabled(Map.of());
```

Or disable logging:

```java
StoreBuilder<KeyValueStore<String, String>> cacheStore =
    Stores.keyValueStoreBuilder(
        Stores.inMemoryKeyValueStore("rebuildable-cache"),
        Serdes.String(),
        Serdes.String()
    ).withLoggingDisabled();
```

`withLoggingEnabled()` is typically the default for store builders, but declaring it explicitly makes the recovery requirement clear to readers. Only use `withLoggingDisabled()` when state can be safely recreated or state loss is acceptable.

### 7.4. Changelog Retention and Cleanup Policy

Key-value store changelogs typically use compaction to retain the latest state per key. Window/session stores have time-based retention semantics, so internal topics may need cleanup policies combining compaction and deletion depending on the store/version.

Do not blindly apply `cleanup.policy=delete` to all changelog topics. Deleting still-needed changelog records can cause incomplete restoration. Let Kafka Streams manage internal topic configurations, or only override them per documentation and clear requirements.

### 7.5. Serdes Must Be Stable

The changelog contains serialized bytes. When the application upgrades versions, the new state store must be able to read old bytes. If you change a Serde, schema, or field meaning, state migration is required:

- Maintain the ability to read the old format during a transition period.
- Use an appropriate version marker or schema registry.
- Alternatively, create a new store and rebuild from input topics.
- Test changelog restoration before rolling out widely.

Changing a Java class or object package does not automatically guarantee wire-format compatibility.

## 8. Restoration and Standby Replicas

### 8.1. When Is Restoration Needed?

Kafka Streams restores local state when:

- A task is assigned to a new instance that does not have a local store yet.
- The local state directory is deleted or corrupted/unusable.
- Some changelog partitions need replay to catch up state.
- The application is deployed on a new machine/container.

If the local persistent store is intact and matches the task, the framework can reuse the state and recover only the missing portion. Restore time depends on state size, changelog volume, network, disk, and processing speed.

### 8.2. Standby Tasks

Kafka Streams can maintain standby replicas of state stores on other instances. A standby task does not process input like an active task; it tails the changelog to keep its local state close to the active task.

When an active task is lost, the standby can be promoted, reducing the amount of restoration required before resuming processing.

Configure with a setting such as:

```properties
num.standby.replicas=1
```

Standby replicas increase redundancy but consume extra CPU, disk, network, and broker resources. Sufficient instances are needed to place active and standby tasks on different processes/hosts.

### 8.3. Standby Does Not Replace the Changelog

Standby replicas also rely on the changelog to update state. If all local copies are lost, the changelog remains the restoration source. Standby is a way to reduce RTO, not an independent backup.

### 8.4. Choosing the Number of Standbys

| Setting | Impact |
|---|---|
| `num.standby.replicas=0` | Fewer resources; failover may require restoring full state |
| `num.standby.replicas=1` | Keeps one standby copy per task when enough instances and suitable assignment exist |
| Multiple standbys | Increases availability, significantly increases storage cost and changelog traffic |

Standby assignment depends on the number of application instances, tasks, and the assignor. Setting the value to 1 does not guarantee every task always has a standby if the cluster lacks sufficient instances.

## 9. Local State Directory and `state.dir` Configuration

### 9.1. `state.dir`

Kafka Streams uses `state.dir` as the root directory for storing local state, metadata, and store data. It can be configured as:

```properties
state.dir=/var/lib/order-streams/state
```

Each application instance needs an appropriate local directory with read/write permissions. Do not let multiple independent processes share the same state directory in a way that causes file lock conflicts or data overwrites.

### 9.2. Local Disk and Containers

For containers/Kubernetes:

- Use local volumes or storage appropriate for RocksDB latency.
- Reserve capacity for store data, RocksDB compaction, changelog restoration, and temporary files.
- Ensure the user running the process has read/write permissions.
- Monitor disk usage and inodes.
- Understand whether pod restarts preserve or delete the volume.
- If a pod moves nodes and the local volume does not follow, prepare for restoration from the changelog.

Network filesystems have different latency/locking behavior than local disks. Use them only when requirements have been tested and the deployment is supported by Kafka Streams/RocksDB; by default, prefer local storage with stable performance.

### 9.3. Do Not Call `cleanUp()` Arbitrarily

`KafkaStreams.cleanUp()` deletes the application's local state directory. It is useful in tests or when intentionally rebuilding state, but it is not a normal restart operation.

If called in production, the application may have to restore full state from the changelog, slowing startup and increasing Kafka load. If the changelog is disabled or incomplete, state may be lost.

### 9.4. Is Backing Up the Local Directory Necessary?

The changelog is Kafka Streams' primary recovery mechanism when state logging is enabled. Backing up local directories may shorten recovery time in certain workflows, but backups must remain consistent with tasks/partitions and application versions. Do not copy a RocksDB directory while it is actively being written without a supported snapshot/backup procedure.

## 10. Caching and Write Amplification

### 10.1. State Store Cache

Kafka Streams provides caching for state stores. When multiple records update the same key within a period, the cache can coalesce changes before flushing them to the store/changelog. This reduces write counts and changelog record volume in some workloads.

For example, if a key is updated 100 times within a batch/cache window, downstream may observe only a few coalesced updates depending on KTable/cache semantics, rather than every intermediate update.

### 10.2. Cache Configuration

Example configuration used across many Kafka Streams versions:

```properties
cache.max.bytes.buffering=104857600
commit.interval.ms=1000
```

Configuration names and behavior may vary by Kafka Streams version; newer releases have dedicated state store cache configurations. Check `StreamsConfig` and the documentation for your exact version.

The cache uses shared memory per application and is distributed across threads/tasks/stores according to the implementation. Setting it too high can increase memory pressure; setting it too low can increase write/changelog traffic.

### 10.3. Record Cache Differs from RocksDB Block Cache

The Kafka Streams record cache coalesces updates and reduces flushes/writes to the store/changelog. The RocksDB block cache keeps blocks/indexes/filters in memory to speed up disk reads. These are two separate cache layers.

A single process can consume RAM for:

- Java heap and the Kafka Streams record cache.
- RocksDB block cache and memtables (native memory).
- Network buffers, producer/consumer buffers.
- JVM metadata, thread stacks, and direct buffers.

Looking only at heap usage is insufficient to understand total container memory consumption.

### 10.4. Balancing Cache and Latency

A large cache can reduce write amplification, but it changes flush timing and state/output visibility. For low-latency workloads, measure the time from input record to output/store query and choose commit/cache intervals based on your SLA.

Do not use caching as a substitute for durability. When atomic output/state/offset guarantees are required, configure the appropriate processing guarantee; caching is solely a performance optimization.

## 11. Window Stores and Retention

### 11.1. Windowed Aggregation

Example counting orders in 5-minute windows:

```java
KTable<Windowed<String>, Long> counts = events
    .groupByKey()
    .windowedBy(TimeWindows.ofSizeAndGrace(
        Duration.ofMinutes(5),
        Duration.ofMinutes(1)
    ))
    .count(
        Materialized.<String, Long, WindowStore<Bytes, byte[]>>as("orders-5m")
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
            .withRetention(Duration.ofHours(2))
    );
```

This example uses the modern DSL window API. Ensure retention is large enough for window size plus grace period and query requirements. If retention is too short, required state may be purged before late events are processed or before the application needs to query it.

### 11.2. Window Size, Grace, and Retention

- **Window size:** the duration of the event aggregation window.
- **Grace period:** the duration during which late-arriving events are still allowed to update the window.
- **Retention:** how long state/window data is retained after it is no longer needed for processing according to store semantics.

Retention should not be smaller than the minimum limit required by window/grace. The API may reject configurations that are too small or enforce version-specific limits. Choose a larger retention if historical queries or window auditing are needed.

### 11.3. Session Store

Session windows group events by key until an inactivity gap long enough to close the session occurs. A session store must maintain session start/end times, aggregates, and merge state when a new event bridges two sessions.

Session retention must be sufficient to support the session inactivity gap, grace period, and query requirements. Do not apply key-value store retention thinking when data has a time-based lifecycle.

### 11.4. Tombstones and Deleting State

In a key-value changelog, a tombstone represents key deletion and helps restoration remove old state. In window/session stores, cleanup is driven by retention and timestamps. Distinguish between deleting a business key and expiring state over time.

## 12. Querying State with Interactive Queries

### 12.1. Local Queries

State Stores are distributed across tasks/partitions on instances. A query sent to an instance can only read local state owned by that instance (or corresponding standby/readable replicas depending on API/version).

Example retrieving a read-only key-value store:

```java
ReadOnlyKeyValueStore<String, Long> store = kafkaStreams.store(
    StoreQueryParameters.fromNameAndType(
        "order-counts",
        QueryableStoreTypes.keyValueStore()
    )
);

Long count = store.get("ORD-101");
```

The store name must match `Materialized.as("order-counts")`. The queryable store type must match the materialized store type.

### 12.2. Querying Keys Owned by Another Instance

If a key is partitioned to a task on another instance, a local query on the current instance may not find the state or may report the store/partition unavailable. Interactive Queries require a routing mechanism:

1. Determine the key's partition using the appropriate partitioner/metadata.
2. Ask which Kafka Streams instance is active for that partition.
3. Call an internal endpoint on the instance owning the partition.
4. That instance reads its local store and returns the result.

You can configure `application.server` to advertise the instance endpoint and use metadata APIs such as `queryMetadataForKey()` depending on the version.

### 12.3. Interactive Queries Are Not an Automatic Distributed Database Cluster

Kafka Streams does not automatically create a distributed REST API for every state store. The application must build endpoints, authentication, routing, timeouts, retries, and handle rebalances where metadata changes.

If you need to query all state, you may have to fan out across instances or materialize data to an appropriate database/search system. Do not scan all store partitions through a single endpoint as if they all resided on one node.

### 12.4. Reading and Writing State

External business queries typically use the read-only store interface. Do not manually modify state stores from a REST controller or arbitrary thread while Kafka Streams is processing tasks. Mutating outside tasks can break ordering, changelog consistency, and thread safety.

If state must be modified, emit a command/event into an input topic or use a well-designed interaction mechanism to mutate state within the topology context.

## 13. Configuration and Application Example

### 13.1. Kafka Streams Configuration

Example properties:

```properties
application.id=order-analytics
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
state.dir=/var/lib/order-analytics/state
replication.factor=3
num.stream.threads=3
num.standby.replicas=1
processing.guarantee=exactly_once_v2
```

Meaning:

- `application.id`: identifies the application and serves as the consumer group and internal topics namespace.
- `state.dir`: local state directory.
- `replication.factor`: replication factor for internal topics created by Kafka Streams, depending on version/config.
- `num.stream.threads`: number of stream threads per application instance.
- `num.standby.replicas`: desired number of standby tasks.
- `processing.guarantee`: processing semantics; `exactly_once_v2` requires compatible broker/client versions.

Do not set different `application.id` values across instances of the same logical application. If they differ, they operate as separate applications/consumer groups.

### 13.2. Creating KafkaStreams

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "order-analytics");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(StreamsConfig.STATE_DIR_CONFIG, "/var/lib/order-analytics/state");
props.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, 3);
props.put(StreamsConfig.NUM_STANDBY_REPLICAS_CONFIG, 1);
props.put(StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
    StreamsConfig.EXACTLY_ONCE_V2);

KafkaStreams streams = new KafkaStreams(builder.build(), props);
streams.start();
```

In a real application, add an uncaught exception handler, state listener, shutdown hook, and close `KafkaStreams` with a timeout. Do not call `start()` multiple times on the same object.

### 13.3. Graceful Shutdown

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    streams.close(Duration.ofSeconds(30));
}));
```

Graceful close gives Streams a chance to stop threads and flush/commit according to the lifecycle. If a process is killed with `-9` or loses power, Kafka Streams relies on changelogs/offset transactions to recover according to its processing guarantee.

Do not call `cleanUp()` inside a normal shutdown hook; close and cleanup are two different operations.

## 14. RocksDB and Storage Optimization

### 14.1. What Is RocksDB in Kafka Streams?

RocksDB is an embedded key-value storage engine running in the same process, using native code and storing data on local disk. Kafka Streams uses RocksDB for many default persistent state stores.

RocksDB uses memtables, SST files, a block cache, and compaction. Therefore, performance depends on both memory and disk, not just the Java heap.

### 14.2. Disk Capacity

Initial estimation:

```text
local_state_disk
  >= active_store_data
     + standby_store_data
     + compaction_headroom
     + restore_and_temporary_space
     + operational_margin
```

State size must be calculated based on the number of partitions/tasks assigned to an instance. During a rebalance, an instance may temporarily hold extra state/restore data. Setting disk quotas equal only to current logical state size easily causes disk exhaustion during compaction or restoration.

### 14.3. Tuning RocksDB

Kafka Streams supports configuring RocksDB via `RocksDBConfigSetter` in versions with the corresponding API. You can tune block cache, write buffers, compression, and several other options.

Do not increase cache or write buffers arbitrarily. Total native memory can exceed container limits even when JVM heap remains low. Benchmark with realistic workloads and monitor RSS/container memory.

### 14.4. Disk I/O and Compaction

Monitor:

- Disk read/write latency and throughput.
- IOPS, queue depth, and filesystem utilization.
- RocksDB compaction duration/backlog if metrics are available.
- State store put/get latency.
- Restore throughput and time for tasks to transition to RUNNING.
- Disk free space and inodes.

If disk is slow, increasing the number of stream threads can worsen the situation because multiple tasks contend for I/O.

## 15. Monitoring State Stores and Restoration

Monitor state stores across multiple layers.

| Layer | Signals to Monitor | Meaning |
|---|---|---|
| Kafka Streams app | State, rebalances, thread count, task assignment | Whether the application is stable |
| State store | Store size, put/get latency, open/close errors | Whether the store is functioning properly |
| Restore | Restore rate, total restore records/latency, restore duration | How long tasks take to become ready |
| Changelog topic | Partition count, replication, ISR, end offset | Whether the recovery source is healthy |
| Local storage | Disk usage, I/O latency, native memory | Whether the store is resource-constrained |
| Standby | Standby lag and assignment | Whether failover can recover quickly |

JMX metric names change across Kafka versions. Check actual MBeans rather than hard-coding metric names from an older guide.

### 15.1. Recommended Alerts

- Disk free space below safe threshold.
- Restore duration spikes after deploy/rebalance.
- Changelog topic under-replicated or missing ISR.
- State store open/restore failure.
- Standby lag exceeds failover objective.
- Repeated rebalances causing continuous task migration.
- Native memory/RSS rising while heap does not grow proportionally.
- Input lag rising simultaneously with RocksDB latency.

## 16. Common Pitfalls and Anti-Patterns

| Anti-Pattern | Consequence | Recommended Practice |
|---|---|---|
| Using a global `HashMap` instead of a State Store | State is not tied to tasks/partitions and is lost on restart | Use stores managed by Kafka Streams |
| Assuming persistent stores do not need changelogs | Local disk loss means state loss | Enable changelog or have a verified rebuild plan |
| Disabling logging for critical state | Cannot restore when local state is lost | Keep changelog fault tolerance |
| Choosing in-memory for very large state | Heap pressure and GC pauses | Use persistent store or design smaller state |
| Choosing RocksDB without monitoring disk | Disk full, slow compaction, task failures | Provision disk headroom and monitor I/O |
| Renaming stores arbitrarily | Creates new state/changelog or forces rebuild | Treat store name as operational identity |
| Changing Serde without migration | Restoring old bytes fails or corrupts data | Keep compatible reader or rebuild new store |
| Deleting changelog topic to reset | Loss of recovery source | Use a planned migration/rebuild |
| Calling `cleanUp()` on normal restart | Forces full state restoration, slow startup | Only clean up when intentionally rebuilding/testing |
| Sharing `state.dir` across multiple processes | File locks/local state conflicts | Dedicated directory per instance |
| Increasing standby replicas without sizing resources | Increases disk, network, and broker load | Size based on RTO and cluster capacity |
| Querying local store from any instance | Misses partitions owned by other nodes | Use Interactive Query metadata and routing |
| Writing state from arbitrary REST threads | Race conditions and changelog inconsistency | Send commands into topology or supported APIs |
| Assuming cache provides durability | State/output may not be committed as expected | Configure proper processing guarantees and changelog |

## 17. Testing State Stores

### 17.1. Topology Unit Tests

`TopologyTestDriver` supports testing topologies and state stores without a real Kafka broker in many cases. You can:

- Feed records into a test input topic.
- Read output topics.
- Retrieve stores by name and inspect state.
- Test window/session aggregations with specific timestamps.
- Test null keys, tombstones, and late events.

General example:

```java
try (TopologyTestDriver driver = new TopologyTestDriver(
        builder.build(), testProperties)) {

    TestInputTopic<String, String> input = driver.createInputTopic(
        "orders", new StringSerializer(), new StringSerializer());

    input.pipeInput("ORD-101", "created");
    input.pipeInput("ORD-101", "paid");

    KeyValueStore<String, Long> store = driver.getKeyValueStore("order-counts");
    assertEquals(2L, store.get("ORD-101"));
}
```

Test driver APIs and store retrieval methods must match your Kafka Streams version. This tests topology/state logic; it does not prove actual restoration from a broker changelog.

### 17.2. Integration Tests

With a real broker or equivalent Kafka test environment, verify:

- Changelog topic is created with proper replication.
- Application restarts recover state.
- Deleting the local state directory in test triggers restoration from the changelog.
- Worker/task rebalances do not lose state.
- Standbys stay updated and can be promoted.
- `exactly_once_v2` preserves output/changelog/offset transaction semantics.
- New schema/Serde versions can read old changelogs.

Do not delete local state or changelogs in production just to test restoration. Perform fault injection in a staging environment with controlled data.

## 18. State Store Failure Runbook

When a topology fails to start or state is incorrect, proceed in order:

1. Record `application.id`, store name, task/partition, and failure timestamp.
2. Check the Kafka Streams state listener, thread exceptions, and restore logs.
3. Check `state.dir`, filesystem permissions, free disk space, and native memory.
4. Verify the changelog topic exists and partitions/replication/ISR are healthy.
5. Verify `Serde` and schema compatibility with older changelog bytes.
6. Check whether `application.id` or store name was changed unexpectedly.
7. Check rebalances, standby assignment, and restore lag.
8. If local state is corrupted, stop the instance per runbook and let the framework restore from the changelog.
9. Only clean up local state once you confirm the changelog/source rebuild is complete.
10. After recovery, verify outputs, state values, input lag, and business invariants.

If the changelog is also lost or incomplete, evaluate rebuilding from input topics. If input retention is insufficient, state may not be accurately recreatable; recover from backup/audit sources or another system of record.

## 19. Design and Operations Checklist

- Store type fits semantics: key-value, window, session, or versioned.
- In-memory vs. persistent chosen based on state size, latency, and resources.
- Critical state has changelog logging or a tested rebuild plan.
- Store name and `application.id` are managed as operational identities.
- Key/value Serdes are stable with a schema evolution plan.
- Changelog internal topics have appropriate replication factors and ACLs.
- Window/session retention covers window size, grace, and query windows.
- `state.dir` is dedicated per instance with proper disk and permissions.
- Local state and changelogs are never deleted arbitrarily.
- Cache, RocksDB native memory, and Java heap are accounted for together in the memory budget.
- Standby replicas are chosen based on RTO and actual instance counts.
- Interactive Queries include routing to the partition-owning instance.
- Stores are never mutated from threads outside the task lifecycle.
- Metrics exist for restoration, changelog health, disk, state size, and standby lag.
- Topology unit tests and restore/rebalance integration tests are in place.
- A recovery runbook and store/schema migration procedure exist.

## 20. Self-Check Questions

1. What problem do State Stores solve in Kafka Streams?
2. Why do stateful aggregations require a state store while stateless `map` does not?
3. How do in-memory stores and persistent stores differ in local storage?
4. Why does persistent local state still need a changelog?
5. Can an in-memory store be fault-tolerant? Under what condition?
6. When can changelog logging be disabled?
7. How do `KeyValueStore`, `WindowStore`, and `SessionStore` differ?
8. What role does `Materialized.as()` play?
9. Why must Serdes remain compatible with older changelogs?
10. How do changelog topics help restore tasks?
11. How do standby tasks differ from active tasks?
12. What is `state.dir` used for and why should it not be shared across processes?
13. Why is `cleanUp()` not a normal restart operation?
14. How does the Kafka Streams record cache differ from the RocksDB block cache?
15. How do window size, grace period, and retention relate to one another?
16. How do Interactive Queries route requests to the partition-owning instance?
17. Why do heap metrics fail to reflect RocksDB's full memory footprint?
18. Which scenarios should be tested to verify state restoration?

## Conclusion

State Stores enable Kafka Streams to perform aggregations, joins, and operations that require remembering data. In-memory stores fit small state and fast access; persistent stores typically use RocksDB to hold large state on local disk. Local persistence and fault tolerance are two separate layers: the changelog topic is the recovery source when local state is lost, while standby replicas reduce failover time. Choosing a store must be paired with stable Serdes, retention, caching, `state.dir`, replication, monitoring, and restoration procedures. When deployed properly, stateful topologies recover cleanly across restarts and rebalances while keeping business state consistent.
