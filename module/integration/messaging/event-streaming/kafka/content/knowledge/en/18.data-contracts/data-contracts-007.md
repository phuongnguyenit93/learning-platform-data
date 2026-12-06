# Key Schema Evolution and Its Impact on Partitioning and Compaction

In Kafka, a record's key can be used both to route the record to a partition and as the identifier log compaction uses to group versions of the same key. Therefore, a key is not merely a Java object with a few fields. What determines partitioning and compaction are the **bytes after the key is serialized**.

When a key's schema changes, the same business entity may be serialized into different bytes than before. With the Java producer's default partitioner, a byte change can map the key to a different partition. Even if both byte forms still land in the same partition, log compaction still treats them as two distinct keys if their bytes do not match. A tombstone using a new encoding also fails to delete old records carrying the old encoding.

This is an especially critical risk for topics using `compact` or `compact,delete` to store the latest state per key. Schema Registry may confirm a new schema is compatible with the old schema, yet compatibility does not guarantee stable key bytes, stable partition mapping, or that compaction recognizes two encodings as the same entity.

## 1. Keys in Kafka Have Two Crucial Roles

A Kafka record has a key, value, and headers. The producer serializes key and value into bytes before sending to the broker.

Keys are commonly used for two purposes:

1. **Partitioning:** choosing a partition so related records can be processed together and retain per-partition ordering.
2. **Log compaction:** identifying which records belong to the same key to retain the latest version and process tombstones.

For example, a `customer-state` topic storing customer state:

~~~text
key=customer-42  value={name: "An", status: "ACTIVE"}
key=customer-42  value={name: "An", status: "VIP"}
key=customer-42  value={name: "An", status: "SUSPENDED"}
~~~

If all three records share the same serialized key bytes and reside in the same partition, compaction can retain the latest record for that key after the log cleaner runs.

If the final write uses different key bytes from the previous two, Kafka treats it as a separate key even if the application decodes both to the same `customerId`.

### 1.1. Kafka Brokers Do Not Compare Business Objects

Brokers receive key bytes. Brokers do not deserialize Avro, JSON, Protobuf, or Java objects to compare field semantics.

For example, two Java objects:

~~~java
new CustomerKey("customer-42")
new CustomerKeyV2("customer-42", "tenant-a")
~~~

May represent the same customer from a business perspective, yet serializers can produce two different byte arrays.

To Kafka, two different byte arrays are two distinct keys for compaction purposes. The fact that the application can decode them to the same `customerId` does not make the broker treat them as equivalent.

### 1.2. Distinguishing Logical Keys and Serialized Keys

| Concept | Example | Where Used |
|---|---|---|
| Logical key | customerId = customer-42 | Application business rules |
| Key object | CustomerKey(customer-42) | Data type in Java |
| Serialized key | byte array produced by serializer | Producer partitioner and Kafka record |
| Partition | partition 3 | Where the record is appended |
| Compaction key identity | Key bytes within a partition | Log cleaner |

When designing schema evolution, evaluate both logical keys and serialized keys. Keeping the `customerId` value unchanged is not enough to ensure two records share the same serialized key.

## 2. Partitioners Select Partitions from Serialized Key Bytes

With a Java Kafka producer using the default partitioner, keyed records are typically routed using a hash of the serialized key bytes and the current partition count.

Conceptually:

\[
partition = positiveHash(serializedKeyBytes) \bmod partitionCount
\]

In the default Java client, hashing for keyed records is typically based on Murmur2. The partitioner receives the serialized key bytes, not the business object directly.

For example, on the same topic with 8 partitions:

~~~text
Logical key: customer-42

Encoding A:
  bytes = [01 00 2A 7F ...]
  hash   = H(bytes A)
  result = partition 3

Encoding B:
  bytes = [02 00 91 42 ...]
  hash   = H(bytes B)
  result = partition 6
~~~

The partition numbers above are illustrative. Two different encodings might land in the same partition due to a hash collision or land in different partitions. Never assume a new key is guaranteed to change partitions; what is certain is that the key bytes changed and the compaction identity changed.

### 2.1. Same Logical Key Does Not Guarantee Same Partition

Suppose an old producer and a new producer both emit `customerId` `customer-42`:

~~~text
Old producer:
  CustomerKeyV1(customerId="customer-42")
  -> Avro serializer V1
  -> key bytes A
  -> partition 3

