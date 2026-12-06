# Crash Testing to Verify Exactly-Once Scope

Kafka transactions allow an application to consume records from an input topic, process data, write results to an output topic, and commit input offsets within a single transaction. If the transaction commits, output and offsets take effect together; if the transaction aborts, transactional output is not visible to consumers in `read_committed` mode and input offsets do not advance. This mechanism forms the foundation for exactly-once processing within a Kafka-to-Kafka scope.

To understand that exact scope, you need to test different crash points: before sending output, after output has been acknowledged by brokers yet before commit, after sending offsets to the transaction, and after a successful commit. This lesson builds a Java consume-transform-produce application using a stable `transactional.id`, sending offsets via `sendOffsetsToTransaction`, and verifying results with both `read_committed` and `read_uncommitted`.

Exactly-once here guarantees Kafka-to-Kafka results are not duplicated when a transaction is recovered and reprocessed. It does not automatically cover database operations, REST APIs, emails, or systems outside Kafka. Those side effects require inbox/outbox, idempotency, or separate transaction coordination mechanisms.

## 1. What does exactly-once protect?

Suppose the input topic has a record:

~~~text
orders.created: partition 0, offset 100, eventId=evt-100
~~~

The application reads the record, calculates fees, and writes the result to the `payments.processed` topic. A Kafka transaction can group two actions:

1. Write the result record to the output topic.
2. Commit the next offset of the input topic for the consumer group.

These two actions must commit together or abort together. If you simply write output and commit offsets with two independent requests, a crash can occur in between:

| Operation order | Crash occurs after operation | Consequence without transactions |
|---|---|---|
| Write output | Before offset commit | Consumer re-reads input and may write output a second time |
| Commit offset | Before writing output | Input was confirmed yet output was never created; data is lost from the processing flow |
| Independent output write and offset commit | Network failure between the two requests | Application struggles to determine whether one or both operations succeeded |

Kafka transactions close the gap between Kafka output and input offsets with a single commit decision from the transaction coordinator.

~~~mermaid
flowchart TD
    A[Consumer poll input] --> B[Begin transaction]
    B --> C[Transform records]
    C --> D[Send output records]
    D --> E[Send input offsets to transaction]
    E --> F{Commit transaction}
    F -- Commit --> G[Output visible + offsets advanced]
    F -- Abort / crash recovery --> H[Output aborted + offsets unchanged]
    H --> I[Input records are replayed]
    I --> B
~~~

## 2. Components participating in the transaction

| Component | Role |
|---|---|
| Transactional producer | Sends output and controls begin/commit/abort |
| `transactional.id` | Stable identifier of a logical producer for transaction recovery and fencing old sessions |
| Producer ID and epoch | Identifies producer session; a new epoch invalidates an old producer sharing `transactional.id` |
| Transaction coordinator | Manages transaction state and records commit/abort decisions |
| Consumer group metadata | Identifies group/generation when sending offsets into the transaction |
| `sendOffsetsToTransaction` | Places input offsets in the same transaction as output |
| `isolation.level=read_committed` | Returns only transactional records belonging to committed transactions |

When a producer has `transactional.id`, Kafka enables idempotence for the producer. Idempotence protects record send retries within the producer protocol; transactions add the ability to commit or abort a group of records and offsets as a single unit.

The transactional ID must remain stable across restarts of the same logical producer shard, yet unique among concurrently running producers. If two instances share a `transactional.id`, the later-initialized instance increments the epoch and fences the earlier instance. This is a protective mechanism, not a way to share one producer ID across multiple instances.

## 3. Proper consume-transform-produce flow

A transactional processing loop follows this sequence:

1. Consumer polls input records.
2. Producer starts a transaction.
3. Application transforms and sends output records.
4. Wait for sends to complete or handle send errors.
5. Compute the next offset for each partition from successfully processed records.
6. Call `sendOffsetsToTransaction` with the offset map and `consumer.groupMetadata()`.
7. Call `commitTransaction`.

