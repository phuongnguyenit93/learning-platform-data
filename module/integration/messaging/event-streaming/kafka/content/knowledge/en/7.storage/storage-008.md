# Tombstones, delete.retention.ms, and State Reconstruction

Kafka can use a topic configured with log compaction to store the latest state per key. When an entity is deleted, the producer sends a special record called a **tombstone**: a record with the entity's key and a **null** value. The tombstone informs consumers that the key must be removed from the state they maintain.

Kafka does not delete old records immediately when receiving a tombstone. The log cleaner runs asynchronously to remove older versions of the key and retains the tombstone for a duration configured by **delete.retention.ms**. This window matters for consumers scanning the topic to rebuild a snapshot: the consumer must finish its scan within the tombstone retention window so it does not miss deletion markers while compaction takes place.

This lesson focuses on the tombstone lifecycle, configuring and inspecting compacted topics, how consumers apply tombstones, and the conditions needed to rebuild state stores or caches reliably.

## 1. Log Compaction Stores State by Key

A Kafka partition is an append-only log. Producers append new records to the end of the log; older versions remain until retention policies or compaction process them.

For a topic with **cleanup.policy=compact**, Kafka retains the latest version of each key in the compacted log. This mechanism suits changelogs or state topics where each key represents an entity and the value describes that entity's current state.

For example, the **customer-state** topic receives changes:

| Offset | Key | Value | Meaning |
|---:|---|---|---|
| 10 | customer-7 | {"name":"An","tier":"basic"} | Create initial state |
| 14 | customer-7 | {"name":"An","tier":"gold"} | Update state |
| 21 | customer-7 | null | Delete customer-7 |
| 22 | customer-9 | {"name":"Binh","tier":"basic"} | Create another customer |

Before the cleaner runs, the log may hold all three versions of `customer-7`. After compaction processes the relevant segments, older versions of the key can be removed. The tombstone for `customer-7` is retained for the delete retention duration and can then also be removed.

Compaction does not reorder records and does not renumber offsets. After compacting, the log may contain offset gaps because older records were removed.

## 2. What Is a Tombstone?

A tombstone is a Kafka record with:

- **Non-null key**: precisely identifies the entity to delete.
- **Null value**: represents deleting the key from materialized state.

Example:

~~~text
topic: customer-state
key: customer-7
value: null
~~~

A consumer reading a tombstone must delete key **customer-7** from its database, cache, or local state store. Simply ignoring records with a `null` value is wrong when maintaining a state copy: stale data will continue existing in the target system.

Tombstones carry special meaning in compacted topics. In non-compacted topics, a record with a `null` value does not automatically trigger deletion semantics for earlier records of the same key.

### Distinguishing tombstones from empty values

**null** and an empty payload are not the same:

| Record | Meaning |
|---|---|
| Key `customer-7`, value `null` | Tombstone: delete key from state |
| Key `customer-7`, value empty string or empty byte array | A non-null value exists with empty content |
| Key `null`, value `null` | Cannot identify a key to delete; not a useful tombstone for a specific entity |

If business logic needs to store a null-like value as valid state, use a schema/envelope with an explicit operation or status field instead of a tombstone. For instance, the value could contain `{"operation":"SET","field":null}` to distinguish it from deleting the entire key.

## 3. Tombstone Lifecycle in Log Compaction

Suppose the log contains records:

~~~text
offset 10  customer-7 -> {"tier":"basic"}
offset 14  customer-7 -> {"tier":"gold"}
offset 21  customer-7 -> null
~~~

General processing flow:

1. Producer writes the tombstone at offset 21.
2. Consumer reads the tombstone and removes `customer-7` from local state.
3. Log cleaner processes eligible segments, removing older versions of `customer-7`.
4. The tombstone is kept for the duration configured by **delete.retention.ms**.
5. Once the retention window passes and the cleaner processes the segment, the tombstone can be removed.

~~~mermaid
flowchart TD
    A["Value versions of the same key"] --> B["Producer writes tombstone<br/>key with null value"]
    B --> C["Consumer applies deletion<br/>in local state"]
    C --> D["Log cleaner compacts segment<br/>removes older versions"]
    D --> E["Keep tombstone per<br/>delete.retention.ms"]
    E --> F["Cleaner may remove tombstone"]
    F --> G["Key has no records left<br/>in compacted log"]
~~~

The log cleaner runs in the background and processes eligible segments, so compaction does not happen immediately when a producer sends a tombstone. **delete.retention.ms** is also not an exact timer guaranteeing tombstone removal at a precise instant; removal also depends on cleaner scheduling and segment eligibility.

## 4. What Does `delete.retention.ms` Control?

**delete.retention.ms** is a topic configuration specifying how long tombstone markers are retained in a compacted topic. A common default is 24 hours, though you should check the actual configuration of your cluster and release.

This configuration has two operational implications:

1. Tombstones are not kept forever; after the allowed duration, the cleaner can remove the marker when compacting segments.
2. A consumer scanning the log to build a valid snapshot must finish within the window while tombstones are still retained. If the scan takes too long, tombstones can disappear mid-scan, causing the resulting snapshot to misrepresent the final state.