New producer:
  CustomerKeyV2(customerId="customer-42", region="north")
  -> Avro serializer V2
  -> key bytes B
  -> partition 6
~~~

A consumer group can process partition 3 and partition 6 concurrently. Since Kafka only guarantees ordering within each partition, a newer event for `customer-42` may be processed before an older event.

If the topic is used as a state changelog, a single customer may appear as two independent entries instead of one updated entry.

### 2.2. When Can Mapping Change?

Partition mapping can change when:

- Key schema changes alter serialized bytes.
- The schema ID in the wire format changes.
- The serializer changes encoding, field order, or representation.
- String canonicalization changes, such as casing or Unicode normalization.
- One producer uses a custom partitioner while another uses the default partitioner.
- The partition count changes.
- A producer specifies a partition explicitly.
- Partitioner configuration or client version changes behavior.

If a producer specifies a partition explicitly, the key hash does not determine the partition for that record. However, serialized key bytes still determine the identity used for compaction.

## 3. Schema Registry and Key Bytes

Schema Registry manages schemas and compatibility across versions. Serializers often write schema-identifying information into the wire format so deserializers know which writer schema to use.

With the Confluent wire format for Avro, records usually have a magic byte and schema ID before the Avro datum. Protobuf and JSON Schema have their own framing per serializer. These are details of the Confluent wire format; other serializers or registries may pack metadata differently.

Illustrative example:

~~~text
Avro key with schema ID 101:
  [magic byte][schema ID 101][Avro datum]

Avro key with schema ID 205:
  [magic byte][schema ID 205][Avro datum]
~~~

Even when the business payload represents the same `customerId`, differing schema IDs already make the full serialized key bytes different.

### 3.1. A Compatible New Schema Can Still Produce New Key Bytes

Suppose schema V1:

~~~json
{
  "type": "record",
  "name": "CustomerKey",
  "fields": [
    {"name": "customerId", "type": "string"}
  ]
}
~~~

Schema V2 adds a field with a default:

~~~json
{
  "type": "record",
  "name": "CustomerKey",
  "fields": [
    {"name": "customerId", "type": "string"},
    {"name": "region", "type": ["null", "string"], "default": null}
  ]
}
~~~

Schema V2 may be compatible with V1 under some compatibility modes if the new field is designed properly. However, compatibility only addresses schema read/write capability under registry rules. It does not guarantee that V1 and V2 serializers produce identical key bytes.

If the wire format includes a schema ID, a new ID changes the byte prefix. If the datum encoding changes, the payload bytes also change.

### 3.2. Compatibility and Partition Stability Are Two Separate Checks

| Check | Question | What It Does Not Guarantee |
|---|---|---|
| Schema compatibility | Can old/new readers decode data per policy? | Does not guarantee identical key bytes |
| Partition stability | Does the same logical entity keep landing in the same partition? | Does not guarantee schema reader compatibility |
| Compaction identity | Do updates/tombstones use the exact old key bytes? | Does not infer logical equivalence automatically |
| Business compatibility | Are fields and business meanings still accurate? | Does not guarantee stable wire format |

Do not use a compatibility check result to conclude a key schema can be deployed safely on a compacted topic. Additional verification of serialized bytes, partition mapping, and tombstone behavior is required.

### 3.3. Key Subjects and Value Subjects

In many Schema Registry setups, key schemas and value schemas are managed as two separate subjects. With `TopicNameStrategy`, subject names typically carry `-key` or `-value` suffixes on the topic name. Other naming strategies change how schemas are grouped.

Check the key subject's compatibility policy independently of the value subject. A policy applied to values does not automatically prove key evolution is safe.

## 4. Log Compaction Uses Key Bytes Within Each Partition

Topics with `cleanup.policy=compact` are processed by the Kafka log cleaner to retain the latest record for each key. Compaction operates per partition and does not group records with the same logical key across the topic by deserializing values or key schemas.

Example before compaction:

~~~text
partition 1:
offset 10  key=A  value=ACTIVE
offset 11  key=B  value=ACTIVE
offset 12  key=A  value=VIP
offset 13  key=A  value=SUSPENDED
offset 14  key=B  value=BLOCKED
~~~

After compaction runs, the log may retain the latest record for each key:

~~~text
partition 1:
offset 13  key=A  value=SUSPENDED
offset 14  key=B  value=BLOCKED
~~~

Compaction runs asynchronously. Do not expect old records to vanish immediately after a producer sends a new update.

