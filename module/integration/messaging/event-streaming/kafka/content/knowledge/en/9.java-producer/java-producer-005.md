# Reading RecordMetadata to Confirm Partition, Offset, and Timestamp

## Learning Objectives

When a producer sends a record to Kafka, the application often needs to know which partition the broker wrote the record to, at what offset, and what timestamp was stored in the log. Kafka returns this information via the `RecordMetadata` object. This serves as the basis for traceable logging, reconciling record positions, measuring send latency, and verifying how the partitioner distributes data.

This lesson explains how to receive `RecordMetadata` using the Kafka Java Producer API and Spring Kafka, read the key metadata fields, distinguish producer-assigned timestamps from broker-assigned timestamps, handle callbacks and send failures, and understand the limits of producer acknowledgements.

After this lesson, learners will be able to:

- Explain when `RecordMetadata` is returned and what it is used for.
- Read topic, partition, offset, timestamp, and serialized record sizes.
- Receive metadata via `Future`, `Callback`, and `KafkaTemplate`.
- Distinguish `CreateTime` and `LogAppendTime` timestamp types.
- Handle asynchronous send errors and timeouts when waiting for results.
- Use metadata to observe partition distribution and trace records.
- Understand why producer acknowledgement does not mean a consumer has processed the business logic.

## 1. Where does RecordMetadata appear in the send flow?

The producer creates a `ProducerRecord` containing topic, key, value, and optionally an application-specified partition or timestamp. The producer serializes the record, selects a partition if the application did not specify one, batches records, and sends them to the broker. When the broker returns a response according to the `acks` setting, the producer completes the send and provides `RecordMetadata`.

~~~mermaid
flowchart TD
    A[Application creates ProducerRecord] --> B[Serialize key and value]
    B --> C[Select partition]
    C --> D[Send batch to broker]
    D --> E{Broker responds per acks}
    E -->|Success| F[RecordMetadata]
    E -->|Failure or expired| G[Exception]
    F --> H[Read topic, partition, offset, timestamp]
    G --> I[Log error, retry per policy]
~~~

`RecordMetadata` is typically received through:

- `Future<RecordMetadata>` when calling `KafkaProducer.send(record)`.
- The callback passed to the `KafkaProducer.send(record, callback)` overload.
- `SendResult.getRecordMetadata()` when using Spring Kafka's `KafkaTemplate`.

Metadata is not the full record object. It does not contain the payload for the application to read back; `ProducerRecord` holds the key, value, and headers that the producer sent.

## 2. Key fields in RecordMetadata

| Field/Method | Meaning | How to Use |
|---|---|---|
| `topic()` | Name of the topic that received the record | Confirm the target data stream |
| `partition()` | Partition number that received the record | Verify the partitioner and load distribution |
| `offset()` | Position of the record within the partition | Trace or reconcile log positions |
| `timestamp()` | Timestamp stored with the record | Analyze event time or broker append time |
| `timestampType()` | Stored timestamp type | Distinguish `CreateTime` and `LogAppendTime` |
| `hasOffset()` | Whether metadata has a valid offset | Check before using `offset()` |
| `hasTimestamp()` | Whether metadata has a timestamp | Check before interpreting `timestamp()` |
| `serializedKeySize()` | Key size after serialization, in bytes | Observe record size |
| `serializedValueSize()` | Value size after serialization, in bytes | Monitor payload size and batching |

### 2.1. Topic and partition

`topic()` returns the record's topic. `partition()` returns the actual partition to which the producer sent the record. If the application did not specify a partition in `ProducerRecord`, the producer partitioner decides the partition based on the key or the distribution policy for keyless records.

Example:

~~~text
topic=orders partition=2
~~~

This output indicates the record was written to partition 2 of the `orders` topic. It is useful for checking whether keys are distributing as designed or whether a hot partition exists.

### 2.2. Offset

`offset()` is the record's position within the partition. An offset is meaningful only within the scope of a single topic-partition, not as a global sequence number across the topic or cluster.

Example:

~~~text
topic=orders partition=2 offset=1048
~~~

A record's position can be uniquely identified by the tuple `(topic, partition, offset)`. Logging only offset `1048` without the topic and partition is insufficient for tracing.

Offsets are assigned by the broker when records are appended to the partition. Offsets may be non-contiguous in cases such as compaction or due to batch/transaction control records; do not assume two visible adjacent records always have offsets differing by exactly one.

With producers configured with `acks=0`, the broker does not send acknowledgements. The application cannot rely on metadata to confirm the broker-assigned offset; check `hasOffset()` before reading `offset()`. Examples in this lesson use `acks=all` to receive broker acknowledgements.

