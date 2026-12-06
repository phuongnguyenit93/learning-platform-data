# sendOffsetsToTransaction in Read-Process-Write Kafka Flows

A Kafka application often reads events from an input topic, transforms the data, and writes results to another topic. If the producer writes output successfully but the consumer offset has not been committed, the application can re-read input and write duplicate output. If offsets are committed first and writing output fails, events can be skipped.

Kafka transactions close this gap by putting **output records and input consumer offsets into the same transaction**. The `sendOffsetsToTransaction()` API is the step that registers offsets into the open transaction. When the transaction commits, both output and offsets commit together; when the transaction aborts, neither is considered committed.

## 1. The problem with ordinary offset commits

Suppose a service reads from `orders`, calculates fees, and writes results to `order-fees`.

If the application performs two independent operations:

1. Send results to `order-fees`.
2. Call `consumer.commitSync()` to commit input offsets.

A failure can occur between the two operations:

- Output has been written but offsets are not committed: input is re-read and output may be written a second time.
- Offsets are committed before output is written: output fails while the input has already been skipped when the consumer resumes.

~~~mermaid
flowchart TD
    A["Consumer reads input offset 120"] --> B["Transform event"]
    B --> C["Write output topic"]
    C --> D{"Process encounters failure?"}
    D -->|"Before offset commit"| E["Input is re-read<br/>Output may duplicate"]
    D -->|"Commit offset before output"| F["Output fails<br/>Input was skipped"]
~~~

This is the dual-write problem between Kafka output and consumer offsets. Calling two separate APIs does not make them an atomic operation.

## 2. What does sendOffsetsToTransaction solve?

`sendOffsetsToTransaction()` adds the consumer's reading progress into the producer's transaction. The application performs:

1. Read records from the input topic.
2. Begin a producer transaction.
3. Write transformed records to the output topic.
4. Call `sendOffsetsToTransaction()` with the next offset to read for each partition and consumer group metadata.
5. Commit the transaction.

Kafka coordinates the transaction coordinator and group coordinator so output records and consumer offsets belong to a single transaction. When commit succeeds, both sides are recorded. When aborted, transactional output is not seen by `read_committed` consumers and input offsets do not advance.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant B as Input partition leader
    participant P as Transactional producer
    participant TC as Transaction coordinator
    participant GC as Group coordinator
    participant O as Output partition leader

    C->>B: Fetch input records
    B-->>C: Batch + offsets
    P->>TC: beginTransaction / transaction state
    P->>O: Produce output records
    O-->>P: Produce acknowledgements
    P->>TC: Add offsets to transaction
    P->>GC: TxnOffsetCommit + group metadata
    GC-->>P: Offset accepted into transaction
    P->>TC: EndTxn(commit)
    TC-->>P: Transaction committed
~~~

Key point: the offset sent into the transaction must be the **next offset to read**, not the last processed offset.

## 3. Distinguishing related APIs

| API | Role |
|---|---|
| `producer.beginTransaction()` | Starts a new transaction |
| `producer.send(record)` | Sends an output record in the current transaction |
| `producer.sendOffsetsToTransaction(offsets, groupMetadata)` | Registers consumer group input offsets into the transaction |
| `producer.commitTransaction()` | Commits output and offsets in the same transaction |
| `producer.abortTransaction()` | Aborts the transaction, discarding uncommitted transactional results |
| `consumer.commitSync()` | Commits offsets independently via the consumer; not used to replace `sendOffsetsToTransaction` in EOS flows |

Do not call `consumer.commitSync()` for the same batch after using `sendOffsetsToTransaction()`. Doing so creates a separate commit path outside the transaction and breaks the atomicity the flow requires.

The consumer must disable auto commit:

~~~properties
enable.auto.commit=false
~~~

If auto commit remains enabled, the consumer can commit input offsets independently while the producer transaction is not yet complete.

## 4. Calculating the next offset for each partition

Kafka manages offsets per partition. When adding offsets to a transaction, the application must send the next position to read.

Example received batch:

| Topic-partition | Processed records | Offset to send to transaction |
|---|---|---:|
| `orders-0` | 120, 121, 122 | 123 |
| `orders-1` | 45, 46 | 47 |
| `orders-2` | 90 | 91 |