Do not call `consumer.commitSync` or `commitAsync` for offsets of a batch processed under EOS. Committing offsets independently outside the transaction breaks atomicity between output and offsets.

For each partition, the offset sent to the transaction is the next position to read, typically the last successfully processed record's offset plus one. If a batch has multiple records, commit only up to the highest contiguously completed position. Do not commit past failed or unfinished records.

## 4. Preparing the lab environment

Requirements:

- JDK 17 or later and Maven.
- A Kafka cluster with brokers reachable by the application.
- Two separate topics: `orders.created` as input and `payments.processed` as output.
- A dedicated consumer group for the lab test.
- A fixed `transactional.id` for the lab's logical worker.

Create the two topics:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders.created \
  --partitions 3 \
  --replication-factor 1

kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic payments.processed \
  --partitions 3 \
  --replication-factor 1
~~~

A replication factor of one is suitable for a single-broker lab, though it does not verify broker fault tolerance. For multi-broker clusters, choose replication factor and `min.insync.replicas` per your environment's durability policy.

For a single-broker Kafka lab, check internal topic configurations before testing transactions. If the cluster has not yet created these internal topics, brokers must be configured appropriately for lab scale, for example:

~~~properties
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
~~~

These are single-broker lab settings, not for production use. For multi-broker clusters, keep suitable replication factors and min ISR so internal offset/transaction state is fault-tolerant.

Send an input set with unique `eventId` values:

~~~text
eventId=evt-001, orderId=ORD-001, amount=120000
eventId=evt-002, orderId=ORD-002, amount=250000
eventId=evt-003, orderId=ORD-003, amount=80000
~~~

You can use a Java producer or console producer to prepare the data. During a single test run, do not recreate topics or delete group offsets; keep state intact to compare before and after the crash.

Example sending keyed JSON with the console producer:

~~~bash
kafka-console-producer.sh \
  --bootstrap-server localhost:9092 \
  --topic orders.created \
  --property parse.key=true \
  --property key.separator=:
~~~

Enter each record:

~~~text
ORD-001:{"eventId":"evt-001","orderId":"ORD-001","amount":120000}
ORD-002:{"eventId":"evt-002","orderId":"ORD-002","amount":250000}
ORD-003:{"eventId":"evt-003","orderId":"ORD-003","amount":80000}
~~~

A transaction can contain multiple records from multiple partitions. If one record in a batch fails to deserialize or transform and the application aborts the transaction, the entire batch's output is aborted and the batch's offsets do not advance. Upon replay, records that previously succeeded in the same batch are also reprocessed; this is the atomic behavior to account for when designing batches and poison-record handling.

## 5. Maven and producer/consumer configuration

Example Kafka client dependencies in `pom.xml`:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>3.9.1</version>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.2</version>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
    <version>2.18.2</version>
</dependency>
~~~

Choose a Kafka client compatible with your cluster and application dependency management. The example uses JSON strings to focus on transaction semantics.

Producer properties:

~~~java
Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
        "payments-eos-worker-0");
producerProps.put(ProducerConfig.ACKS_CONFIG, "all");
producerProps.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
producerProps.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, "60000");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
~~~

Consumer properties:

~~~java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "payments-eos-lab");
consumerProps.put(ConsumerConfig.CLIENT_ID_CONFIG, "payments-eos-consumer-0");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
consumerProps.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
consumerProps.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "20");
~~~

For a transactional producer, `transactional.id` is mandatory. Transaction timeout must stay within the broker's `transaction.max.timeout.ms`. Total batch processing time must fit within both transaction timeout and `max.poll.interval.ms`; otherwise the transaction may time out or the consumer may rebalance before sending offsets. Do not use the same `transactional.id` for multiple concurrent instances. Consumer auto commit must be disabled; input offsets are sent via the producer transaction.

## 6. Transactional processing code

Event examples:

~~~java
public record OrderCreated(
        String eventId,
        String orderId,
        long amount
) {}