### 2.3. Timestamp

`timestamp()` returns the timestamp stored in record metadata. Its meaning depends on the timestamp type:

- `CreateTime`: timestamp supplied by the producer, or generated by the producer client when the application does not specify one.
- `LogAppendTime`: broker overwrites the timestamp with the time the broker appended the record to the log.

Topics can configure `message.timestamp.type` to select the timestamp type. With `CreateTime`, the timestamp can represent when the business event occurred if the application explicitly supplies event time. With `LogAppendTime`, the timestamp reflects when the broker recorded it, which is useful for observing ingestion time.

The timestamp is neither the time the callback runs nor the time a consumer finishes processing. To measure elapsed time from sending to receiving acknowledgement, the application should measure elapsed time itself using a monotonic clock such as `System.nanoTime()`.

If metadata may lack a valid timestamp, check `hasTimestamp()` before interpreting the value. Do not assume the timestamp is UTC or business occurrence time unless timezone and timestamp source conventions are established.

### 2.4. Serialized key and value sizes

`serializedKeySize()` and `serializedValueSize()` report the byte counts after the serializer converts the key/value into wire format. This is not necessarily the original in-memory JSON length; serializers, encodings, and schema formats can alter size.

These two fields help detect unexpectedly large payloads or oversized keys. They do not include total overhead from record batches, protocol framing, headers, or network framing.

## 3. Receiving RecordMetadata with KafkaProducer

The examples below use the Kafka Java client directly with String serializers.

### 3.1. Producer configuration

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.common.serialization.StringSerializer;

public class ProducerFactory {

    public static KafkaProducer<String, String> create() {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("key.serializer", StringSerializer.class.getName());
        props.put("value.serializer", StringSerializer.class.getName());

        // Require acknowledgement from the entire current ISR.
        props.put("acks", "all");
        props.put("enable.idempotence", "true");
        props.put("delivery.timeout.ms", "120000");

        return new KafkaProducer<>(props);
    }
}
~~~

`acks=all` instructs the broker to acknowledge only after the record is replicated according to ISR rules. The topic or broker `min.insync.replicas` setting still determines the minimum number of synchronized replicas required to accept writes under `acks=all`. `enable.idempotence=true` helps the producer prevent duplicate writes from internal retries within the guarantee scope of a producer session.

### 3.2. Waiting on Future to retrieve metadata

`send(record)` returns `Future<RecordMetadata>`. The application can call `get()` to wait for the broker response:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class SyncMetadataExample {

    public static void main(String[] args) {
        try (KafkaProducer<String, String> producer = ProducerFactory.create()) {
            ProducerRecord<String, String> record =
                new ProducerRecord<>("orders", "order-42", "{\"status\":\"CREATED\"}");

            try {
                RecordMetadata metadata =
                    producer.send(record).get(10, TimeUnit.SECONDS);

                printMetadata(metadata);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting for Kafka", ex);
            } catch (ExecutionException ex) {
                throw new IllegalStateException("Kafka rejected or failed to send record", ex.getCause());
            } catch (TimeoutException ex) {
                throw new IllegalStateException("Timed out waiting for send result", ex);
            }
        }
    }

    private static void printMetadata(RecordMetadata metadata) {
        System.out.printf(
            "topic=%s partition=%d offset=%d timestamp=%d timestampType=%s%n",
            metadata.topic(),
            metadata.partition(),
            metadata.offset(),
            metadata.timestamp(),
            metadata.timestampType()
        );
    }
}
~~~

The advantage of this approach is simple control flow: execution continues only after the send outcome is known. The disadvantage is that `get()` blocks the current thread. If called per record in a high-load loop, the application loses the producer's batching and asynchronous sending benefits.

`Future.get(timeout)` timing out does not guarantee Kafka failed to write the record. The request may still be processing or the acknowledgement may simply be delayed. Do not automatically resend a record merely because the waiting thread timed out without business-level idempotency; resending can create duplicate events.

### 3.3. Reading metadata safely

A shared helper can inspect fields defensively across scenarios:

~~~java
private static void printMetadataSafely(RecordMetadata metadata) {
    String offsetText = metadata.hasOffset()
        ? Long.toString(metadata.offset())
        : "unavailable";

    String timestampText = metadata.hasTimestamp()
        ? Long.toString(metadata.timestamp())
        : "unavailable";

    System.out.printf(
        "topic=%s partition=%d offset=%s timestamp=%s keyBytes=%d valueBytes=%d%n",
        metadata.topic(),
        metadata.partition(),
        offsetText,
        timestampText,
        metadata.serializedKeySize(),
        metadata.serializedValueSize()
    );
}
~~~