Formula:

`committed offset = last successfully processed offset + 1`

Do not send the last processed offset. If you send 122 instead of 123, the consumer will re-read record offset 122 on the next startup.

### 4.1. Building the offset map

When a batch is processed sequentially and every record in the batch succeeds, you can take the highest processed offset per partition and add one:

~~~java
Map<TopicPartition, OffsetAndMetadata> offsetsForTransaction(
        ConsumerRecords<String, String> records) {

    Map<TopicPartition, Long> nextOffsets = new HashMap<>();

    for (ConsumerRecord<String, String> record : records) {
        TopicPartition partition = new TopicPartition(
            record.topic(),
            record.partition()
        );

        nextOffsets.merge(
            partition,
            record.offset() + 1,
            Math::max
        );
    }

    Map<TopicPartition, OffsetAndMetadata> offsets =
        new HashMap<>();

    nextOffsets.forEach((partition, nextOffset) ->
        offsets.put(partition, new OffsetAndMetadata(nextOffset))
    );

    return offsets;
}
~~~

This calculation is only safe when every record in the batch up to each partition's highest offset has been processed successfully. If processing in parallel and offset 122 finishes before offset 121, you must not commit 123 while 121 is unfinished. In that case, you must track the contiguous completed offset for each partition.

Offsets may be non-contiguous due to compaction or control records; use the actual offset of the last processed record plus one, rather than assuming batches always start at adjacent offsets.

## 5. ConsumerGroupMetadata and why group metadata must be passed

The modern API has the form:

~~~java
producer.sendOffsetsToTransaction(
    offsets,
    consumer.groupMetadata()
);
~~~

`consumer.groupMetadata()` provides consumer group metadata, including information such as group ID, generation/member identity, and static member identity if configured. This metadata helps the broker verify that offsets are being committed by a still-valid generation/member.

Avoid passing only a `group.id` string when the overload accepting `ConsumerGroupMetadata` is available. If the group has rebalanced and the consumer no longer holds permission to commit offsets for the old generation, the broker can reject the operation instead of accepting offsets from a member that lost its assignment.

Older Kafka client versions have an overload taking `groupId`. For new development, prefer the overload accepting `ConsumerGroupMetadata` if your client version supports it. Check the API of your actual `kafka-clients` dependency before applying.

## 6. Consumer and transactional producer configuration

Example consumer configuration:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=order-fee-processor
enable.auto.commit=false
isolation.level=read_committed
key.deserializer=org.apache.kafka.common.serialization.StringDeserializer
value.deserializer=org.apache.kafka.common.serialization.StringDeserializer
max.poll.records=100
~~~

Example producer configuration:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
transactional.id=order-fee-processor-0
enable.idempotence=true
acks=all
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer
transaction.timeout.ms=60000
~~~

Key points to note:

- `transactional.id` is a stable identifier for a logical transactional producer instance and must be unique among concurrently active instances.
- When the same logical instance restarts, the transactional ID can be reused so the new producer fences the old instance.
- Do not share one transactional ID across multiple concurrently running replicas.
- Transactional producers enable idempotence; related configuration conditions such as `acks=all` are required.
- `transaction.timeout.ms` must cover batch processing, output sending, and commit time; brokers enforce a maximum limit via `transaction.max.timeout.ms`.
- `isolation.level=read_committed` ensures consumers only read output belonging to committed transactions. If the input topic also contains transactional data and the application must not process aborted data, read input with `read_committed` as well.

The values above are lab examples, not optimal settings for every workload.

## 7. Java example: atomic consume-transform-produce

The following example reads a batch from `orders`, transforms it into records for `order-fees`, adds input offsets to the transaction, and then commits.

