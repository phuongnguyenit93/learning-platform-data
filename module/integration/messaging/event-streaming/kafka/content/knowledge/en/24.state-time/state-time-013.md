# Controlling State Store Size and Handling Key Skew

Kafka Streams stores local state to execute aggregations, counts, joins, windows, and deduplication. When key counts grow or a handful of keys receive the bulk of traffic, state stores can consume excessive RAM/disk, tasks slow down, and recovery times after rebalances lengthen.

For stable operations, distinguish two separate problems:

- **Oversized state store**: too many keys, windows retained too long, bloated values, or unpurged stale data.
- **Key skew**: a small number of keys receive a disproportionate share of records, turning one partition/task into a hotspot even when total state size is modest.

Both issues can occur together, yet their solutions differ. Reducing retention bounds state over time; key salting and multi-stage aggregations spread hot-key load. Adding partitions or workers only helps when key distribution and topology structure allow utilizing those new resources.

## 1. State Stores in Kafka Streams

State stores are where Kafka Streams holds data across multiple records. Examples:

- `count()` stores record counts per key.
- `aggregate()` stores aggregated results per key.
- `reduce()` stores combined results.
- Windowed aggregations store results by key and time window.
- Joins maintain state stores holding both sides over the required time span.
- Deduplication stores markers of already-processed events to detect duplicates.

For stateless topologies like `filter`/`map`/`mapValues`, applications need no store to remember state between records. When introducing `aggregate`, `join`, or `window`, Kafka Streams must maintain state to compute subsequent results.

~~~mermaid
flowchart LR
    IN["Input topic"] --> P["Kafka Streams task"]
    P --> A["Aggregate / Join / Window"]
    A <--> S["Local state store"]
    S --> C["Changelog topic"]
    A --> OUT["Output topic"]
    C --> R["Restore / standby task"]
~~~

State stores are typically divided by task and partition. One Kafka Streams instance can run multiple stream threads; each thread executes one or more tasks. A task owns input partitions and their corresponding state stores. When a partition moves to another instance, the task's state can be restored from the changelog topic.

### Common Types of State Stores

| Store Type | Stored Data | Usage Example |
|---|---|---|
| Key-value store | One current value per key | Customer counts, order statuses |
| Window store | Values by key and time window | Total revenue every 5 minutes |
| Session store | Activity sessions by key and inactivity gap | User sessions |
| In-memory store | State inside process memory | Small, low-latency rebuildable state |
| Persistent store | State on local disk, typically RocksDB | State larger than RAM, recoverable via changelog |

A persistent store does not mean data lives solely on local disk. Kafka Streams typically writes to a changelog topic so state can be recovered if tasks migrate hosts or local state is lost. Treat local stores as a task's working copy and the changelog as the configured recovery source.

## 2. How Do State Stores Grow?

State size depends on active key counts, key/value sizes, active window counts, store metadata, and RocksDB overhead.

An initial estimate:

\[
S \approx N_k \times (K + V + M) \times W \times F
\]

Where:

- \(N_k\): number of unique retained keys.
- \(K\): average serialized key size.
- \(V\): average serialized value size.
- \(M\): average overhead for indexes, metadata, and store structures.
- \(W\): number of retained versions/windows per key; close to 1 for non-windowed/non-versioned key-value stores.
- \(F\): headroom factor for indexes, compaction, write amplification, and temporary files.

This formula is for preliminary planning only. RocksDB also holds data in memtables, block caches, SST files, and compaction; disk usage and RAM usage are not equal.

For example, 5 million customer keys where each key/value plus metadata averages 300 bytes:

\[
5{,}000{,}000 \times 300 \approx 1.5\text{ GB}
\]

This is only raw estimated payload. Add overhead for RocksDB, changelogs, caching, compaction, and safety margins. If the same keys each retain 12 active windows, state can grow many times larger than a plain key-value store.

When capacity planning, budget three separate layers: local state per Kafka Streams instance, changelog topics on Kafka brokers (multiplied by replication factor), and temporary space for restoration/compaction. Never lump them into a single RAM figure because they occupy different storage tiers.

### Causes of State Growth

- High-cardinality data: every event introduces a new key.
- Window retention set far longer than business requirements.
- Large grace periods keeping old windows open waiting for late events.
- Values storing bloated payloads or unnecessary fields.
- Deduplication stores retaining event IDs for too long.
- Session stores holding too many unexpired sessions.
- Input topics with unstable keys splitting one entity into multiple keys.
- Multiple state stores duplicating nearly identical data.