Under acknowledged configurations like `acks=1` or `acks=all`, metadata usually contains offset and timestamp. Checking `hasOffset()`/`hasTimestamp()` keeps code from assuming those fields are always available, especially when changing producer settings or client versions.

## 4. Receiving metadata asynchronously with Callback

To maintain throughput, producers typically send records asynchronously and process results in a callback. Kafka invokes the callback on send success or failure.

~~~java
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class CallbackMetadataExample {

    public static void publish(
            KafkaProducer<String, String> producer,
            String orderId,
            String payload) {

        long startedAt = System.nanoTime();
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);

        producer.send(record, (metadata, exception) -> {
            long ackLatencyMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt
            );

            if (exception != null) {
                System.err.printf(
                    "send failed orderId=%s latencyMs=%d error=%s%n",
                    orderId,
                    ackLatencyMs,
                    exception.getMessage()
                );
                return;
            }

            System.out.printf(
                "send succeeded topic=%s partition=%d offset=%d timestamp=%d latencyMs=%d%n",
                metadata.topic(),
                metadata.partition(),
                metadata.offset(),
                metadata.timestamp(),
                ackLatencyMs
            );
        });
    }

    public static void main(String[] args) {
        try (KafkaProducer<String, String> producer = ProducerFactory.create()) {
            publish(producer, "order-42", "{\"status\":\"CREATED\"}");
            publish(producer, "order-43", "{\"status\":\"CREATED\"}");
            producer.flush();
        }
    }
}
~~~

In the example, the callback handles both cases:

- `exception != null`: the send failed after configured producer retries or encountered a send error.
- `exception == null`: `metadata` holds the broker-confirmed location.

Callbacks run on the producer's I/O thread. Keep callbacks short: log, update metrics, or forward the result to another executor. Avoid slow database queries, HTTP calls, awaiting Futures, or synchronous send calls inside a callback, as they can stall the producer's response-processing loop.

`flush()` waits for previously sent records to complete and their callbacks to run. In long-running applications, avoid calling `flush()` after every record since that impairs batching; normally flush at clear synchronization boundaries or before closing the producer.

## 5. Specifying partition and timestamp in ProducerRecord

Applications can specify a partition or timestamp when creating a record. If `partition` is `null`, the producer partitioner selects the partition automatically.

~~~java
long eventTime = System.currentTimeMillis();

ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    null,          // Let the partitioner choose the partition.
    eventTime,     // Application-provided timestamp.
    "order-42",    // Key.
    "{\"status\":\"PAID\"}"
);

producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        System.err.println("Send failed: " + exception.getMessage());
        return;
    }

    System.out.printf(
        "partition=%d offset=%d timestamp=%d timestampType=%s%n",
        metadata.partition(),
        metadata.offset(),
        metadata.timestamp(),
        metadata.timestampType()
    );
});
~~~

If a partition is specified directly, the producer sends to that partition and metadata returns the actual partition used. Only do this when the application has a clear reason; manual partition assignment can skew load and couple code to the current partition count.

When sending the same key without specifying a partition, the default partitioner consistently routes the same key to the same partition while the partition count and partitioner configuration remain stable. If partition count increases or the partitioner changes, the key may map to a different partition.

## 6. Timestamp: CreateTime and LogAppendTime

Timestamps can represent two different points in time:

| Timestamp Type | Timestamp Source | Meaning |
|---|---|---|
| `CreateTime` | Producer or application | Time the record was created / event occurred per producer clock |
| `LogAppendTime` | Broker | Time the broker appended the record to the log |

Example topic using `CreateTime`:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config message.timestamp.type=CreateTime
~~~

Example switching to `LogAppendTime`:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config message.timestamp.type=LogAppendTime
~~~

Verify configuration:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
~~~

When using `CreateTime`, producer hosts need synchronized clocks if timestamps are used for time comparisons or time-based analytics. When using `LogAppendTime`, the timestamp reflects when the broker received the record, but cannot replace an earlier business occurrence timestamp.

Acknowledgement latency should be measured separately:

~~~java
long startedAt = System.nanoTime();
producer.send(record, (metadata, exception) -> {
    long elapsedNanos = System.nanoTime() - startedAt;
    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
    // elapsedMs is the time from send() to callback completion.
});
~~~

Do not subtract `metadata.timestamp()` from `System.currentTimeMillis()` to compute send latency unless timestamp type, timezones, and clock skew are controlled.

## 7. Reading RecordMetadata in Spring Kafka