~~~java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderFeeProcessor {

    public static void main(String[] args) {
        Properties consumerProps = new Properties();
        consumerProps.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        consumerProps.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "order-fee-processor"
        );
        consumerProps.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        consumerProps.put(
            ConsumerConfig.ISOLATION_LEVEL_CONFIG,
            "read_committed"
        );
        consumerProps.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerProps.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerProps.put(
            ConsumerConfig.MAX_POLL_RECORDS_CONFIG,
            100
        );

        Properties producerProps = new Properties();
        producerProps.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        producerProps.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerProps.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerProps.put(
            ProducerConfig.TRANSACTIONAL_ID_CONFIG,
            "order-fee-processor-0"
        );
        producerProps.put(ProducerConfig.ACKS_CONFIG, "all");
        producerProps.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
            true
        );

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(consumerProps);
             KafkaProducer<String, String> producer =
                 new KafkaProducer<>(producerProps)) {

            producer.initTransactions();
            consumer.subscribe(java.util.List.of("orders"));

            while (true) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(500));

                if (records.isEmpty()) {
                    continue;
                }

                producer.beginTransaction();

                try {
                    for (ConsumerRecord<String, String> record : records) {
                        ProducerRecord<String, String> output =
                            transform(record);

                        producer.send(output);
                    }

                    Map<TopicPartition, OffsetAndMetadata> offsets =
                        offsetsForTransaction(records);

                    producer.sendOffsetsToTransaction(
                        offsets,
                        consumer.groupMetadata()
                    );

                    producer.commitTransaction();

                } catch (Exception exception) {
                    try {
                        producer.abortTransaction();
                    } catch (Exception abortException) {
                        exception.addSuppressed(abortException);
                    }

                    throw new RuntimeException(
                        "Kafka transaction failed",
                        exception
                    );
                }
            }
        }
    }

    private static ProducerRecord<String, String> transform(
            ConsumerRecord<String, String> input) {

        String outputValue =
            "{\"sourceOffset\":" + input.offset()
            + ",\"order\":" + input.value() + "}";

        return new ProducerRecord<>(
            "order-fees",
            input.key(),
            outputValue
        );
    }

    private static Map<TopicPartition, OffsetAndMetadata>
    offsetsForTransaction(
            ConsumerRecords<String, String> records) {

        Map<TopicPartition, Long> nextOffsets = new HashMap<>();

        for (ConsumerRecord<String, String> record : records) {
            TopicPartition partition = new TopicPartition(
                record.topic(),
                record.partition()
            );

            nextOffsets.merge(
                partition,
                record.offset() + 1,
                Math::max
            );
        }

        Map<TopicPartition, OffsetAndMetadata> offsets =
            new HashMap<>();

        nextOffsets.forEach((partition, nextOffset) ->
            offsets.put(partition, new OffsetAndMetadata(nextOffset))
        );

        return offsets;
    }
}
~~~

This is an illustrative skeleton. In a real service, add controlled shutdown, logging, metrics, retry/fatal exception handling, and rebalance handling. The sample loop throws exceptions outward to stop the process when a transaction fails; you should not automatically continue with the same producer after every kind of exception.

### 7.1. Sequence within each batch

| Step | Action | Meaning |
|---:|---|---|
| 1 | `consumer.poll()` | Fetch input batch |
| 2 | `producer.beginTransaction()` | Open transaction |
| 3 | `producer.send(output)` | Send output records into the transaction |
| 4 | Compute next offset per partition | Prepare input checkpoint |
| 5 | `sendOffsetsToTransaction()` | Add checkpoint into the transaction |
| 6 | `commitTransaction()` | Commit output and offsets together |

`send()` is asynchronous. `commitTransaction()` flushes pending records and waits for required results before completing the transaction. If you want to detect send errors earlier in a simple example, you can wait on each send's `Future`, though waiting per record reduces batching and throughput.

## 8. What happens when a transaction commits or aborts?

### 8.1. Commit succeeds

When `commitTransaction()` succeeds:

- Output records are committed.
- Input offsets are committed in the same transaction.
- The consumer group continues from the next offset.
- Output consumers with `read_committed` can see the output records.

### 8.2. Abort or failure before commit

When the transaction is aborted:

- Output records belonging to the transaction are not visible to `read_committed` consumers.
- Input offsets are not committed by that transaction.
- The consumer can re-read the input after the group resumes.
- The application can rerun the transformation in a new transaction.

Diagram:

~~~mermaid
flowchart TD
    A["beginTransaction"] --> B["Produce output"]
    B --> C["sendOffsetsToTransaction"]
    C --> D{"commitTransaction"}
    D -->|"Commit"| E["Output visible to read_committed"]
    D -->|"Abort / failure"| F["Output remains uncommitted"]
    E --> G["Input offset advances"]
    F --> H["Input offset does not advance"]
    H --> I["Input can be processed again"]
