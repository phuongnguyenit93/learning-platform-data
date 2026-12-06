# Log Compaction and Latest State by Key

Kafka is commonly used to store a time-ordered stream of historical events. However, some topics primarily represent the current state of each entity—such as customer profiles, device configurations, or account details. Storing every version forever can cause topic storage to grow even when applications only need the latest value of each key to rebuild state.

**Log compaction** is a mechanism for cleaning up logs by key. Kafka retains the latest record in offset order for each key within each partition and can discard older versions when the log cleaner runs. Consequently, a compacted topic can act as a changelog to restore current state without retaining the entire history of changes.

Compaction does not delete records immediately when a producer writes a new version. It runs in the background, incurs lag, and is influenced by segments, topic configurations, and log cleaner capacity. To design properly, you must understand keys, tombstones, offsets, retention, and the limitations of rebuilding state from a compacted log.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose and operation of log compaction.
- Distinguish a compacted topic from an event log storing full history.
- Choose stable keys to represent an entity or state item.
- Use tombstones to represent deletion of a key.
- Understand why compaction creates offset gaps without renumbering the log.
- Configure `cleanup.policy`, compaction parameters, and retention.
- Build Java/Spring Kafka producers that publish updates and tombstones.
- Rebuild state from a compacted topic and identify replay risks.

## 1. How Do an Event Log and a State Changelog Differ?

Consider a customer with three profile updates:

| Write order | Key | Value |
|---:|---|---|
| 1 | customer-42 | {"name":"An","tier":"Silver"} |
| 2 | customer-42 | {"name":"An","tier":"Gold"} |
| 3 | customer-42 | {"name":"An","tier":"Platinum"} |

An event log retains all three changes because each change carries historical significance. A compacted topic can gradually remove the two older versions and keep the latest version for key `customer-42`.

The two storage approaches serve different goals:

| Criterion | Event log with cleanup.policy=delete | Compacted topic |
|---|---|---|
| Purpose | Store event history over a time window | Maintain the latest state per key |
| Old records | Remain until segment retention expires | Can be removed when the cleaner compacts |
| Rebuilding current state | Must read and apply remaining stored history | Can read compacted log to build state |
| Querying history of all changes | Better suited if retention is long enough | Not guaranteed |
| Deleting an entity | Emit business event or handle via custom logic | Can emit a tombstone for the key |

A compacted topic is still an append-only log with respect to writes: producers continue appending new records. Compaction only cleans older versions in the background. Therefore, for a period of time, the topic may still hold multiple versions of the same key.

Do not use a compacted topic as an audit store if requirements demand keeping every change, who performed it, the reason, and the business timestamp. You can keep a separate event log for history and use a compacted topic as a changelog or state snapshot for systems needing current state.

## 2. How Does the Log Cleaner Perform Compaction?

Kafka runs a log cleaner on brokers to compact logs configured with `cleanup.policy=compact`. The cleaner inspects closed segments, identifies the log region eligible for cleaning, and builds a map from each key to its latest offset within the compacted region. Older records with the same key can be discarded as segments are rewritten.

This can be visualized simply:

~~~mermaid
flowchart TD
    A["Producer appends record"] --> B["Partition log"]
    B --> C["Active segment"]
    B --> D["Closed segments"]
    D --> E["Log cleaner"]
    E --> F["Find latest offset per key"]
    F --> G["Rewrite segment"]
    G --> H["Retain latest version"]
    G --> I["Retain tombstone for configured duration"]
~~~

For example, a partition log before compaction:

| Offset | Key | Value |
|---:|---|---|
| 0 | customer-42 | Silver |
| 1 | customer-99 | Bronze |
| 2 | customer-42 | Gold |
| 3 | customer-42 | Platinum |
| 4 | customer-99 | Silver |

After the cleaner compacts the log region containing these records, the result might retain only:

| Original offset | Key | Value |
|---:|---|---|
| 1 | customer-99 | Bronze |
| 3 | customer-42 | Platinum |
| 4 | customer-99 | Silver |

Records at offsets 0 and 2 were removed because newer versions of the same key existed. Offsets 1, 3, and 4 keep their original offset numbers. Kafka does not renumber offsets to 0, 1, 2.

This is a simplified example. In practice, the cleaner processes eligible segments and log regions; there is no guarantee that every old record disappears immediately after a producer sends a new value.