public record PaymentProcessed(
        String eventId,
        String orderId,
        long amount,
        String status
) {}
~~~

Place the event classes, `ExactlyOnceWorker`, `CrashInjector`, and `EosApplication` in the same lab package, such as `com.example.eos`, or add corresponding imports/package declarations when splitting files.

Batch processing method:

~~~java
public final class ExactlyOnceWorker implements AutoCloseable {
    private static final String INPUT_TOPIC = "orders.created";
    private static final String OUTPUT_TOPIC = "payments.processed";

    private final KafkaConsumer<String, String> consumer;
    private final KafkaProducer<String, String> producer;
    private final ObjectMapper mapper;
    private final String crashAt;

    public ExactlyOnceWorker(Properties consumerProps, Properties producerProps,
                             String crashAt) {
        this.consumer = new KafkaConsumer<>(consumerProps);
        this.producer = new KafkaProducer<>(producerProps);
        this.mapper = new ObjectMapper().registerModule(new JavaTimeModule());
        this.crashAt = crashAt == null ? "" : crashAt;
        this.producer.initTransactions();
        this.consumer.subscribe(List.of(INPUT_TOPIC));
    }

    public void runBatch() throws Exception {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofSeconds(2));

        if (records.isEmpty()) {
            return;
        }
        CrashInjector.crashIfRequested(crashAt, "AFTER_POLL");

        Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
        producer.beginTransaction();
        CrashInjector.crashIfRequested(crashAt, "AFTER_BEGIN");

        try {
            for (ConsumerRecord<String, String> record : records) {
                OrderCreated input =
                        mapper.readValue(record.value(), OrderCreated.class);
                PaymentProcessed output = new PaymentProcessed(
                        input.eventId(),
                        input.orderId(),
                        input.amount(),
                        "ACCEPTED");

                String outputJson = mapper.writeValueAsString(output);
                ProducerRecord<String, String> outputRecord =
                        new ProducerRecord<>(OUTPUT_TOPIC, input.orderId(), outputJson);

                producer.send(outputRecord).get();

                TopicPartition partition =
                        new TopicPartition(record.topic(), record.partition());
                offsets.put(partition,
                        new OffsetAndMetadata(record.offset() + 1));
            }

            CrashInjector.crashIfRequested(crashAt, "AFTER_OUTPUT_ACK");
            producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
            CrashInjector.crashIfRequested(crashAt, "AFTER_OFFSETS_SENT");
        } catch (Exception exception) {
            if (exception instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            try {
                producer.abortTransaction();
            } catch (KafkaException abortFailure) {
                exception.addSuppressed(abortFailure);
            }
            throw exception;
        }

        // A commit exception can leave the outcome unknown to this process.
        // Close/restart with the same transactional.id and inspect Kafka state.
        producer.commitTransaction();
        CrashInjector.crashIfRequested(crashAt, "AFTER_COMMIT");
    }

    @Override
    public void close() {
        consumer.close(Duration.ofSeconds(10));
        producer.close(Duration.ofSeconds(10));
    }
}
~~~

Required imports:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.clients.producer.*;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

import java.time.Duration;
import java.util.*;
~~~

This is a skeleton for a single-batch lab. A real application needs a continuous poll loop, controlled shutdown, rebalance handling, bounded batch processing time, and producer error classification. If an error is fatal like `ProducerFencedException` or `InvalidProducerEpochException`, stop the worker and recreate the producer according to the appropriate lifecycle; do not keep using a fenced producer.

The offset map in the example stores the latest processed offset for each partition. The loop processes sequentially so offsets in a partition complete in order. If switching to parallel processing, put only the highest contiguously completed next offset into the map; do not simply take the maximum offset if earlier records remain unfinished.

## 7. Initializing the transactional producer and fencing

Call `initTransactions()` before starting to send transactional records. This call registers the producer with the transaction coordinator, obtains the producer ID/epoch, and finishes handling any unfinished old transactions for the same `transactional.id` when the new producer initializes.