### 4.1. Two Different Key Byte Arrays Are Two Different Compaction Keys

Suppose two records both represent `customer-42` yet are serialized differently:

~~~text
Old record:
  key bytes = [schemaId=101, datum=customer-42]
  value     = ACTIVE

New record:
  key bytes = [schemaId=205, datum=customer-42, region=north]
  value     = SUSPENDED
~~~

The log cleaner treats them as two distinct key byte arrays. After compaction, both records may remain:

~~~text
key bytes A -> customer-42 -> ACTIVE
key bytes B -> customer-42 -> SUSPENDED
~~~

A consumer rebuilding state by reading the compacted topic may observe two records and not know they represent the same logical customer without migration logic.

If two different key byte arrays happen to hash to the same partition, they are still two separate compaction keys. If they hash to different partitions, each partition is compacted independently as well.

### 4.2. Compaction Is Not a Database Upsert by Business ID

A compacted Kafka topic is often used as a changelog or state reconstruction source. However, compaction does not understand SQL-like operations such as:

~~~sql
UPDATE customer_state
SET status = 'SUSPENDED'
WHERE customer_id = 'customer-42';
~~~

It only recognizes key bytes within a partition. If the key encoding changes, a new record does not automatically update old records by logical `customerId`.

Therefore, key formats on compacted topics should be treated as a long-term stable part of the data contract.

## 5. Tombstones and Deleting State in Compacted Topics

In a compacted topic, a tombstone is a record with a **non-null key and a null value**. A tombstone signals that the key has been deleted.

Example:

~~~text
key=customer-42 value={status: "ACTIVE"}
key=customer-42 value={status: "SUSPENDED"}
key=customer-42 value=null
~~~

After the log cleaner runs and the tombstone's configured retention time elapses, old records matching those exact key bytes can be removed.

### 5.1. A Null Key Is Not a Tombstone

| Key | Value | Meaning in a Compacted Topic |
|---|---|---|
| Non-null | Non-null | Record holding state for the key |
| Non-null | Null | Tombstone for those exact key bytes |
| Null | Non-null | Record without a key for compaction grouping |
| Null | Null | Not a way to delete a logical key |

A tombstone requires non-null key bytes to identify which key to delete. Sending a null value with a null key does not delete any customer.

### 5.2. A Tombstone with a New Encoding Does Not Delete Old Key Encodings

Suppose a topic previously stored `customer-42` using encoding A. After changing the schema, the producer sends a tombstone using encoding B:

~~~text
Old record:
  key bytes A -> customer-42
  value = ACTIVE

New tombstone:
  key bytes B -> customer-42
  value = null
~~~

If A differs from B, tombstone B only deletes key B. It does not delete the record with key A. After compaction, the old `ACTIVE` state may persist.

This is one of the most dangerous bugs when changing key schemas on compacted topics: the application assumes an entity was deleted, yet consumers rebuilding state restore the old record.

### 5.3. Tombstones Must Be Sent to the Right Partition

Compaction occurs only within a single partition. To delete an old record, the tombstone must:

- Have serialized key bytes matching the old key exactly.
- Be appended to the partition containing the old record.
- Have a null value.
- Be retained long enough for consumers needing to observe the deletion to receive it.

If the partition count or partitioner changed, sending the same old key through the current partitioner could route the tombstone to a different partition. During migrations, you may need to specify the old partition explicitly and use a serializer producing the exact old byte encoding.

### 5.4. Tombstones Do Not Delete Immediately

Tombstones are retained for a period configured by `delete.retention.ms` so consumers have time to observe the deletion. Afterward, the log cleaner can purge the tombstone along with related old records.

Compaction and tombstone cleanup are asynchronous. Consumers bootstrapping state from a compacted topic must read enough relevant history or use suitable snapshots/offsets. Do not assume tombstones persist forever or vanish immediately upon sending.

## 6. Changing Partition Count Also Affects Keys and Compaction

Even when serialized key bytes stay unchanged, increasing the partition count can change key mapping because the hash is taken modulo the partition count.

Example:

~~~text
Before:
  partitionCount = 4
  customer-42 -> P1

After:
  partitionCount = 8
  customer-42 -> P5
~~~

This is an illustrative mapping. Not every key changes partitions, but a substantial subset of keys can map differently when partition counts change.

Old records remain in old partitions. Kafka does not automatically move old data to new partitions, and compaction does not merge two partitions.