### Active segments and compaction lag

The active segment continues receiving records, so it is not processed by the cleaner like closed segments. A segment only closes when it meets a roll condition, typically tied to `segment.bytes` or `segment.ms`. Thus, compaction speed is affected by how segments roll and data generation rates.

Additionally, the cleaner runs in the background and shares CPU, memory, and I/O resources with the broker. If logs grow fast or the cleaner lacks capacity, old data may persist longer than expected.

Common influencing factors:

- Segment size and roll duration.
- Ratio of written yet uncompacted data.
- Number of cleaner threads and broker resources allocated to the cleaner.
- Size of the cleaner's deduplication map memory.
- Data volume and number of distinct keys across segments needing compaction.

Compaction should not be treated as a synchronous operation completed as soon as the producer receives `ProduceResponse`.

## 3. Keys Are the Unit of State Kafka Compacts

Kafka compacts by key within each partition. All versions of the same entity must use the exact same key and be routed to the same partition if compaction is to maintain a single state for that entity.

For example, a `customer-state` topic may use `customerId` as the key:

- `customer-42` represents customer 42's profile.
- `device-17` represents device 17's state.
- `account-9001` represents account 9001's state.

Keys must be consistent across producers. If one producer uses `customer-42` and another uses `CUSTOMER-42`, Kafka treats them as two distinct keys if their serialized bytes differ. Compaction will maintain separate state for each byte key.

Standardize:

- Key data type and serializer.
- Case sensitivity, Unicode, and string normalization rules.
- Uniqueness scope of IDs, especially in multi-tenant systems.
- How composite keys are built if an ID is only unique within a tenant.
- Never include timestamps or changing state fields in the key.

If the key is `customerId`, every customer profile change should keep that same key. Do not switch the key to `addressId` in another event type if the goal is to compact all customer state into one latest record.

### Null keys cannot represent state needing compaction

Records without a key (`null` key) cannot be grouped by entity identity by the log cleaner. If a topic uses compaction, do not send null-key records for data the application expects to retain as latest state.

An empty string key (`""`) is also different from a `null` key: it is a concrete key with specific byte representation. If multiple records share an empty key, they may all compact down to a single state for that key—usually not what the application intends.

### Keys and partition count

The default partitioner typically hashes key bytes to choose a partition. With the same partitioner, same key bytes, and same partition count, producers usually route that key to the same partition.

Compaction happens within each partition, not by merging duplicate keys across different partitions. If increasing partition count or changing the partitioner routes a key to a different partition, old history remains in the previous partition while new records go to the new partition. The cleaner cannot merge those two histories into one global state.

For compacted topics, changing partition count is a decision requiring careful evaluation. If you must change partition count, plan data migration, create a new versioned topic, or follow a migration process ensuring consumers build state accurately.

## 4. Tombstones: Representing Key Deletion

In a compacted topic, a producer deletes state by sending a record with a non-null key and a `null` value. This record is called a **tombstone**.

Example:

| Offset | Key | Value | Meaning |
|---:|---|---|---|
| 10 | customer-42 | Gold profile | Create or update state |
| 11 | customer-42 | Platinum profile | Update new state |
| 12 | customer-42 | null | Mark key as deleted |

When the cleaner processes the log, the tombstone allows older versions of `customer-42` to be removed. After the tombstone retention duration expires and the cleaner runs, the tombstone itself can also be removed. At that point, the key no longer appears in the compacted log.

A tombstone is not a JSON object with `"deleted": true`. It is a Kafka record with a key and an actual `null` value.

Distinguish:

| Data sent | Is it a tombstone? |
|---|---|
| Key `customer-42`, value `null` | Yes |
| Key `customer-42`, value JSON string `"null"` | No; this is a payload with bytes |
| Key `customer-42`, value empty string `""` | No; this is an empty payload |
| Key `null`, value `null` | Not a tombstone for a keyed entity |

If the application needs to keep deletion history as a business event, emit a separate event such as `CustomerDeleted` to an event log. A compacted topic tombstone serves key-state management; once compacted away, it can disappear.

## 5. `delete.retention.ms` and Tombstone Lifespan

Tombstones must persist long enough for consumers to observe the delete signal when rebuilding state. Kafka uses `delete.retention.ms` to define how long tombstones are retained before becoming eligible for removal by compaction.