If a new worker starts with the same `transactional.id` while the old worker is still running:

- The new worker receives a new epoch.
- The old worker is fenced.
- Subsequent transaction operations on the old worker can fail with `ProducerFencedException` or the corresponding epoch error.
- The old worker must stop; do not catch the error and continue processing batches as if it still owned `transactional.id`.

In multi-instance deployments, assign `transactional.id` stably per logical shard/partition worker. For example, shard 0 worker always uses `payments-eos-worker-0` across restarts, and shard 1 uses `payments-eos-worker-1`. Do not use one shared string for all replicas.

## 8. Crash points to test

Place fault injection at the following points. Each test run should use an input set with distinct `eventId` values or reset the lab per procedure so results are easy to compare.

| Crash point | Timing | Transaction state | Expected result after recovery |
|---|---|---|---|
| P0 | After poll, before `beginTransaction` | No transactional output yet | Input uncommitted; consumer re-reads |
| P1 | After `beginTransaction`, before sending output | Transaction open, no output yet | Transaction aborted/timed out; input re-read |
| P2 | After output send is broker-acked, before `sendOffsetsToTransaction` | Output appended yet transaction uncommitted | Output invisible to `read_committed`; input re-read |
| P3 | After `sendOffsetsToTransaction`, before `commitTransaction` | Output and offsets inside uncommitted transaction | Both output and offsets abort together; input re-read |
| P4 | After `commitTransaction` returns successfully | Transaction committed | Output visible and input offset advanced; restart does not reprocess committed input |
| P5 | Commit request sent yet client has not received response | Client-side outcome unknown | After restart, inspect transaction state; do not assume commit failed |

P2 and P3 are the two most important points for proving output and input offsets are handled atomically. P5 simulates an ambiguous commit outcome on the client; it can be reproduced by dropping connectivity or killing the process while commit is in progress. You cannot rely solely on client exceptions to know whether the transaction committed or aborted. If `commitTransaction` throws a timeout or loses connection, do not blindly call `abortTransaction` and do not replay the batch under a new `transactional.id`. Close the producer, restart with the same `transactional.id`, let `initTransactions` recover the old state, and compare `read_committed` output with committed offsets.

## 9. Adding a crash hook for the lab

Only use the crash hook in a lab cluster. `Runtime.halt` terminates the JVM immediately and bypasses shutdown hooks, producer close, consumer close, or application flushes. This simulates a process crash more cleanly than `System.exit`, which can run shutdown hooks.

~~~java
public final class CrashInjector {
    private CrashInjector() {}

    public static void crashIfRequested(String configuredPoint,
                                        String currentPoint) {
        if (currentPoint.equalsIgnoreCase(configuredPoint)) {
            System.err.println("CRASH_INJECTED point=" + currentPoint);
            Runtime.getRuntime().halt(137);
        }
    }
}
~~~

Place hooks in the transaction flow:

~~~java
producer.beginTransaction();
CrashInjector.crashIfRequested(crashAt, "AFTER_BEGIN");

for (ConsumerRecord<String, String> record : records) {
    // Deserialize, transform and send output.
    producer.send(outputRecord).get();
}
CrashInjector.crashIfRequested(crashAt, "AFTER_OUTPUT_ACK");

producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
CrashInjector.crashIfRequested(crashAt, "AFTER_OFFSETS_SENT");

producer.commitTransaction();
CrashInjector.crashIfRequested(crashAt, "AFTER_COMMIT");
~~~

To simulate P5, induce a network fault or stop the process while `commitTransaction` is awaiting a response. If the hook runs only after `commitTransaction` returns, that is P4 (commit already confirmed), not P5. After P5, state must be verified from Kafka using `read_committed` output and group offsets.

Example launching the worker looping over batches:

~~~java
package com.example.eos;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public final class EosApplication {
    public static void main(String[] args) throws Exception {
        Properties consumerProps = buildConsumerProperties();
        Properties producerProps = buildProducerProperties();
        String crashAt = System.getenv("CRASH_AT");

        try (ExactlyOnceWorker worker =
                     new ExactlyOnceWorker(consumerProps, producerProps, crashAt)) {
            while (true) {
                worker.runBatch();
            }
        }
    }

    private static Properties buildConsumerProperties() {
        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "payments-eos-lab");
        properties.put(ConsumerConfig.CLIENT_ID_CONFIG, "payments-eos-consumer-0");
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
        properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "20");
        return properties;
    }

    private static Properties buildProducerProperties() {
        Properties properties = new Properties();
        properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        properties.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
                "payments-eos-worker-0");
        properties.put(ProducerConfig.ACKS_CONFIG, "all");
        properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
        properties.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, "60000");
        properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        return properties;
    }
}
~~~

This is a lab application that can be built alongside the event, worker, and `CrashInjector` classes above. In a real application, the loop needs shutdown, rebalance handling, and backoff when polling yields no records. Run without setting `CRASH_AT` for normal processing; each `CRASH_AT` value should be used for only one test run.

Run a worker with the corresponding `CRASH_AT` environment variable:

~~~powershell
$env:CRASH_AT = "AFTER_OUTPUT_ACK"
mvn org.codehaus.mojo:exec-maven-plugin:3.5.0:java "-Dexec.mainClass=com.example.eos.EosApplication"
~~~

After the process exits with code 137, clear `CRASH_AT` and restart the exact same logical worker with the same `transactional.id`. Do not change the group ID or `transactional.id` between the failing run and the recovery run.

~~~powershell
Remove-Item Env:CRASH_AT
mvn org.codehaus.mojo:exec-maven-plugin:3.5.0:java "-Dexec.mainClass=com.example.eos.EosApplication"
~~~

## 10. Why must the same transactional.id be used on restart?

When a process dies mid-transaction, the transaction coordinator may still see an open transaction. Initializing a new producer with the same `transactional.id` obtains a new epoch, fences the old producer session, and lets the coordinator recover the previous transaction according to recorded state.

If you restart with a brand-new `transactional.id`, the new producer does not represent the same logical producer session. It does not fence the old producer under the old ID; the old transaction still resolves via transaction timeout and coordinator recovery. That makes the test hard to reason about and does not reflect the real lifecycle of a producer shard.

Once the new producer succeeds with `initTransactions`, the worker creates a new transaction and the consumer resumes from committed offsets. If the old transaction aborted, input records are re-read. If the old transaction committed, input offsets already advanced and those records are not reprocessed in the group.

## 11. Reading output with read_committed and read_uncommitted

This is an important observation step. A `read_committed` consumer sees only records belonging to committed transactions; a `read_uncommitted` consumer can see uncommitted or aborted transactional records, depending on read position and log state.

Read output with `read_committed`:

~~~bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic payments.processed \
  --from-beginning \
  --consumer-property isolation.level=read_committed \
  --property print.key=true \
  --property print.offset=true
~~~

Read output with `read_uncommitted`:

~~~bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic payments.processed \
  --from-beginning \
  --consumer-property isolation.level=read_uncommitted \
  --property print.key=true \
  --property print.offset=true
~~~

After a P2/P3 crash, output records may have been physically appended to the log while the transaction aborted during recovery. A `read_uncommitted` consumer can see the aborted records; `read_committed` does not return those records. Offsets of appended records are never reused, so the log may have offset gaps.

`read_committed` uses the Last Stable Offset (LSO) as the safe read boundary. An open transaction at the front of the log can prevent `read_committed` consumers from reading records past LSO, even non-transactional records appended later. Once the transaction commits or aborts, LSO can advance.