If a consumer reads a compacted topic to rebuild state, the same logical key may appear in both an old partition and a new partition.

### 6.1. Schema Changes and Partition Expansion Compound Risk

There are two independent changes:

1. Key serializer produces new bytes.
2. Partition count changes.

If both occur in the same rollout, it becomes hard to determine which change caused new records to switch partitions. Rollback also becomes more complex because old and new producers may simultaneously write different encodings.

Separate these changes, verify mappings beforehand, and plan migrations for compacted topics.

## 7. Keeping Keys Stable When Value Schemas Must Evolve

A safe design usually keeps keys small, stable, and independent of payload schemas.

Example:

~~~java
public record CustomerState(
    String customerId,
    String name,
    String email,
    String region,
    String status,
    long version
) {}
~~~

The producer uses string `customerId` as the key, and schema evolution applies only to the value:

~~~java
CustomerStateAvro avroValue = toAvro(state);

ProducerRecord<String, CustomerStateAvro> record =
    new ProducerRecord<>(
        "customer-state",
        state.customerId(),
        avroValue
    );

kafkaTemplate.send(record);
~~~

Illustrative serializer configuration:

~~~properties
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=io.confluent.kafka.serializers.KafkaAvroSerializer
~~~

In this model:

- The key is always the `customerId` string following a canonical rule.
- `CustomerStateAvro` is a `SpecificRecord` generated from an Avro schema; `state` is a domain object mapped to Avro before sending.
- The value schema can evolve independently.
- Adding fields to `CustomerState` does not change serialized keys.
- Compaction continues recognizing state versions by the exact same key bytes.
- Tombstones simply use the same `StringSerializer` and the same `customerId`.

This is a straightforward choice whenever business identity can be represented as a stable string or binary identifier.

### 7.1. Keys Should Contain Few Fields

Avoid putting mutable attributes into keys. For example, do not include `customerId`, `displayName`, `region`, and `tier` together if `region` or `tier` can change.

A good key represents immutable identity:

~~~text
customerId = customer-42
~~~

Mutable information resides in the value:

~~~json
{
  "customerId": "customer-42",
  "region": "north",
  "tier": "GOLD",
  "status": "ACTIVE",
  "version": 12
}
~~~

If a key must be composite, define a canonical encoding from the start—such as `tenantId` + `customerId` with an explicit delimiter/length-prefix. Do not alter concatenation or normalization across producers.

### 7.2. Canonicalization Is Part of the Contract

The following values may mean the same thing to the business yet produce different bytes:

~~~text
Customer-42
customer-42
customer-42 with a trailing space
Unicode NFC form
Unicode NFD form
~~~

Standardize:

- Case sensitivity.
- Unicode normalization.
- Leading/trailing whitespace.
- Delimiters and escaping for composite keys.
- Charset, usually UTF-8.
- Null and empty string semantics.
- Key format versioning rules.

Never silently trim or lowercase keys if the business distinguishes those values. Canonicalization must be a business rule published in the contract.

## 8. When Does a Key Schema Truly Need to Evolve?

Requirements may arise such as:

- Adding a tenant ID to keys to isolate namespaces.
- Migrating from numeric IDs to composite IDs.
- Standardizing UUID formatting.
- Adding a namespace or entity type.
- Moving from JSON keys to Avro/Protobuf keys.
- Changing encodings due to serializers or Schema Registry.

Before changing, answer:

1. Does the logical identity change?
2. Do serialized bytes change?
3. Could the key hash to a different partition?
4. Does the topic use compaction?
5. Do consumers store state by key?
6. Are there tombstones or delete events that need the old encoding?
7. Can old and new producers run simultaneously?
8. Is it necessary to re-read the entire topic to rebuild state?

If you only want to pass metadata to consumers, put fields in the value or headers instead of the key. If the key truly must change, treat it as a data contract migration rather than a simple serializer refactor.

## 9. Schema Compatibility Is Not Enough for Key Migrations

Schema Registry can use compatibility modes such as `BACKWARD`, `FORWARD`, `FULL`, and transitive variants. The specific policy determines within what bounds new schemas can be read by old readers or vice versa.

However, these modes do not check whether:

- Two logical keys serialize to identical bytes.
- Keys continue hashing to the same partition.
- New tombstones can delete old records.
- Consumer state stores end up with duplicate entries for the same entity.
- Two producer versions use the same partitioner.
- Partition counts change during rollout.