~~~

Consumers using `read_uncommitted` can see uncommitted or aborted transactional records. Therefore, downstream consumers relying on transaction semantics should configure `isolation.level=read_committed`.

## 9. Rebalances while a transaction is open

A consumer group can rebalance when a consumer misses heartbeats, processes a batch too slowly, partitions are added, or members change. If a consumer loses partition ownership or the group generation changes during processing, metadata sent to `sendOffsetsToTransaction()` may no longer be valid.

Kafka may reject the offset commit inside the transaction. When that happens, the application must abort the transaction and proceed according to the new group state. Do not attempt to commit offsets with stale metadata or call `consumer.commitSync()` to bypass the error.

Several principles:

- Process only records belonging to currently assigned partitions.
- Keep batch processing time within `max.poll.interval.ms`.
- Bound `max.poll.records` based on actual processing time.
- Handle partition revoke/lost properly; do not commit offsets for partitions whose ownership was lost.
- When group metadata is no longer valid, abort the transaction and let the consumer re-read from committed offsets.
- Monitor commit errors, rebalances, transaction aborts, and consumer lag.

If using cooperative rebalancing or a newer group protocol, callbacks and partition revocation timing may differ. Design according to the protocol/assignor and client version deployed.

## 10. Producer fencing and transactional.id

Kafka uses `transactional.id` and producer epoch to protect transaction ownership of a logical producer.

For example, two processes both start with:

~~~properties
transactional.id=order-fee-processor-0
~~~

The new process can increment the epoch and fence the old process. The old producer is no longer allowed to continue sending or committing transactions.

This is consistency-protecting behavior, not an error to retry indefinitely. When encountering `ProducerFencedException`, `InvalidProducerEpochException`, or similar fatal errors:

- Stop using the fenced producer.
- Check whether two instances are using the same transactional ID.
- Ensure transactional IDs are unique across concurrently running logical instances.
- Create/start producers following the designed lifecycle; do not repeat transactions on a producer that has lost ownership.

If a service has multiple replicas, attach an ordinal or stable identity to the transactional ID, such as `order-fee-processor-0`, `order-fee-processor-1`. When restarting the same logical slot, reuse that ID so the new producer fences any leftover old instance.

## 11. Timeouts and transaction size

A transaction spans batch processing, sending output, and registering offsets. If the batch is too large or downstream transformation is slow, the transaction may exceed `transaction.timeout.ms`.

Parameters to review:

| Configuration | Side | Impact |
|---|---|---|
| `transaction.timeout.ms` | Producer | Maximum duration a transaction can remain open per client configuration |
| `transaction.max.timeout.ms` | Broker | Upper bound accepted by the broker for transaction timeout |
| `max.poll.interval.ms` | Consumer | Maximum interval between two poll calls |
| `max.poll.records` | Consumer | Maximum number of records in one poll batch |
| `delivery.timeout.ms` | Producer | Time limit for delivering a record, affecting output sends |

Transaction timeout and max poll interval solve different problems. Increasing `transaction.timeout.ms` does not prevent a consumer from exceeding `max.poll.interval.ms`. Increasing `max.poll.interval.ms` also does not make the broker accept a transaction timeout exceeding its limit.

Choose a batch small enough for transactions to complete reliably. Measure p95/p99 transform time, output send time, and commit time before increasing timeouts.

## 12. sendOffsetsToTransaction vs. consumer.commitSync

| Criterion | `sendOffsetsToTransaction()` | `consumer.commitSync()` |
|---|---|---|
| Where committed | Inside a Kafka producer transaction | Independent offset commit |
| Atomic with output records | Yes | No |
| Used for consume-transform-produce EOS | Yes | Insufficient |
| Requires transactional producer | Yes | No |
| Requires group metadata | Yes, with modern API | Consumer manages membership itself |
| When transaction aborts | Offsets are not committed by the transaction | Separate offset commit may already exist |

If the goal is simply processing and committing offsets with at-least-once semantics, manual `commitSync()` may be suitable. If output and input offsets must commit atomically together in Kafka, use a transactional producer and `sendOffsetsToTransaction()`.