Therefore, after a P2/P3 crash, if the old producer died yet the transaction has not been resolved by the coordinator, a `read_committed` consumer may temporarily wait at LSO. Restart with the same `transactional.id` so `initTransactions` fences the old producer and finishes recovery, or wait for the broker's transaction timeout; only then conclude that aborted records are not visible. `read_uncommitted` can see records even before the transaction finishes.

Do not compare console output line counts against contiguous offsets. Aborted records and control records can create offset gaps; what to compare is the visible `eventId` set and input offset state.

Exactly-once does not automatically eliminate duplicate input events already present in the source topic. If the same `eventId` was written by an upstream producer as two records at two different offsets, the consumer transaction processes both offsets atomically. To deduplicate by business identity, you still need a stable `eventId` and separate state/inbox deduplication.

## 12. Expected results matrix

Suppose one input event `evt-101` produces one output event `evt-101`:

| Scenario | `read_committed` output | `read_uncommitted` output | Input committed offset |
|---|---|---|---|
| Crash before sending output | No output | No output | Did not advance past input event |
| Crash after output ack, before commit | Aborted output not seen | May see aborted output | Did not advance past input event |
| Crash after `sendOffsetsToTransaction`, before commit | Aborted output not seen | May see aborted output | Did not advance past input event |
| Commit succeeded then crash | Exactly one committed output | Sees committed output | Advanced past input event |
| Commit response lost, transaction actually committed | Sees committed output | Sees committed output | Advanced past input event |
| Commit response lost, transaction actually aborted | No committed output | May see aborted output | Did not advance past input event |

After each crash, restart the worker with the same `transactional.id`, wait for recovery, and process until input group lag reaches 0. The output set visible to `read_committed` must contain exactly one committed result per successfully processed input event in the test. Aborted records may still be visible with `read_uncommitted`, yet must not be counted as committed business output.

## 13. Cross-checking consumer group offsets

Inspect committed offsets before and after each scenario:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group payments-eos-lab
~~~

Record:

- Current offset of each input partition.
- Log end offset.
- Consumer lag.
- Last successfully processed `eventId`.
- Output `eventId` values observed with `read_committed`.

After P2/P3, group offsets must not advance past the uncommitted batch. After recovery, the worker re-reads that batch and commits output + offsets together. After P4, group offsets have advanced; restarting the worker must not produce a second output for already committed input.

Do not use `kafka-consumer-groups --reset-offsets` mid-test if the goal is verifying natural recovery. Resetting offsets creates a different manual replay scenario and can skew conclusions.

## 14. Comparison with at-least-once without transactions

Run a simple baseline: consumer reads input, producer sends non-transactional output, and consumer commits offsets with `commitSync`. If the process dies after output is acknowledged yet before committing offsets, input is re-read and output can be written a second time.

| Characteristic | Manual at-least-once | Kafka transaction consume-transform-produce |
|---|---|---|
| Output send | Independent of offset commit | Inside transaction |
| Input offset | Committed separately | Sent into transaction |
| Crash after output before offset | Can produce duplicate output | Transaction aborts; output invisible to `read_committed` |
| Crash after commit | Output and offsets may diverge if not atomic | Output and offsets commit together |
| Output consumer | Usually reads written records | Needs `read_committed` to exclude aborted output |
| Scope | Depends on commit style and application idempotency | Kafka-to-Kafka atomicity; excludes DB/HTTP |

An idempotent producer alone is insufficient for consume-transform-produce EOS. It prevents certain duplicates from producer protocol retries, yet does not group output records with input offsets. You need `transactional.id`, `beginTransaction`, `sendOffsetsToTransaction`, and `commitTransaction`.

## 15. Testing fencing and zombie producers

Two-process experiment:

1. Start worker A with `transactional.id` `payments-eos-worker-0`.
2. Keep worker A running and processing transactions.
3. Start worker B with the same `transactional.id`.
4. Observe worker B calling `initTransactions` and receiving a new epoch.
5. Worker A performs the next send/commit and gets fenced.
6. Confirm only worker B continues owning `transactional.id`.

Expected results:

- Worker A cannot continue committing transactions with the old epoch.
- Unfinished transactions from A are recovered by the coordinator per commit/abort state.
- Worker B resumes from the consumer group's committed offsets.
- No two valid producers concurrently write under the same `transactional.id`.

Do not run this two-process experiment on business topics. This is a lab exercise intentionally revoking an old producer's authority to operate.

## 16. Exactly-once limits with databases and external services

Kafka transactions only group Kafka records and consumer offsets sent into the transaction. Suppose a worker both writes Kafka output and updates a database:

1. Database commits successfully.
2. Kafka transaction aborts or process crashes before commit.
3. Input is re-read.
4. Database side effect may run a second time.

Kafka cannot roll back a database transaction simply via `abortTransaction`. To protect side effects outside Kafka, use one of these patterns:

| Pattern | How it works |
|---|---|
| Inbox/idempotency key | Store `eventId` in the same database transaction as the business update; replays are skipped |
| Outbox | Write business changes and an outbox row in the same database transaction; a relay publishes outbox to Kafka |
| Transactional integration | Use a coordinated transaction manager if systems genuinely support a shared transaction boundary |
| Reconciliation | Reconcile Kafka and target system states and fix discrepancies via controlled procedures |

Do not claim an application achieves end-to-end exactly-once simply because the producer uses `transactional.id`. Clearly state the scope: Kafka input offsets and Kafka output records, or also database/HTTP side effects.

## 17. Kafka Streams and exactly-once v2

Kafka Streams can manage transactions for input offsets, output records, and state store changelogs. Processing guarantee configuration:

~~~java
Properties streamsProps = new Properties();
streamsProps.put(StreamsConfig.APPLICATION_ID_CONFIG, "payments-streams-eos");
streamsProps.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
streamsProps.put(StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
        StreamsConfig.EXACTLY_ONCE_V2);
~~~

With `exactly_once_v2`, Kafka Streams coordinates transactions and offsets for the topology. Applications still must inspect external side effects outside Kafka, state store retention, throughput, and transaction timeouts. Do not add non-transactional database operations into a processor assuming Kafka Streams automatically includes them in its transaction.

## 18. Errors and situations to recognize

| Error/symptom | Meaning | Action |
|---|---|---|
| `ProducerFencedException` | Old producer session fenced by a newer `transactional.id` epoch | Stop old producer; do not retry using the fenced instance |
| `InvalidProducerEpochException` | Epoch is no longer valid | Initialize a new producer following proper lifecycle |
| Transaction timed out | Transaction exceeded `transaction.timeout.ms` or coordinator could not finish | Investigate batch duration, brokers, and transaction coordinator |
| Commit timeout / lost response | Client does not know commit outcome for sure | Restart with the same `transactional.id` and verify output/offsets from Kafka |
| Consumer sees no output | Output may be aborted or consumer is in `read_committed` before LSO | Check transaction status/recovery and LSO behavior |
| `read_uncommitted` consumer sees records absent in `read_committed` | Records belong to aborted or uncommitted transactions | Do not count those records as committed business output |
| Consumer group offsets do not advance | Transaction aborted or `sendOffsetsToTransaction` uncommitted | Check transaction errors, group metadata, and rebalances |
| LSO does not advance | Long-open transaction or transaction coordinator unfinished | Find hung producer transactions, timeouts, and coordinator logs |
| Two instances continually fence each other | Improper sharing of `transactional.id` | Assign a unique `transactional.id` per logical shard |

## 19. Observability and metrics

In each run, collect:

- Number of transactions started, committed, and aborted.
- Transaction duration and commit latency.
- Producer send errors, retries, timeouts, and fencing exceptions.
- Input group committed offsets per partition.
- Input consumer lag.
- Output `eventId` values visible to `read_committed`.
- Output `eventId` values visible to `read_uncommitted`.
- Elapsed time from process restart until transaction recovery completes.
- LSO state if suitable broker tools/metrics are available.