Not every large state store is a bug. If business logic needs history over a defined time range, state must be sized to support it. The goal is bounded, predictable state growth.

## 3. Distinguishing High Cardinality from Hot Keys

Two skewed workload patterns are often confused:

| Characteristic | High Cardinality | Hot Key / Key Skew |
|---|---|---|
| Symptom | Huge number of unique keys | A few keys receive most records |
| Primary impact | Large state store, many entries, heavy disk I/O | One task/partition overloaded |
| Partition count | Can distribute evenly if keys are well-formed | Adding partitions cannot split a single key |
| Mitigation | Reduce key cardinality, retention, payloads, windows | Key salting, pre-aggregation, multi-stage processing |
| Example | Every request ID creates a dedup entry | One customer or merchant generates most events |

Examples:

- One million users each sending 10 events/day: high cardinality, yet load can spread evenly.
- One merchant receiving 40% of all events: hot key, even if total merchants number only a few thousand.

High cardinality primarily inflates store size. Hot keys primarily force one task to process far more records than peers; a hot key's store may hold just one entry, yet that entry is updated relentlessly.

## 4. Measuring Size and Detecting Abnormal Store Growth

Do not wait until workers run out of disk or OOM before acting. Monitor per instance, thread, task, and store:

- Directory sizes under `state.dir` and per task directory.
- RocksDB/SST file sizes and block cache usage.
- Estimated entry/key counts in stores.
- Put, get, delete, flush, and compaction rates.
- State restoration throughput and duration.
- Changelog topic throughput, lag, and size.
- Active window/session counts.
- Partition/task counts and record distribution across partitions.

Kafka Streams exposes metrics via JMX and the metrics recording API. Exact metric names vary by version and store type; filter by `state-store`, `stream-thread`, `task`, and `rocksdb` scopes where available. Never rely on a single aggregate metric to conclude a store is full.

### Distinguishing Disk, Cache, and Logical State

| Measurement | Indicates | Cannot Directly Conclude |
|---|---|---|
| Disk usage of state directory | Size of local stores and related files | Exact logical key count |
| RocksDB block cache | Blocks currently cached in RAM | Total store size |
| Changelog topic size | Recovery data stored in Kafka | Point-in-time local store size |
| Restore lag/time | Cost of state recovery | Current key skew severity |
| Input records per partition | Traffic distribution across partitions | Unique key count in a partition |

To detect hot keys, collect key or key-group histograms. Sample at producers, use business metrics by customer/merchant, or run a separate profiling topology. Avoid logging every key in production, as that adds overhead and risks exposing sensitive data.

## 5. Bounding State with Window Size, Grace, and Retention

Windowed aggregations are often the fastest-growing source of state. Distinguish three concepts:

- **Window size**: the span over which data is grouped into a window.
- **Grace period**: how long late-arriving records are allowed after window end.
- **Retention**: how long the state store retains windows for querying/recovery before they can be purged.

For time windows, retention must cover window plus grace per Kafka Streams requirements. Never set retention shorter than the time needed to accept late events or query results.

Example counting orders per customer in 5-minute windows, allowing 1-minute late events:

~~~java
KTable<Windowed<String>, Long> orderCounts =
    orders
        .groupByKey(Grouped.with(Serdes.String(), orderSerde))
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)
            )
        )
        .count(
            Materialized
                .<String, Long, WindowStore<Bytes, byte[]>>as(
                    "orders-count-by-customer"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
                .withRetention(Duration.ofMinutes(30))
        );
~~~

30-minute retention in this snippet is an illustrative choice exceeding the 5-minute window plus 1-minute grace. Actual production values must reflect query durations, late-event requirements, recoverability, and storage policies.

This illustrative code requires the corresponding imports from `java.time`, `org.apache.kafka.common.utils.Bytes`, `org.apache.kafka.streams.kstream`, and `org.apache.kafka.streams.state`, along with an application-defined `orderSerde`. If the store is queried via Interactive Queries, retention must also cover the span APIs need to answer queries.

If only the last 5 minutes need aggregation, retaining daily or weekly windows wastes disk. Conversely, if reports query windows going back several hours, overly short retention loses needed state.

### Grace Is Not Retention

Grace determines when a window is considered closed for event-time processing. Retention determines how long window state stays in the store. Raising grace generally increases how long a window must be retained, yet the two settings should not be treated as identical.

Records arriving later than grace can be dropped from the windowed aggregate. Monitor dropped late records and confirm the timestamp extractor extracts accurate event times.

## 6. Bounding State for Key-Value Stores and Deduplication

Key-value stores do not expire entries automatically just because a key has not been updated recently. If business logic needs TTL, explicitly design an eviction/expiry mechanism:

- Use a window store if data follows a time-based lifecycle.
- Use a punctuator or Processor API to scan and delete expired entries.
- Store an expiration timestamp inside the value to identify entries for deletion.
- Emit proper tombstones/updates when state is backed by a changelog.

TTL logic example:

~~~java
record DedupEntry(long expiresAtMs) {}

// Idea: when processing an event, store eventId -> expiresAtMs.
// A periodic punctuator scans expired entries and deletes them from the store.
if (entry.expiresAtMs() <= context.currentSystemTimeMs()) {
    store.delete(eventId);
}
~~~

This is an illustrative logic snippet, not a complete processor. For large stores, avoid scanning every key every second, since scan cost scales with cardinality. Use window stores, expiry-bucket indexes, or partition/range-chunked scan schedules.

When using a persistent key-value store for deduplication, define clearly how long an event ID must be remembered. A 7-day TTL versus a 90-day TTL creates vastly different entry counts, disk sizes, and changelog traffic.

## 7. Shrinking Value Size and Store Count

State entries should retain only data required for calculations or queries.

For example, do not store an entire 20 KB Order JSON if the aggregate only needs customer ID and total amount. Store a compact structure instead:

~~~java
record CustomerTotals(long orderCount, long amountCents) {}
~~~

Ways to shrink footprint:

- Retain only fields needed for aggregations/joins.
- Normalize keys and avoid needlessly long string keys.
- Use compact numeric types instead of decimals/strings where domain rules allow.
- Avoid repeating bulky metadata inside every state value.
- Consolidate stores sharing the same lifecycle when topology and semantics permit.
- Remove unused stores/branches when refactoring topologies.
- Pick compact serializers such as Avro/Protobuf where schemas fit.

Never sacrifice correctness just to save bytes. For example, dropping currency codes while summing multi-currency amounts corrupts business results.

## 8. State Store Caching

Kafka Streams offers caching for state stores. Caching can coalesce multiple updates to the same key before flushing to the store/changelog, reducing write amplification and changelog records. Caching does not reduce the number of logical keys the store must maintain.

Check cache size configuration against your Kafka Streams version. Newer versions may use `statestore.cache.max.bytes`; older versions used `cache.max.bytes.buffering`. Never copy property names across major versions without checking the corresponding client documentation.

Configuration example for Kafka Streams versions supporting `statestore.cache.max.bytes`:

~~~java
Properties props = new Properties();
props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "orders-state-app"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put("statestore.cache.max.bytes", 64L * 1024 * 1024);
~~~

This snippet requires importing `java.util.Properties` and `org.apache.kafka.streams.StreamsConfig`.

Cache memory is shared per instance according to Kafka Streams mechanics; it is not a dedicated RAM budget per store. When increasing cache, account for heap, RocksDB block cache, thread stacks, producer/consumer buffers, and co-located JVM workloads.

Too small a cache increases flushes/changelog writes. Too large a cache adds heap pressure and GC pauses. Measure throughput, latency, heap usage, and store write rates before and after changes.

## 9. RocksDB and Local Disk

Kafka Streams' default persistent state stores typically use RocksDB. RocksDB stores data in a log-structured merge tree (LSM): writes go to memtables, flush to SST files, and compaction merges files.

Key characteristics to keep in mind:

- Sequential writes and compaction handle state larger than RAM.
- Reads may check multiple levels if caching is ineffective.
- Compaction incurs I/O and temporary disk overhead while merging files.
- Disk latency, IOPS, and free space directly affect tasks.
- Multiple stores/tasks on one instance contend for CPU, RAM, and disk.

Place `state.dir` on a volume with adequate capacity and IOPS:

~~~properties
state.dir=/var/lib/kafka-streams
num.stream.threads=4
num.standby.replicas=1
replication.factor=3
~~~

These values are examples only. `state.dir` must be writable with sufficient capacity for local state, changelog restoration, and temporary compaction files. Do not place state stores on ephemeral filesystems if workloads cannot tolerate post-restart restore times.

### Tuning RocksDB

Kafka Streams allows configuring RocksDB via `RocksDBConfigSetter` using `rocksdb.config.setter` to adjust options like write buffers, block cache, and table formats. This is low-level tuning; misconfiguration can inflate RAM, disk I/O, or degrade performance.

~~~java
public final class AppRocksDbConfig implements RocksDBConfigSetter {

    @Override
    public void setConfig(
            String storeName,
            Options options,
            Map<String, Object> configs) {

        options.setWriteBufferSize(16L * 1024 * 1024);
        options.setMaxWriteBufferNumber(3);
    }

    @Override
    public void close(String storeName, Options options) {
        // Release resources created by the setter if any.
    }
}
~~~

This is a minimal example; import `org.rocksdb.Options`, `org.apache.kafka.streams.state.RocksDBConfigSetter`, and `java.util.Map` in a full class definition. If allocating native RocksDB `Cache` or `Filter` objects, manage their lifecycle and close them properly; never allocate a separate unbounded native cache per store without a RAM budget.

Register the class:

~~~properties
rocksdb.config.setter=com.example.streams.AppRocksDbConfig
~~~

Measure baselines before tuning. Never increase write buffers or block caches blindly; each task/store can allocate native resources and push total RAM past expectations.

## 10. Changelog Topics, Restoration, and Standby Replicas

State stores can be recovered from changelog topics. When a task migrates to another instance, Kafka Streams reads the changelog to recreate local state. Large stores or uncompacted changelogs prolong restoration times.

Key configurations:

| Configuration | Effect |
|---|---|
| `application.id` | Identifies the application, consumer group, and state/internal topic namespace |
| `state.dir` | Local directory storing state stores |
| `replication.factor` | Replication factor for internal topics created by Kafka Streams |
| `num.standby.replicas` | Number of standby tasks maintaining updated state from changelogs |
| `commit.interval.ms` | Commit/flush interval per application semantics and config |

In production, internal changelog/repartition topics need replication factors aligned with desired durability and broker counts. Never leave low replication factors just because dev environments use one broker.

`num.standby.replicas` reduces failover time because standby tasks already keep state nearly current. In return, standbys consume CPU, disk, and network on peer instances. A standby replica is task state; it differs from Kafka partition replicas and does not replace changelog topic replication factors.

Keep `application.id` stable across restarts of the same application so Kafka Streams recognizes the group and state. Changing `application.id` creates a new application with separate internal topics and state namespaces, leading to reprocessing or extra state creation.

## 11. Detecting Key Skew in Topologies

Kafka partitioners typically route keyed records based on a hash of the key. Thus, all records sharing a key route to the same topic partition under the current partitioning scheme.

Example 12-partition topic:

~~~text
partition 0:  8% records
partition 1:  7% records
partition 2:  9% records
partition 3:  8% records
partition 4:  7% records
partition 5:  8% records
partition 6:  8% records
partition 7:  7% records
partition 8:  8% records
partition 9:  8% records
partition 10: 8% records
partition 11: 14% records
~~~

A 14% share versus ~8% may be minor variance or worth investigating depending on throughput. If one partition receives 50% of records, that indicates severe skew.

To diagnose:

1. Compare `records`/`bytes` in per partition.
2. Compare processing latency, task busy time, and consumer lag per task.
3. Sample high-frequency keys from producers or observability pipelines.
4. Inspect default keys like `UNKNOWN`, `GLOBAL`, or `ALL`, which can funnel many records into one partition. Separately check `null` keys: depending on the operator, keyless records may be skipped in grouping rather than forming a hot key.
5. Check whether one customer/merchant generates abnormal traffic.
6. Check whether keys collapse to a single common value after `selectKey`, `map`, or `groupBy`.

Do not inspect only application-wide total throughput. One instance can have idle CPU while the task owning a hot partition is completely saturated.

## 12. Why Adding Partitions or Stream Threads Does Not Always Fix Hot Keys

Increasing partition count spreads many distinct keys across more partitions. However, if a single key accounts for 40% of traffic, every record carrying that key still routes to the same partition under the same partitioner.

Similarly, increasing `num.stream.threads` only enables running more tasks in parallel. A task processing a specific input partition remains bound to a single task execution stream; adding threads does not split a single hot key across multiple independent tasks.

Increasing partitions can also alter key-to-partition mappings for new records, disrupting observed ordering when an entity moves to a different partition. Evaluate ordering and state migration before adding partitions to active topics.

Adding workers helps when existing tasks lack sufficient resources. It does not automatically parallelize stateful operations on a single key.

## 13. Key Salting to Spread Load

A common way to mitigate hot keys is adding a salt/bucket to the key. Instead of funneling all events for `customer-7` under one key, split them across multiple keys:

~~~text
customer-7#0
customer-7#1
customer-7#2
...
customer-7#15
~~~

Buckets can be derived by hashing the event ID or order ID:

~~~java
private static int bucketFor(String stableId, int bucketCount) {
    return Math.floorMod(stableId.hashCode(), bucketCount);
}

KStream<String, Payment> bucketed =
    payments.selectKey((key, payment) ->
        payment.customerId()
            + "#" + bucketFor(payment.paymentId(), 16)
    );
~~~

Events for the same customer spread across up to 16 buckets, allowing the first aggregation stage to run in parallel. Use a stable ID so replayed events land in the same bucket; never use random salts when idempotency is required.

### Salting Changes Semantics

After salting keys, the state store no longer holds one entry per customer, instead holding up to 16 entries per customer. If a total per customer is needed, a subsequent merge stage is required.

~~~mermaid
flowchart LR
    IN["Payment events<br/>customer-7"] --> SALT["Add bucket to key"]
    SALT --> P["Repartition"]
    P --> A["Partial aggregate<br/>customer-7#0..15"]
    A --> M["Merge partial results"]
    M --> OUT["Total by customer"]
~~~

Choose the bucket count based on partition count, throughput, and state cost. If the topic/repartition has only 4 partitions, 16 bucket keys will not yield 16 parallel tasks. Configure partition counts on the repartition topic where supported by the API/version.

Salting breaks global ordering among events for the same customer because they flow through different buckets/partitions. Apply it only when calculations are associative and do not require strict sequential processing per customer.

## 14. Two-Stage Aggregation Done Right

The example below illustrates the pattern:

1. Create key `customerId#bucket`.
2. Repartition by salted key.
3. Count payments per bucket.
4. Merge partial counts back per customer.

~~~java
KStream<String, Payment> bucketed = payments
    .selectKey((key, payment) ->
        payment.customerId()
            + "#" + bucketFor(payment.paymentId(), BUCKET_COUNT)
    )
    .repartition(
        Repartitioned
            .with(Serdes.String(), paymentSerde)
            .withNumberOfPartitions(BUCKET_COUNT)
    );

KTable<String, Long> partialCounts = bucketed
    .groupByKey(Grouped.with(Serdes.String(), paymentSerde))
    .count(
        Materialized
            .<String, Long, KeyValueStore<Bytes, byte[]>>as(
                "payment-count-by-customer-bucket"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
    );

KTable<String, Long> totalByCustomer = partialCounts
    .groupBy(
        (bucketKey, partialCount) -> KeyValue.pair(
            customerIdFromBucketKey(bucketKey),
            partialCount
        ),
        Grouped.with(Serdes.String(), Serdes.Long())
    )
    .aggregate(
        () -> 0L,
        (customerId, newPartial, total) -> total + newPartial,
        (customerId, oldPartial, total) -> total - oldPartial,
        Materialized
            .<String, Long, KeyValueStore<Bytes, byte[]>>as(
                "payment-count-by-customer"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
    );
~~~

This illustrates `KTable` aggregation: when a bucket's partial count changes, the grouped aggregation must add the new value and subtract the old value. Never convert `partialCounts.toStream()` and add every value as if they were event deltas; a `KTable` emits changelogs of current state, not just differences.

`customerIdFromBucketKey()` must parse keys using unambiguous rules without using delimiters that can appear unescaped in customer IDs. In production code, prefer composite keys with dedicated Serdes over string concatenation.

This snippet assumes `BUCKET_COUNT`, `Payment`, `paymentSerde`, `customerIdFromBucketKey()`, and required Kafka Streams/Serde imports are defined. If `paymentId` can duplicate due to retries/replays, deduplicate or enforce idempotent event IDs before counting to prevent double-counting.

The `Materialized` stores in this example use `KeyValueStore`; import `org.apache.kafka.common.utils.Bytes` and `org.apache.kafka.streams.state.KeyValueStore`. To customize changelog settings, use `Materialized.withLoggingEnabled(...)` with appropriate topic configs; never disable logging for state needing recovery unless an alternative rebuild mechanism exists.

### Limitations of Two-Stage Aggregation

The first stage distributes computation and partial state. The final stage still merges partial state per customer, meaning that customer still maps to one key in the final stage. `KTable` `count` itself can emit a partial update for each payment; thus two stages do not automatically reduce update frequency at the final stage. Caching can coalesce multiple updates for the same key within a flush cycle, or the application can batch/emit partials periodically. If update frequency cannot be lowered, the final stage can still run hot; in that case, consider keeping state sharded by bucket and summing at query time.

Salting is unsuitable when business rules require sequential processing of every event for a customer through a single state machine. In that scenario, the hot key is a constraint of the data model; consider partitioning by another entity, isolating workloads, or accepting a single point of serialization.

## 15. Other Strategies to Mitigate Key Skew

| Strategy | How It Works | When Appropriate | Trade-off |
|---|---|---|---|
| Salting/bucketing | Splits one hot key into multiple sub-keys | Associative aggregations | Requires merge stage and larger state |
| Producer-side pre-aggregation | Combines multiple events into batches/subtotals before sending | Producers can batch over time | Increases latency and retry complexity |
| Two-stage aggregation | Aggregates in parallel then merges | Associative count/sum/min/max | Final stage can still run hot |
| Isolating hot keys | Routes special keys to dedicated topics/topologies | Only a few outlier keys | Increases operational pipelines |
| Read-time fan-out | Stores sharded state and sums during queries | Aggregating on read path is acceptable | More complex queries |
| Changing business keys | Partitions by more independent entities | Semantics can change | Affects ordering and joins |

Choose a strategy only after verifying whether the aggregation can be decomposed. Sum/count/min/max are usually associative; calculations relying on order, state machines, or side effects may not combine safely.

## 16. Controlling Cache, Suppression, and Output

`suppress()` can hold results until windows close or suppression conditions are met. It avoids emitting excessive intermediate results, yet suppression buffers also consume resources and require bounded configurations.

Conceptual example:

~~~java
windowedCounts
    .suppress(
        Suppressed.untilWindowCloses(
            Suppressed.BufferConfig.maxBytes(64L * 1024 * 1024)
        )
    )
    .toStream()
    .to("orders.final-window-counts");
~~~

This snippet assumes `windowedCounts` is a windowed `KTable` emitting only final results when windows close. A 64 MiB buffer limit is illustrative; behavior when full depends on `BufferConfig` type. A strict buffer can fail the task rather than silently exceeding limits; an eager buffer can emit early and alter semantics. Choose per business requirements.

Do not use suppression to hide an unbounded state store. Window retention, grace, key cardinality, and buffer size must still be sized independently.

## 17. Runbook When State Stores Fill Up or Tasks Run Hot

When disk grows rapidly or task lag spikes abnormally, follow these steps in order:

1. Identify the instance, thread, task, and store consuming resources.
2. Compare disk usage, state-store metrics, RocksDB metrics, and changelog sizes.
3. Compare input records/bytes across partitions to detect skew.
4. Distinguish high cardinality from hot keys; inspect key samples and unique key counts.
5. Check window size, grace, retention, TTL, and payload sizes.
6. Check caching, RocksDB compaction, disk IOPS, and free space.
7. Check restore time, standby replicas, and changelog replication.
8. Apply mitigations: reduce retention/payloads, add TTL, salt keys, pre-aggregate, or isolate workloads.
9. Re-measure store size, task latency, lag, and restore time after changes.

Never delete RocksDB directories directly while an application is running to reclaim disk space. That corrupts state store consistency; to wipe local state, stop the application and follow a controlled reset/restore workflow while understanding offset and changelog impacts.

## 18. Self-Check Exercises

1. How does a state store differ from a cache?
2. Why does high cardinality inflate state stores even when per-key traffic is low?
3. Why is a hot key not split across multiple partitions merely by increasing partition count?
4. Distinguish window size, grace period, and retention.
5. Why do key-value stores require custom TTL logic if keys stop receiving updates?
6. How do changelog topics help recover local state?
7. How does `num.standby.replicas` shorten failover time and what resources does it consume?
8. How does key salting alter semantics and ordering?
9. Why must the merge stage of a `KTable` subtract the old partial value before adding the new value?
10. Why does `suppress()` also require buffer bounds?

## Conclusion

Controlling state stores begins with understanding what data must be stored, how many keys exist, how large values are, and how long state must survive. Window size, grace, retention, TTL, caching, RocksDB, changelogs, and standby replicas govern different aspects of the state lifecycle; no single configuration solves all of them.

Key skew must be measured across partitions/tasks and key distributions. Adding partitions or stream threads helps when many independent keys exist, yet cannot split a single hot key. Salting, pre-aggregation, and multi-stage aggregations can distribute load for associative operations at the cost of extra state and merge complexity. Measure before and after changes while preserving business semantics, ordering, and recoverability.