Therefore, key schema review processes need byte-level contract tests.

### 9.1. Checking Serialized Bytes

A test can serialize the same logical ID using the old and new serializers and compare them:

~~~java
byte[] oldBytes = oldKeySerializer.serialize(
    "customer-state",
    oldKey
);

byte[] newBytes = newKeySerializer.serialize(
    "customer-state",
    newKey
);

boolean sameEncoding = Arrays.equals(oldBytes, newBytes);
~~~

If key bytes differ, migration is not necessarily forbidden, but partition mapping and compaction identity must be evaluated. Run this test with the exact serializer configuration, schema IDs, subject naming strategy, and registry behavior expected in production.

### 9.2. Checking Partition Mapping

With the default partitioner, you can use the same algorithm and partition count to compute expected mappings. However, actual tests should use the exact Kafka client version and partitioner configuration of all producers.

Verify:

- Do V1 and V2 keys land in the same partition?
- Do Java producers and producers in other languages compute the same mapping?
- Does mapping change when partition counts change?
- Are custom partitioners implemented consistently?
- Do any producers specify partitions explicitly?

Do not test only a single sample key. Test a representative set of keys and measure the remap rate.

## 10. Migration Strategies When Key Encoding Must Change

If key bytes must change, select a strategy that controls old data, new data, and tombstones.

### 10.1. Option A: Keep Key Bytes Stable, Evolve Only Value Schema

This is usually the lowest-risk option:

- Keep `StringSerializer` or a canonical binary key.
- Keep the same logical key format across versions.
- Evolve the value schema independently.
- Place new versions and metadata in the value or headers.
- Preserve partition mapping and compaction identity.

This option fits whenever entity identity does not change.

### 10.2. Option B: Create a New Topic Version

If a new key format changes identity or partitioning, creating a new topic is usually easier to control than mutating in place.

Conceptual workflow:

1. Define the new key schema and target partition count.
2. Create the new topic with appropriate cleanup policy, retention, and replication.
3. Read existing data or snapshots to reconstruct state.
4. Transform keys to the new encoding.
5. Publish data to the new topic with new keys.
6. Sync changes occurring during backfill via outbox/CDC or sequenced dual-writes.
7. Compare entity counts, latest versions, and states across both topics.
8. Switch consumers to the new topic at a defined watermark.
9. Stop writing to the old topic after confirming no producers/consumers depend on it.
10. Retain the old topic for the agreed rollback and retention period.

Prevent backfills and live updates from overwriting each other out of order. Use aggregate versions or watermarks to determine which record is newer.

### 10.3. Option C: Tombstone Old Encodings

If you must keep the same compacted topic and purge old key encodings, send tombstones for every old serialized key.

Workflow:

1. Identify all old encodings ever used for the same logical entity.
2. Reconstruct the exact old key bytes or retrieve original bytes from stored data.
3. Identify the partition holding the old record.
4. Publish a tombstone with the exact old key bytes and null value to that partition.
5. Publish the new record using the new key encoding under the new partition mapping.
6. Monitor compaction and delete retention.
7. Rebuild state from scratch to verify old keys no longer appear after compaction completes.

If an entity was written under multiple schema IDs or serializer versions, multiple distinct byte encodings may require tombstones. Sending a tombstone using only the new object is insufficient.

### 10.4. Sending Tombstones with Old Key Bytes

During migration, you can use `ByteArraySerializer` to send the exact old key bytes and target the old partition:

~~~java
byte[] oldSerializedKey = loadOriginalKeyBytes(entityId);
int oldPartition = lookupOriginalPartition(entityId);

ProducerRecord<byte[], byte[]> tombstone =
    new ProducerRecord<>(
        "customer-state",
        oldPartition,
        oldSerializedKey,
        null
    );

byteArrayProducer.send(tombstone);
~~~

This snippet illustrates the principle; the producer must configure `ByteArraySerializer` for both key and value. Retrieve the exact old partition from reliable migration metadata. Do not compute the old partition using the current partition count if the topic was expanded after the old record was written.

If original key bytes are unavailable, recover the exact serializer/schema ID that produced the historical record. You cannot reliably infer old bytes from logical IDs alone if serialization rules changed.

### 10.5. Do Not Arbitrarily Dual-Write Two Encodings to the Same Compacted Topic

If you publish both V1 keys and V2 keys for the same entity to the same compacted topic, compaction treats them as two keys. Consumers may see two independent states.