Application logs should contain transaction attempt ID, `transactional.id` (without credentials), `eventId`, input topic/partition/offset, output topic/partition/offset, and crash point. This helps correlate an input attempt with transaction output and offset commit.

Do not use the `read_uncommitted` record count as the business result count. With aborted transactions, records may exist in the log yet not count as committed output.

## 20. Full lab execution procedure

1. Create two input/output topics and a dedicated consumer group; verify internal topic replication suits the cluster.
2. Send 10 input events with unique `eventId` values and record offsets.
3. Run the worker with a stable `transactional.id` and `CRASH_AT=AFTER_OUTPUT_ACK`.
4. Confirm the process halts abruptly.
5. Read output with `read_uncommitted` to observe appended records; note if `read_committed` is waiting on LSO.
6. Clear `CRASH_AT` and restart with the same `transactional.id` so `initTransactions` recovers the old transaction; do not reset offsets.
7. Once recovery completes, read output with `read_committed` and `read_uncommitted`; record the difference.
8. Verify input group offsets have not advanced past the aborted batch.
9. Wait for the worker to finish processing and consumer lag to reach 0; confirm each input event has one committed output.
10. Repeat with `AFTER_OFFSETS_SENT` and `AFTER_COMMIT`.
11. Run two workers with the same `transactional.id` to observe fencing.
12. Run the at-least-once baseline to compare duplicates when crashing after output before offset commit.
13. Save the result table and classify aborted, committed, replayed, and duplicate records.

## 21. Result recording template

| Run | Crash point | Input offset before | `read_committed` output | `read_uncommitted` output | Input offset after recovery | Conclusion |
|---|---|---:|---|---|---:|---|
| 1 | `AFTER_OUTPUT_ACK` | 0 |  |  |  |  |
| 2 | `AFTER_OFFSETS_SENT` |  |  |  |  |  |
| 3 | `AFTER_COMMIT` |  |  |  |  |  |
| 4 | Commit response lost |  |  |  |  |  |

When filling out the table, use `eventId` as the reconciliation key. Do not just count records because one input can legitimately produce multiple outputs in real workloads; for this lab, the rule is one input event produces one output event.

## 22. Completion criteria

- Explain why output and input offsets must be in the same Kafka transaction.
- Configure a stable `transactional.id` and call `initTransactions` before sending.
- Use `beginTransaction`, send output, `sendOffsetsToTransaction`, and `commitTransaction` in the right order.
- Disable auto commit and do not commit offsets independently in an EOS flow.
- Use `read_committed` to determine committed output.
- Explain why `read_uncommitted` can see aborted records.
- Test crashing after output ack and before commit; prove input is replayed yet aborted output is invisible to `read_committed`.
- Test crashing after commit; prove offsets and output committed together.
- Recognize `ProducerFencedException` and handle zombie producers.
- Clearly state that Kafka-to-Kafka exactly-once excludes database/HTTP side effects.

## 23. Takeaways

| Concept | Role |
|---|---|
| `transactional.id` | Identifies a logical producer across restarts and supports fencing/recovery |
| `initTransactions` | Registers producer epoch and resolves old transactions |
| `beginTransaction` | Starts an atomic group of operations |
| `send` | Writes transactional output |
| `sendOffsetsToTransaction` | Includes input offsets in the transaction |
| `commitTransaction` | Makes output and offsets take effect together |
| `abortTransaction` | Cancels output and offsets of an uncommitted transaction |
| `read_committed` | Reads only committed transactional output |
| `read_uncommitted` | May see aborted/uncommitted records |
| Producer fencing | Prevents an old producer from continuing to write with a stale epoch |

Crash testing only proves exactly-once when checking both output visibility and input committed offsets simultaneously. With Kafka transactions, a crash before commit aborts the transaction and replays input; a successful commit makes output and offsets take effect together. This result applies to Kafka-to-Kafka flows. Any side effects outside Kafka still require their own transactions or idempotency.