This is particularly important for consumers rebuilding a snapshot from the start of the log. If a consumer reads too slowly and the cleaner removes a tombstone before the consumer reaches that position, the consumer might miss the deletion and leave stale state in the target store.

During design, calculate:

- Topic size and maximum read throughput of recovering consumers.
- Time required to scan all partitions and apply data.
- Maximum consumer outage duration.
- Frequency of replays or state rebuilds.
- How long tombstones must remain so consumers can catch up.

Do not set `delete.retention.ms` too low if consumers frequently rebuild state from scratch. Nor should this be taken as a promise that tombstones vanish at the exact expiration instant; the cleaner also depends on scheduling and processing capacity.

## 6. Key Compaction Configurations

### `cleanup.policy`

This property determines how Kafka cleans logs:

| Value | Meaning |
|---|---|
| `delete` | Delete segments based on time/size retention |
| `compact` | Compact records by key |
| `compact,delete` | Apply both compaction and segment retention deletion |

Use `compact` when maintaining the latest state per key. Use `delete` when keeping an event log over a time window. Use `compact,delete` when you want compaction while still bounding data age or size.

With `compact,delete`, retention can still remove old segments. Thus, you cannot assume every key's state is kept forever. Only choose the combined setting when business accepts that old data can disappear per retention.

### `min.cleanable.dirty.ratio`

The dirty ratio represents the portion of the log needing cleaning relative to the total log considered. `min.cleanable.dirty.ratio` sets the threshold at which a log becomes eligible for compaction based on the dirty ratio.

A lower threshold can trigger the cleaner more often, cleaning old data sooner at the cost of higher I/O and CPU. A higher threshold can reduce cleaner frequency, allowing older versions to remain longer.

There is no single optimal value for all topics. Tune according to write rate, storage size, acceptable staleness, and broker capacity.

### `min.compaction.lag.ms` and `max.compaction.lag.ms`

- `min.compaction.lag.ms` specifies the minimum time a record must remain uncompacted before becoming eligible for compaction. It helps when retaining a brief history window so subscribers can observe intermediate versions.
- `max.compaction.lag.ms` sets a limit on how long a record can stay ineligible for compaction before becoming eligible. This is not a guarantee that the cleaner will finish compacting on time if the broker lacks resources or is backlogged.

Both parameters adjust when records become eligible for compaction, without changing the rule of which key is the latest version.

### `delete.retention.ms`

Specifies how long tombstones are retained before becoming eligible for removal. Choose based on the maximum time consumers need to scan a snapshot and observe deletions.

### `retention.ms` and `retention.bytes`

These two settings require special attention with `cleanup.policy=compact,delete`:

- `retention.ms` limits data age under retention.
- `retention.bytes` limits retained storage per partition.

If data must keep long-term state, avoid accidentally setting delete retention too short. With compact-only, delete retention is not the primary cleanup mechanism for old versions; key-based compaction handles that.

### Segments and broker log cleaner

Segment settings like `segment.bytes` and `segment.ms` influence when logs roll, thereby influencing when segments can be processed by the cleaner.

At the broker level, settings like `log.cleaner.enable`, `log.cleaner.threads`, and `log.cleaner.dedupe.buffer.size` govern cleaner execution and memory allocated for key deduplication. Do not raise threads or buffer sizes without monitoring broker CPU, heap, and I/O.

## 7. Creating a Compacted Topic and Inspecting Configuration

You can create a state topic with three partitions and cluster-appropriate replication factor:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic customer-state --partitions 3 --replication-factor 3 --config cleanup.policy=compact
~~~

Inspect the topic:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic customer-state
~~~

View topic configuration:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 --entity-type topics --entity-name customer-state --describe
~~~

Modify compaction settings on an existing topic:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 --entity-type topics --entity-name customer-state --alter --add-config min.cleanable.dirty.ratio=0.2,min.compaction.lag.ms=60000,delete.retention.ms=86400000
~~~

The values above illustrate configuration syntax only. Select settings according to actual write rates and recovery requirements. Check Kafka version, Admin permissions, and effective configuration after changes.

Replication factor 3 is valid only when the cluster has enough eligible brokers. It pertains to partition availability and does not change key-based compaction semantics.

## 8. Java and Spring Kafka Producer: Updating State and Sending Tombstones

Example customer profile model:

~~~java
public record CustomerProfile(
        String name,
        String tier,
        long version
) {
}
~~~