**delete.retention.ms** is not the retention time for all records, nor is it **retention.ms**. The two settings serve different purposes:

| Configuration | Effect |
|---|---|
| `delete.retention.ms` | Retention duration for tombstone markers in a compacted topic |
| `retention.ms` | Segment age retention limit under the delete retention policy |
| `retention.bytes` | Log size limit under the delete retention policy |
| `cleanup.policy=compact` | Retain latest state per key and process tombstones via compaction |
| `cleanup.policy=delete` | Delete segments by time or size; does not retain latest state per key |
| `cleanup.policy=compact,delete` | Apply both compaction and segment deletion by retention |

If the topic is the canonical data source for rebuilding current state, evaluate carefully before using **cleanup.policy=compact,delete**. The delete policy can remove a segment holding the latest value of a key simply because that segment expired, even if the key has not been updated recently. New consumers would then lack the data required to reconstruct full state.

## 5. Configuring a Compacted Topic

Example creating topic **customer-state** with three partitions and replication factor 3:

Windows PowerShell:

~~~powershell
& .\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --topic customer-state --partitions 3 --replication-factor 3 --config cleanup.policy=compact --config delete.retention.ms=86400000
~~~

Linux or macOS:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic customer-state --partitions 3 --replication-factor 3 --config cleanup.policy=compact --config delete.retention.ms=86400000
~~~

The value **86400000** equals 24 hours. Replication factor 3 requires the cluster to have enough brokers to place three replicas per partition; on a single-broker local cluster, use replication factor 1 for practice.

If the topic already exists, you can update the configuration:

Windows PowerShell:

~~~powershell
& .\bin\windows\kafka-configs.bat --bootstrap-server localhost:9092 --entity-type topics --entity-name customer-state --alter --add-config "cleanup.policy=compact,delete.retention.ms=86400000"
~~~

Linux or macOS:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 --entity-type topics --entity-name customer-state --alter --add-config cleanup.policy=compact,delete.retention.ms=86400000
~~~

Inspect overridden configs:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 --entity-type topics --entity-name customer-state --describe
~~~

On Windows, use **kafka-configs.bat** under **bin/windows**. The describe command displays topic-level overrides; default configs inherited from the broker do not necessarily appear in the override list.

## 6. Consumers Applying Tombstones to State

A consumer builds state by processing records in offset order within each partition:

- Non-null value: create or update state by key.
- Null value: delete the key from state.

Producers send regular values to update state and `null` to emit tombstones:

~~~java
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class CustomerStateProducer {

    private final KafkaTemplate<String, CustomerState> kafkaTemplate;

    public void upsert(String customerId, CustomerState state) {
        kafkaTemplate.send("customer-state", customerId, state);
    }

    public void delete(String customerId) {
        kafkaTemplate.send("customer-state", customerId, null);
    }
}
~~~

The `delete` method sends a record with key `customerId` and value `null`. It does not invoke a topic-deletion API or directly erase older records from segments; removing older versions is performed by the log cleaner according to the cleanup policy.

Example with Spring Kafka:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerStateConsumer {

    private final CustomerStateRepository repository;

    public CustomerStateConsumer(CustomerStateRepository repository) {
        this.repository = repository;
    }

    @KafkaListener(
        topics = "customer-state",
        groupId = "customer-state-materializer"
    )
    public void onRecord(ConsumerRecord<String, CustomerState> record) {
        String customerId = record.key();
        CustomerState state = record.value();

        if (state == null) {
            repository.deleteById(customerId);
            return;
        }

        repository.save(customerId, state);
    }
}
~~~

The example assumes keys deserialize as `String` and values deserialize as **CustomerState**. A tombstone deserializes to a `null` value; the consumer still needs the key to know which record to delete.

If the listener processes asynchronously, ensure delete/update operations and offset commits never reorder operations on the same key. When handling failed records, retries, or dead-lettering, avoid letting a newer record apply first and then replaying an older record to overwrite state.

## 7. Rebuilding State from a Compacted Topic

A state topic can serve as a changelog to recreate caches, projections, or state stores after local application data loss. Basic procedure:

1. Create an empty state store or clear old state following a recoverable procedure.
2. Fetch the end offsets to use as snapshot boundaries for each partition.
3. Read from the beginning of the log (`earliest`) up to the recorded boundaries.
4. For each record, use the key to upsert the value or delete the key if value is `null`.
5. Mark the snapshot complete only after processing up to the boundary across all partitions.
6. Persist the checkpoint/offset alongside the rebuilt state consistently, then resume processing new records.

The critical aspect is the **scan window**. If building the snapshot takes longer than tombstone retention, the cleaner can remove a tombstone before the consumer reaches that position. Therefore, **delete.retention.ms** must exceed the worst-case expected recovery duration, with safety margin for traffic spikes, restarts, and incidents.

For instance, if a state topic takes 8 hours to scan completely under peak load, setting delete retention to exactly 8 hours is too tight. Add reserve time so restores still complete if brokers or applications run slower than usual.

### Why scan fast enough?