Dual-writing can help in controlled migrations, provided you:

- Attach migration markers or versions.
- Define which consumer reads which encoding.
- Prevent side effects from running twice.
- Have a strategy to tombstone old keys.
- Establish clear watermarks/cutovers.
- Verify state after compaction.

It is usually easier to operate by dual-writing to two versioned topics and switching consumers to the new topic after backfill and reconciliation.

## 11. Old and New Producers Running Concurrently

During a rolling deployment, old and new producers can run simultaneously. If key schemas differ, the same entity may be written with two encodings.

~~~text
Producer V1 -------- key bytes A ----+
                                     |
                                     v
                                customer-state
                                     ^
                                     |
Producer V2 -------- key bytes B ----+
~~~

Consequences:

- The logical entity appears under two key byte arrays.
- Both producers may pick different partitions.
- Consumers may process two streams in parallel.
- Compaction retains two separate keys.
- V2 tombstones do not delete V1 records.
- Rolling back producers does not automatically merge state written with the new encoding.

Before rollout, determine when old producers stop, how written records are handled, and how consumers read mixed data. Do not rely solely on the new schema being backward compatible.

## 12. Impact on Kafka Streams and State Stores

Kafka Streams uses keys to partition data and manage state stores. If key bytes or partition mappings change, a topology may observe the same logical entity as a different key or on a different task.

For example, a `KTable` storing customer state by key:

~~~java
KTable<String, CustomerState> customers =
    builder.table(
        "customer-state",
        Consumed.with(Serdes.String(), customerStateSerde)
    );
~~~

If keys remain String `customerId` with the same serde, value schemas can evolve independently while state keys remain stable.

If switching to an Avro key with a different schema ID, state stores/changelogs may store different key bytes for the same logical customer. Evaluate state store migrations, repartition topics, and application reset/rebuild strategies.

### 12.1. Repartitioning After Key Changes

If a topology changes keys via `selectKey` or `map`, subsequent grouping/join/stateful operations may trigger repartitioning. Repartitioning creates intermediate topics and distributes data by the new key.

If the new key uses a different encoding, the resulting mapping may differ. Inspect the topology and state stores before deploying. Never assume changing a serde is merely changing how keys are displayed.

### 12.2. State Rebuild May Be Necessary

If a state store already holds old key encodings, you may need to:

- Stop or upgrade the application version in a controlled manner.
- Create a new application ID/state store if state isolation is required.
- Rebuild from the migrated topic.
- Reconcile entity counts and versions.
- Shift traffic once the new state reaches the watermark.
- Keep a rollback path if the new state is incorrect.

Simply deleting local state stores without understanding changelogs and input topics can cause the application to rebuild the same bug or lose recoverability.

## 13. Designing Durable Key Contracts

A key contract should be documented as part of the data API.

Recommended contents:

| Attribute | Example | Rule |
|---|---|---|
| Logical identity | customerId | Immutable across entity lifecycle |
| Serialized format | UTF-8 string | Fixed |
| Canonicalization | lowercase UUID or exact ID | Explicitly specified |
| Null semantics | Null disallowed | Producer validates |
| Partitioning | Java default keyed partitioner | Shared config across producers |
| Schema evolution | Key format frozen | New metadata goes in value |
| Delete semantics | Non-null key + null value | Uses exact key bytes |
| Partition count | 12 partitions | Changes require migration review |
| Compatibility | Key subject policy | Checked independently of value subject |

A useful principle is to keep keys as minimal technical identifiers. Place descriptive fields, states, and mutable attributes in the value.

### 13.1. Composite Keys Need Unambiguous Encoding

If both `tenantId` and `customerId` are required, avoid naive string concatenation:

~~~text
tenant + "-" + customer
~~~

If values can contain the delimiter, two distinct pairs can produce identical strings. Use length-prefixing, standard escaping, or a versioned canonical format.

Conceptual representation:

~~~text
tenantLength | tenantBytes | customerLength | customerBytes
~~~

If you change composite encoding after the topic already holds data, it is still a key migration and requires handling old key bytes/tombstones.

## 14. Checklist Before Changing a Key Schema