Producer uses `customerId` as the key for every version:

~~~java
import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerStatePublisher {

    private static final String TOPIC = "customer-state";

    private final KafkaTemplate<String, CustomerProfile> kafkaTemplate;

    public CustomerStatePublisher(
            KafkaTemplate<String, CustomerProfile> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String customerId, CustomerProfile profile) {
        kafkaTemplate.send(TOPIC, customerId, profile);
    }

    public void delete(String customerId) {
        ProducerRecord<String, CustomerProfile> tombstone =
                new ProducerRecord<>(TOPIC, customerId, null);

        kafkaTemplate.send(tombstone);
    }
}
~~~

Here, the same `customerId` is always used as the key. On deletion, the producer sends a `null` value to emit a tombstone. The key serializer must still operate normally; the value serializer must handle `null` values in the way Kafka clients send tombstones.

If a value serializer turns a `null` object into the JSON string `"null"` or empty bytes, that record is no longer a tombstone in Kafka terms. Verify actual serializer behavior and inspect records in a test environment.

### Using event versions to control updates

Compaction selects records by position in the log, not by comparing a `version` field inside the payload. If two producers write for the same key and business version 12 is appended before version 11, the version 11 record has a higher offset and can become the retained state.

Therefore, if multiple instances can update the same entity, serialize the emitter source or enforce version checks. For instance, the source only emits the next version after updating the aggregate successfully. Consumers can also reject versions lower than what is already stored in the target repository.

Do not assume compaction automatically picks the highest business version. It picks the latest record by offset order in the partition.

## 9. Consumer Rebuilding State from a Compacted Topic

A consumer can read a compacted topic from the earliest readable offset and apply records in order within each partition to rebuild state.

Core logic:

- Key with non-null value: create or update the key's state.
- Key with `null` value: delete the key's state.
- Records with the same key may appear multiple times if compaction has not finished; sequential application brings state to the final version read by the consumer.
- Consumers must process idempotently because restarts or re-reads can occur.

Example record processing logic:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;

public class CustomerStateApplier {

    private final CustomerRepository repository;

    public CustomerStateApplier(CustomerRepository repository) {
        this.repository = repository;
    }

    public void apply(ConsumerRecord<String, CustomerProfile> record) {
        String customerId = record.key();

        if (customerId == null) {
            throw new IllegalArgumentException(
                    "customer-state requires a non-null key");
        }

        if (record.value() == null) {
            repository.deleteById(customerId);
            return;
        }

        repository.upsert(customerId, record.value());
    }
}
~~~

If the consumer writes to a database, upsert and delete operations must be idempotent. If the process stops after committing to the database but before committing the Kafka offset, the record can be re-read. The repository must tolerate repeated application.

In multi-partition setups, a consumer group can assign partitions across multiple instances. Each partition is processed in offset order; if the application hands off records to a thread pool, ensure updates for the same key are never reordered and offsets are never committed past unfinished records.

### Rebuilding state with a new group

To build a new read model, use a new group ID and configure `auto.offset.reset=earliest`. The consumer reads the remaining log and applies values and tombstones to the new target store. Upon completion, reconcile key counts and business state before cutting traffic over to that target store.

With a compacted topic, the consumer does not necessarily see every historical version. The goal is to construct the current state from the compacted log, not replay every past action.

If tombstones exist, the consumer must read them before the cleaner removes them. Scanning the whole topic must fit within the `delete.retention.ms` design window.

## 10. Offsets Remain Unchanged After Compaction

Compaction removes older records without renumbering offsets. Consequently, the log can contain non-contiguous offsets.

Example:

~~~text
Before compaction:  0  1  2  3  4  5  6
After compaction:   1     3        6
~~~

Offsets 2, 4, and 5 no longer have records in the example, yet the offsets of remaining records do not change. A consumer fetching from a compacted-away offset continues at the next surviving record in the partition.

Therefore:

- Do not assume contiguous offsets when reading a compacted topic.
- Do not use offset delta to infer the exact number of remaining records.
- Do not treat missing offsets as unexpected data loss; it may be the result of compaction.
- When inspecting lag, understand that offset range and physical remaining record count are distinct quantities.

Compaction also does not reorder remaining records. Relative order by offset within a partition is preserved.

## 11. Situations Requiring Caution

### Producer emits out-of-order events