Spring Kafka wraps the Kafka Producer API with `KafkaTemplate`. In Spring Kafka 3.x, `send()` methods return `CompletableFuture<SendResult<K,V>>`. `SendResult` contains both `ProducerRecord` and `RecordMetadata`.

### 7.1. application.yml configuration

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
        delivery.timeout.ms: 120000
~~~

### 7.2. Sending and reading metadata with CompletableFuture

~~~java
import java.util.concurrent.CompletableFuture;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, String>> publish(
            String orderId,
            String payload) {

        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);

        return kafkaTemplate.send(record)
            .whenComplete((result, exception) -> {
                if (exception != null) {
                    System.err.printf(
                        "Kafka send failed orderId=%s error=%s%n",
                        orderId,
                        exception.getMessage()
                    );
                    return;
                }

                RecordMetadata metadata = result.getRecordMetadata();
                System.out.printf(
                    "Kafka send succeeded topic=%s partition=%d offset=%d timestamp=%d%n",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset(),
                    metadata.timestamp()
                );
            });
    }
}
~~~

The application can return the `CompletableFuture` to the caller to continue asynchronous processing. Do not call `join()` or `get()` on a request thread unless waiting for the result is genuinely required, as doing so makes the flow synchronous and can increase latency.

In Spring Kafka 2.x, the send API typically uses `ListenableFuture` and `addCallback`; check your exact dependency version before copying 3.x examples. `SendResult.getRecordMetadata()` remains the place to retrieve metadata for a successfully sent record.

### 7.3. Sending with an explicit timestamp

`KafkaTemplate` supports overloads accepting partition and timestamp:

~~~java
Long eventTimestamp = System.currentTimeMillis();

kafkaTemplate.send(
    "orders",
    null,              // Partition chosen by partitioner.
    eventTimestamp,
    "order-42",
    "{\"status\":\"SHIPPED\"}"
).whenComplete((result, exception) -> {
    if (exception != null) {
        System.err.println("Send failed: " + exception.getMessage());
        return;
    }

    RecordMetadata metadata = result.getRecordMetadata();
    System.out.printf(
        "partition=%d offset=%d timestamp=%d%n",
        metadata.partition(),
        metadata.offset(),
        metadata.timestamp()
    );
});
~~~

The broker may replace the timestamp under `message.timestamp.type=LogAppendTime`; therefore, read `RecordMetadata.timestamp()` to observe the actual stored timestamp.

## 8. Handling errors and timeouts when retrieving metadata

Not all errors occur at the same stage:

- Configuration or serialization errors can happen immediately during `send()`.
- Metadata lookup or buffer allocation failures can cause `send()` to block up to `max.block.ms`.
- Network, broker, or delivery timeout errors can be returned through the `Future`/`Callback`.
- When waiting on a `Future` with a separate timeout, `get(timeout)` can throw `TimeoutException` even though the request may still complete later.

Common errors:

| Error | Possible Cause | Resolution |
|---|---|---|
| `SerializationException` | Serializer cannot process key/value | Check data types, serializer, and schema |
| `TimeoutException` waiting on `Future` | Result not received within application wait window | Check broker/network and distinguish wait timeout from delivery timeout |
| `TimeoutException` during send | Metadata or buffer unavailable within `max.block.ms` | Check bootstrap servers, broker availability, and producer buffer |
| `NotEnoughReplicas` | ISR is below `min.insync.replicas` when using `acks=all` | Restore replicas and inspect replication health |
| `NotEnoughReplicasAfterAppend` | ISR shrank during write before meeting acknowledgement requirements | Inspect failing brokers, network, and ISR |
| `RecordTooLargeException` | Record or batch exceeds limit | Reduce payload size or adjust message/batch size limits appropriately |
| `TopicAuthorizationException` | Principal lacks write permission on the topic | Check ACLs and producer identity |

When waiting on a `Future` times out, do not conclude the record was definitely not written. If the application retries with a new send, use an event ID/idempotency key at the business layer so consumers can recognize duplicate events.

Producer idempotence protects retries performed by the same producer session under the Kafka protocol; it does not replace business-level idempotency when the application resends a new record after a timeout or process restart.

## 9. RecordMetadata and acknowledgement levels

`RecordMetadata` must be interpreted alongside the producer configuration:

| `acks` | Acknowledgement Behavior | Meaning When Reading Metadata |
|---|---|---|
| `0` | Producer does not wait for broker acknowledgement | Do not rely on offset to confirm broker append |
| `1` | Leader broker acknowledges after appending to local log | Metadata confirms leader-level acknowledgement |
| `all` | Waits for ISR replicas meeting acknowledgement conditions | Metadata confirms per ISR state and `min.insync.replicas` |