## 13. Exactly-once scope and systems outside Kafka

`sendOffsetsToTransaction()` provides atomicity for Kafka output records and input offsets participating in the transaction. It does not automatically include:

- PostgreSQL/MySQL databases.
- REST or gRPC services.
- Email/SMS providers.
- Payment gateways.
- File systems or object storage.

For example, if an application updates a database and then sends Kafka output in the same flow, a Kafka transaction cannot roll back the database when the Kafka transaction aborts. When a database is the primary source of truth, consider transactional outbox. When a consumer writes to a database, use inbox/deduplication within the same database transaction so side effects are idempotent.

When describing exactly-once, always state the boundary clearly. Kafka EOS does not mean every external system executes the business action exactly once.

## 14. Verifying and monitoring transactional consumers

Signals to monitor:

- Transaction commit rate and abort rate.
- Transaction duration and timeouts.
- Producer fencing and invalid epoch errors.
- Consumer rebalance count.
- Consumer lag by partition.
- Output throughput and request latency.
- Retry counts and number of batches reprocessed.

Inspect the consumer group:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-fee-processor
~~~

Inspect input and output topics:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
~~~

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic order-fees
~~~

These commands inspect metadata and partitions; they do not by themselves prove transactions committed properly. Combine producer/consumer logs, transaction metrics, and a `read_committed` consumer to verify observed output.

## 15. Common errors

| Symptom | Possible cause | How to handle |
|---|---|---|
| Duplicate output after restart | Output and offset commits separated or downstream uses `read_uncommitted` | Put offsets into the transaction, read output with `read_committed` |
| Input skipped | Offsets committed independently before output finished | Do not use `commitSync` for EOS batches |
| `sendOffsetsToTransaction` fails | Group generation/member metadata stale after rebalance | Abort transaction, handle new assignment, and re-read |
| `ProducerFencedException` | Two instances using the same transactional ID or old producer replaced | Check transactional ID uniqueness and lifecycle |
| Transaction timeout | Large batch, slow transform, or slow broker/downstream | Reduce batch, measure latency, adjust timeout within broker limits |
| Output does not appear to consumer | Consumer uses `read_committed` and transaction is uncommitted/aborted | Check transaction state and producer logs |
| Commit transaction fails | Produce error, coordinator, fencing, or timeout | Classify exception; abort/reinitialize as needed |
| Continuous rebalances | Slow poll, unstable heartbeat or group membership | Check `max.poll.interval`, batch size, session, and coordinator |

Do not retry indefinitely on the same producer after fatal errors. Some errors require stopping the instance or creating a new producer under a managed transactional ID.

## 16. sendOffsetsToTransaction implementation checklist

- [ ] Producer has a unique `transactional.id` across concurrently running instances.
- [ ] `initTransactions()` is called before processing.
- [ ] Consumer disables `enable.auto.commit`.
- [ ] Consumer uses a stable `group.id`.
- [ ] Uses `consumer.groupMetadata()` when calling the modern API.
- [ ] Offsets sent to the transaction are the next offsets to read for each partition.
- [ ] Offsets are computed only from contiguously succeeded records.
- [ ] Output records are sent before committing the transaction.
- [ ] `sendOffsetsToTransaction()` is called before `commitTransaction()`.
- [ ] `consumer.commitSync()` is not called for the same EOS batch.
- [ ] Downstream consumers use `read_committed`.
- [ ] Rebalances and partition revocation/loss are handled properly.
- [ ] Transactions finish within timeout and max poll interval limits.
- [ ] Producer fencing and fatal errors are classified; no blind retries.
- [ ] Tested crashes before commit, aborts, and mid-processing rebalances.
- [ ] Does not assume Kafka transactions cover external databases or APIs.

`sendOffsetsToTransaction()` is the bridge between a consumer group's reading progress and a transactional producer's output. When each partition's next offset is included in the transaction alongside output records, Kafka can commit or abort both as a single unit. To achieve these semantics, applications must disable auto commit, pass current group metadata, compute offsets accurately, manage stable transactional IDs, and handle rebalances/fencing properly. Exactly-once guarantees remain within the scope of Kafka transactions; external side effects still require separate inbox, outbox, or idempotency.