Compaction preserves the record with the higher offset, not the largest timestamp or version. If an older producer resends stale state after a newer state, the stale record can become the final value.

Mitigate by controlling order at the emitter, using monotonic versions, idempotent producers within appropriate retry scopes, and checking versions on the consumer.

### Changing key format or serializer

If key formatting changes across application versions, the same entity may appear as two different byte keys. The cleaner will keep two separate states. Treat keys as stable data contracts and plan migrations whenever changing serializers or normalization.

### Increasing partitions or changing partitioner

Keys can move to different partitions after partition count or partitioner changes. Because compaction only happens within each partition, old and new records for an entity may fail to merge. Evaluate migration strategies before altering compacted topic topology.

### Using a compacted topic for auditing

Compaction removes old versions. If business requires knowing every update, you cannot rely solely on a compacted topic. Maintain a separate event log or appropriate historical store.

### Retention deleting needed data

With `compact,delete`, segments can be deleted by retention. A key is not guaranteed to survive indefinitely if the topic has age or size deletion policies. Verify retention and recovery options before using the topic as a sole source of state.

### Tombstones deleted before consumer recovery

If a consumer takes too long to scan a snapshot, tombstones can expire and get compacted away before the consumer reaches that position. Increase `delete.retention.ms`, speed up rebuilds, or use controlled snapshots/backfills to prevent deleted state from resurrecting in the target store.

## 12. Observing and Testing Compaction

Do not test compaction merely by sending a few records and immediately reading back. The cleaner runs in the background and may not yet have processed segments containing the test records.

A practical lab exercise can proceed as follows:

1. Create topic `customer-state` with `cleanup.policy=compact`.
2. Send three different versions for key `customer-42`.
3. Send one version for key `customer-99`.
4. Send a tombstone for `customer-42`.
5. Observe records using console consumer printing key, partition, and offset.
6. Wait for segment rolling and cleaner processing; monitor log cleaner logs or related metrics.
7. Re-read the topic from the beginning using a new group and apply state.
8. Verify `customer-42` has no remaining state if the tombstone was observed; `customer-99` retains its latest value.
9. Repeat tests across multiple keys and partitions to verify routing.

You can read the topic via CLI:

~~~bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic customer-state --from-beginning --property print.key=true --property print.partition=true --property print.offset=true
~~~

Console consumer only shows currently readable data; it does not prove the cleaner has finished all segments. Interpret results alongside segment roll times, compaction settings, and cleaner state.

Metrics worth monitoring include:

- Log bytes needing compaction and bytes processed by the cleaner.
- Dirty log ratio or cleanable log status from available broker metrics.
- Log cleaner I/O rate and active duration.
- Partition sizes before and after compaction.
- Consumer lag and time to complete one state restoration pass.
- Tombstone count and delay from emission to removal.

Exact metric names vary across Kafka versions and metrics exporters. Verify metric names in the running environment.

## 13. Compacted Topic Design Checklist

- [ ] Topic genuinely requires latest state per key, not full event history.
- [ ] Every state record has a non-null key.
- [ ] Keys are consistent in value and byte serialization across all producers.
- [ ] Versions of the same entity route to the same partition.
- [ ] Emitter guarantees ordering or includes versions to detect stale data.
- [ ] Tombstones are sent using an actual `null` value.
- [ ] `delete.retention.ms` is long enough for consumers to rebuild state.
- [ ] `min.cleanable.dirty.ratio` and compaction lag match write load.
- [ ] Segment rolling and log cleaner capacity support topic volume.
- [ ] `compact,delete` is used only when retention deletion of old data is acceptable.
- [ ] Migration plan exists before increasing partitions or changing key serializers.
- [ ] Consumers process idempotently, handle tombstones, and tolerate offset gaps.
- [ ] Tested rebuilding state with a new group and reconciled results.

## Conclusion

Log compaction allows Kafka to retain the latest state per key by removing older versions in the background. Keys must be stable, and updates for the same entity must route to the same partition. Tombstones represent deleting a key, though they only persist for a configured duration before potentially being removed. Compaction preserves the offsets of remaining records and does not retain full business history.

Use compacted topics for changelogs or recoverable state, design a separate event log when full history is required, and carefully verify retention, tombstones, partition count, and log cleaner throughput. When producers emit in order and consumers apply idempotently, a compacted topic becomes an effective data source for rebuilding current system state.