`acks=all` does not mean every replica ever configured must respond. It applies to the current ISR and `min.insync.replicas`. Design replication factor, min ISR, and producer `acks` together.

Receiving metadata successfully only confirms the send completed per the acknowledgement configuration. It does not prove:

- A consumer has received the record.
- A consumer has committed its offset.
- A downstream database or service has updated successfully.
- Business logic has executed exactly once.

When sending records inside a Kafka transaction, individual record acknowledgements may arrive before the transaction commits. Consumers configured with `isolation.level=read_committed` only see records after the transaction commits; records from an aborted transaction will not be treated as committed data.

## 10. Using metadata for tracing and monitoring

### 10.1. Structured logging

On a successful send, log sufficient fields to locate the record again:

~~~text
event=KafkaSendSucceeded
topic=orders
partition=2
offset=1048
timestamp=1732100000000
eventId=evt-8f21
correlationId=req-7a11
~~~

`eventId` and `correlationId` are application-managed business metadata. Avoid logging sensitive payloads just for tracing; IDs, topic, partition, offset, and send outcome are normally sufficient.

### 10.2. Checking partition distribution

Collect record counts and byte counts per partition from metadata to spot skewed distribution:

| Partition | Successful Records | Successful Bytes |
|---:|---:|---:|
| 0 | 12.400 | 8,2 MiB |
| 1 | 12.100 | 8,0 MiB |
| 2 | 37.900 | 25,1 MiB |

If one partition receives disproportionately more records or bytes, check key cardinality, hot keys, custom partitioners, and partition count changes. Correlate producer metrics with broker metrics and consumer lag.

### 10.3. Measuring acknowledgement latency

Measure elapsed time from calling `send()` to callback completion using `System.nanoTime()`. Do not use the record timestamp as acknowledgement latency.

Recommended metrics to track:

- Send success/failure rate.
- Average and percentile latencies (`p95`/`p99`).
- Record/byte rate by topic and partition.
- Serialized key/value sizes.
- Retry counts and delivery timeout errors.
- Distribution skew across partitions.

`RecordMetadata` is per-record data; aggregated metrics should be exported via Micrometer/JMX or an observability platform rather than logging every single record under high load.

## 11. Hands-on exercises

### Exercise 1: Reading metadata with KafkaProducer

1. Create a topic `orders-lab` with three partitions.
2. Configure a producer with `acks=all` and String serializers.
3. Send records with keys `order-1`, `order-2`, and `order-3`.
4. Print topic, partition, offset, timestamp, and serialized sizes.
5. Resend multiple records with the same key and observe the partition.

**Expected outcome:** learners can explain how partitions are chosen and that offsets are scoped to each partition.

### Exercise 2: Comparing callback and Future

1. Send a record using `Future<RecordMetadata>` and `get(timeout)`.
2. Send a batch of records using a callback.
3. Measure acknowledgement time using `System.nanoTime()`.
4. Compare complexity and the impact of blocking on throughput.
5. Test a short wait timeout in a lab environment and observe why a timeout does not prove a record was not written.

### Exercise 3: Timestamp types

1. Send a record with an explicit timestamp to a topic using `CreateTime`.
2. Read `timestamp()` and `timestampType()` from metadata.
3. Switch the topic to `LogAppendTime` and send another record.
4. Compare the received timestamps.
5. Explain why metadata timestamp is not acknowledgement latency.

### Exercise 4: Spring Kafka

1. Configure `KafkaTemplate<String, String>`.
2. Send a keyed record and retrieve `SendResult.getRecordMetadata()`.
3. Log topic, partition, offset, and timestamp.
4. Test sending to a nonexistent topic or a topic lacking write ACLs in an appropriate environment.
5. Handle exceptional completion of `CompletableFuture`.

## 12. Self-check questions

1. At what stage of the send process is `RecordMetadata` returned?
2. Why should `offset` be accompanied by `topic` and `partition` when tracing?
3. How does `timestamp()` differ from callback completion time?
4. Where do `CreateTime` and `LogAppendTime` obtain their timestamps?
5. When might `hasOffset()` not provide a broker-assigned offset?
6. Why can calling `Future.get()` for every record reduce throughput?
7. Why should producer callbacks be kept short?
8. How does `acks=all` relate to ISR and `min.insync.replicas`?
9. Does receiving metadata successfully on the producer prove a consumer processed the record?
10. Why is a timeout waiting on a `Future` insufficient to conclude a record was not written?

By reading `RecordMetadata` properly, applications can confirm acknowledged record locations, trace data, and monitor producers. Interpreting metadata must always take partition, timestamp type, `acks` settings, and downstream processing state into account.