| Item | Question to Confirm |
|---|---|
| Logical identity | Did the entity ID change or only the schema object? |
| Serialized bytes | Are key bytes before and after identical? |
| Schema Registry | Does the key subject have its own compatibility policy? |
| Wire format | Does schema ID/framing alter the byte prefix? |
| Partitioner | Do all producers use the same partitioning rules? |
| Partition count | Is the partition count changing in the same rollout? |
| Compaction | Does the topic use `cleanup.policy=compact` or `compact,delete`? |
| Tombstones | Can exact old key bytes and partitions be reconstructed? |
| Producer rollout | Will V1 and V2 producers run concurrently? |
| Consumers | Could consumers see the same entity under two different keys? |
| Kafka Streams | Do state stores/changelogs need rebuilding? |
| Migration | Is there a new topic, backfill, watermark, and cutover plan? |
| Rollback | Can you revert to old producers without creating extra key identities? |
| Validation | Are there byte-level, partition mapping, and compaction tests? |

## 15. Lab: Observing Key Schema Impact on Partitions and Compaction

You can create a test topic with `cleanup.policy=compact` and two producers using different key serializers.

### Step 1: Create a Compacted Topic

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic customer-state-lab \
  --partitions 4 \
  --replication-factor 1 \
  --config cleanup.policy=compact
~~~

Replication factor 1 is suitable only for a single-broker lab environment, not production configurations.

### Step 2: Write Keys Using the Old Encoding

Write state for `customer-42` using key serializer V1. Record the serialized bytes, partition, and offset of the record.

### Step 3: Write the Same Logical ID Using the New Encoding

Use schema/serializer V2 to serialize `customer-42`. Compare the byte array against V1 and inspect the selected partition.

Do not inspect only the deserialized key value; record the byte representation or hash to observe the difference.

### Step 4: Observe the Compacted Topic

Wait for the log cleaner to run. Re-read the topic with a matching serializer/consumer. If key bytes differ, you may see two logical records with the same `customerId` but different key encodings.

Compaction is asynchronous; the lab must wait for the cleaner to process eligible segments. Do not conclude compaction failed simply because old records still appear right after publishing.

### Step 5: Send Tombstones

Send a null value with key V2 and observe the result. A V2 tombstone does not delete the V1 record if key bytes differ.

Next, send a tombstone using the exact V1 key bytes to the old partition and wait for compaction. Compare the rebuilt state before and after.

### Step 6: Experiment with Changing Partition Count

Create another lab topic or increase the partition count in a test environment. Recompute mappings for a set of keys and observe records across old/new partitions. Never experiment with changing partition counts on production topics just to test.

## 16. Common Misconceptions

- **"Same `customerId` means Kafka treats it as the same key."** Kafka uses serialized key bytes.
- **"Schema Registry compatibility guarantees partitions do not change."** Compatibility does not check hash mappings or byte identity.
- **"Adding a field with a default is a safe change for keys."** A new schema can produce a different schema ID and different serialized bytes.
- **"The same key hashes to the same partition forever."** Partition count or partitioner changes can alter mappings.
- **"Compaction groups records by logical ID."** Compaction identifies key bytes within each partition.
- **"A null-value tombstone deletes every version of an entity."** Tombstones only delete exact matching key bytes in the exact partition.
- **"A new tombstone can delete old keys after deserialization."** Brokers do not deserialize keys to compare schemas.
- **"Compaction happens immediately when sending a new record."** The log cleaner runs asynchronously.
- **"Increasing partitions only affects throughput."** It can affect key mapping, ordering, and compacted state.
- **"Changing key serializers can be rolled back simply."** Records written with the new encoding remain and can create logical duplicates.
- **"Kafka Streams automatically merges old and new keys."** State stores and repartitions depend on serialized keys/serdes and topology.

## 17. Conclusion

Kafka keys must be managed as stable data contracts. Partitioners use serialized key bytes to select partitions; log compaction uses key bytes per partition to identify versions of the same key. Schema changes can alter key bytes even when the logical ID stays unchanged. When that happens, records can route to different partitions, compaction preserves two distinct keys, and new tombstones fail to delete old records.

Schema compatibility is necessary for cross-version readability, but it does not replace checking byte identity, partition mapping, and tombstone behavior. For compacted topics, keep keys small, canonical, and stable; evolve schemas primarily in the value. If keys must change, execute a controlled migration via a new topic version or tombstones with exact old key bytes and partitions, accompanied by backfill, watermarks, reconciliation, and a rollback plan.

Before rolling out, test serialized bytes using the exact production serializers, compute mappings with the exact partition count, and run compaction/tombstone tests on a lab topic. This catches logical duplicates, stale state, and deletion bugs early before they reach production systems.