Suppose a consumer starts building a snapshot while the log still has an old value for `customer-7` and its tombstone. While the consumer is scanning, the cleaner compacts segments and the tombstone retention expires. If the consumer has not finished scanning the relevant log region, the scan may miss the delete marker needed to conclude the key no longer exists.

This is why Kafka describes **delete.retention.ms** as the time window within which a consumer must complete a scan to obtain a valid snapshot. Do not treat it merely as a disk-saving parameter.

### Partition-level snapshots and global consistency

End offsets are captured independently per partition. For key-independent state, this is a practical way to define scan boundaries. However, a set of end offsets across multiple partitions does not automatically create a globally atomic snapshot for updates spanning multiple keys/partitions.

If business logic requires a multi-key transaction to appear atomically in a snapshot, add application-level consistency mechanisms, transaction-aware processing, or a version/epoch snapshot workflow. Log compaction itself only keeps the latest state per key, not a cross-partition transactional snapshot.

## 8. Interaction with Kafka Streams and State Store Changelogs

Kafka Streams uses changelog topics to restore local state stores. When a key is deleted from a state store, the deletion is represented as a tombstone in the compacted changelog. When a task restarts or migrates to another instance, Kafka Streams reads the changelog to restore state.

During design:

- Choose stable keys so state for the same entity partitions consistently.
- Ensure changelog topics use the appropriate cleanup policy for state recovery.
- Configure tombstone retention sufficiently longer than maximum restore time.
- Monitor restore duration, consumer lag, changelog throughput, and task status.
- Do not manually delete changelog topics or alter cleanup policies while applications depend on them for state recovery.

If an application stores checkpoints/snapshots outside Kafka, checkpoints and changelog offsets must stay synchronized. Restoring state from an older checkpoint and resuming from a newer offset can miss updates; restoring from a newer checkpoint while re-reading too far back can replay changes. Restore designs must explicitly pair state version with resume offset.

## 9. Common Errors When Handling Tombstones

| Symptom | Cause | Resolution |
|---|---|---|
| Key deleted in Kafka but still present in database/cache | Consumer ignores records with `null` value | Handle `null` values as key-based delete operations |
| Restored consumer still shows deleted keys | Scan took too long, tombstones expired, or old state was not cleared before restore | Increase delete retention, optimize restore time, and rebuild into an empty state store |
| Keys disappear over time without new tombstones | Topic uses `compact,delete` and segments holding final values expired | Inspect `cleanup.policy` and `retention.ms`/`retention.bytes` |
| Tombstones do not vanish immediately after `delete.retention.ms` | Cleaner runs in background and segments may not yet be eligible | Check cleaner status; do not assume exact deletion times |
| Consumer receives empty value yet does not delete state | Application confuses empty payloads with tombstones | Distinguish `null` from empty byte arrays/strings |
| State reverts backward after retry/replay | Older records processed after newer ones or uncontrolled parallel processing | Use versions/event sequences, idempotent processing, and ordering control |

## 10. Monitoring and Operations

For compacted topics used as recovery sources, monitor:

- `cleanup.policy`, `delete.retention.ms`, `min.compaction.lag.ms`, and related retention configs.
- Write rate, log size, tombstone count, and key update/delete ratios.
- Log cleaner activity, bytes pending compaction, and segment wait times.
- Consumer lag and restore completion time.
- Failed restore count, upserted/deleted key counts, and state-building duration.
- Consistency between checkpoints, offsets, and state stores.

`min.compaction.lag.ms` can set the minimum time a record stays in the log before compaction; it serves a different purpose from `delete.retention.ms`. Do not use the two parameters interchangeably.

Before lowering `delete.retention.ms`, confirm the maximum restore duration of all dependent consumers. Before enabling delete retention on a compacted topic, confirm the system can tolerate losing keys not updated within the retention window.

## 11. Self-Check Exercises

1. What does a record with key `account-9` and value `null` represent?
2. Why is a tombstone not deleted immediately after the producer sends it?
3. How does `delete.retention.ms` differ from `retention.ms`?
4. A consumer needs 30 hours to rebuild state while tombstone retention is 24 hours. What risk can occur, and what should be adjusted?
5. Why can `cleanup.policy=compact,delete` lose the ability to rebuild an infrequently updated key?
6. When a consumer receives a tombstone, what operation must be performed on the state store?
7. Why must a state store's checkpoint stay consistent with changelog offsets?

## Results to Record

After practicing, save:

- The topic's `cleanup.policy` and `delete.retention.ms` configuration.
- A sequence of records for the same key including multiple value versions and one tombstone.
- Consumer output before and after receiving the tombstone.
- Time required to rebuild state from scratch compared against delete retention.
- How the application stores checkpoints/offsets to resume after restoration.

## Conclusion

A tombstone is a record with a key and a `null` value, used to represent deleting a key in a compacted topic. Consumers must apply tombstones by deleting the key from local state. The log cleaner removes older versions and retains tombstones for **delete.retention.ms** before potentially removing the marker.

Because tombstones expire, a consumer building a snapshot from the log must complete its scan within the retention window and keep checkpoints aligned with offsets. Proper retention settings, controlled state restoration, and accurate null-value handling make compacted topics a reliable source for rebuilding state.
