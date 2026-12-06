# Keyless Record Distribution and Batching Mechanics

A Kafka producer can send records without setting a key. When a producer does not specify a partition, the Kafka client chooses the destination partition. With the default partitioner in modern Kafka versions, keyless records are distributed via *sticky partitioning*: the producer temporarily concentrates records onto one partition to build larger batches, then switches to another partition. This approach reduces small requests and improves send efficiency.

Batching is the mechanism of grouping multiple records into a batch before sending a request to the broker. The producer groups records per partition, so each partition has its own batch. `batch.size` sets the target batch size, `linger.ms` gives the producer extra time to wait for additional records so batches fill further, `buffer.memory` limits the overall buffer memory, and `compression.type` chooses how batches are compressed when sent.

This lesson focuses on keyless data streams and the relationship between sticky partitioning and batching in KAFKA systems. You will observe chosen partitions, tune batching configurations, and evaluate the impact on throughput, latency, memory, and data distribution. This knowledge supports designing Java/Spring Kafka producers for telemetry, logs, or events where ordering by a business entity is not the primary requirement.

## 1. What Is a Keyless Record?

A Kafka record can include a topic, partition, key, value, timestamp, and headers. The key is optional. When a producer sends a record with a `null` key and does not specify a partition, the producer must select a target partition using its partitioner.

For example, a temperature-collection system sends measurements from many devices to the topic `sensor.readings`. If there is no need to ensure every reading from the same device lands in one partition, the application can send keyless records:

```java
kafkaTemplate.send("sensor.readings", reading);
```

In this call, `reading` is the value, and no key is supplied. The Kafka client selects a partition based on the configured partitioner. Omitting the key does not mean records are stored in a random location each time or that the broker picks the partition; this selection occurs on the producer client before sending the request.

A keyed record is typically routed based on its key so records with the same key go to the same partition. A keyless record has no entity-based routing criterion, so the partitioner can distribute load across partitions. The two approaches serve different purposes:

| Characteristic | With Key | Without Key |
|---|---|---|
| Partition selection | Typically based on key and partitioner | Based on the partitioner's distribution strategy |
| Per-entity ordering | Can preserve order for the same key within a partition | No guarantee that the same entity lands in one partition |
| Load distribution | Keys may distribute unevenly | Can distribute load more broadly across partitions |
| Suitable examples | Order events by `orderId`, balances by `accountId` | Independent telemetry, logs, metrics, or events not needing key-based ordering |

If business logic requires event ordering by device, account, or order, do not omit the key merely to boost throughput. Load distribution must respect data semantics before optimizing performance.

## 2. How the Partitioner Handles Keyless Records

The producer chooses a partition in the following general priority order:

1. If the application explicitly specifies a partition in `ProducerRecord`, the producer uses that partition after validating it.
2. If no partition is specified and a key is present, the partitioner applies the key-based routing strategy.
3. If no partition is specified and the key is `null`, the default partitioner uses sticky partitioning in modern Kafka versions.

Sticky partitioning temporarily picks a partition and continues routing keyless records to that partition so the producer can assemble an efficient batch. Once that partition's batch meets the switch condition, the partitioner changes to another partition. Thus, records still spread across partitions over time, while the producer avoids rotating partitions on every single record.

```mermaid
flowchart TD
    A[Producer creates record] --> B{Partition specified?}
    B -- Yes --> C[Use specified partition]
    B -- No --> D{Key present?}
    D -- Yes --> E[Select partition by key]
    D -- No --> F[Sticky partitioner selects partition]
    C --> G[Add record to topic-partition batch]
    E --> G
    F --> G
    G --> H{Batch full or linger expired?}
    H -- No --> G
    H -- Yes --> I[Send batch to broker]
    I --> J[Receive next record; null-key may switch sticky partition when batch fills]
    J --> A
```

Sticky partitioning does not promise every partition has an equal number of records at every instant. It improves load distribution over time while reducing small batches. Under low traffic, new data may temporarily concentrate in one partition longer; as traffic increases, batches fill up and the partitioner has more opportunities to switch partitions.

Exact behavior also depends on the Kafka client version, configured partitioner, and whether the application specifies partitions explicitly. If using a custom partitioner, read and test its rules rather than assuming default sticky behavior.

## 3. Why Does Sticky Partitioning Improve Batching?

Batching groups multiple records into a single unit of transmission. One request can carry many records instead of creating a separate request for every record. This reduces network overhead, syscalls, broker request processing, and compression overhead.

Batches are accumulated per `topic-partition`. If a producer alternates sending single records across multiple partitions, each batch fills more slowly and may be sent containing only a few records. When the producer temporarily concentrates keyless records onto one partition, that partition's batch fills faster. Once the batch triggers a switch condition, the sticky partitioner selects another partition and continues batching.

```mermaid
flowchart LR
    subgraph Producer
      R1[Record 1] --> B0[Batch partition 0]
      R2[Record 2] --> B0
      R3[Record 3] --> B0
      R4[Record 4] --> B1[Batch partition 1]
      R5[Record 5] --> B1
      R6[Record 6] --> B1
    end
    B0 --> Q0[Request to broker]
    B1 --> Q1[Request to broker]
```

The illustration shows two independent batches, each belonging to a partition. Kafka does not merge records from multiple partitions into the same record batch just because they are sent around the same time. A produce request can carry data for multiple partitions, yet record batches remain organized per partition.

If a topic has many partitions while producer traffic is low, each partition receives records more sparsely. Because batches are built per partition, a large partition count can cause many small batches to be sent. This is one reason to size partitions based on actual throughput and parallelism rather than inflating partitions without considering traffic.

## 4. Producer Batching Parameters

The primary parameters are commonly tuned together:

| Parameter | Role | When Increasing the Value |
|---|---|---|
| `batch.size` | Maximum target size of a batch for one partition, in bytes | Greater chance of building large batches and compressing effectively; requires more memory when many partitions are active |
| `linger.ms` | Maximum time the producer waits for more records before sending an unfilled batch | Greater chance of grouping more records; increases maximum wait latency under low traffic |
| `buffer.memory` | Total producer buffer memory reserved for records waiting to be sent | Tolerates more queued data; consumes more heap/memory |
| `compression.type` | Batch compression algorithm, e.g., `none`, `gzip`, `snappy`, `lz4`, `zstd` depending on client | Reduces transmitted and stored bytes; trades off CPU cost and compression/decompression latency |
| `max.request.size` | Limit on the produce request size the client can send | Allows larger requests; must remain compatible with broker and topic message/batch limits |
| `max.block.ms` | Maximum time certain send operations wait for metadata or available buffer space | Allows waiting longer when brokers are slow or buffers are full; the application may block longer |

`batch.size` is a target size, not a guarantee that every batch is filled exactly to that byte value. A batch can be sent early when `linger.ms` expires, when the producer needs to free buffer space, or under other flush conditions. Records larger than the target batch size still need to respect corresponding record/request size limits.

`linger.ms` is also not a mandatory pause before every send. If a batch is already full, the producer can send immediately without waiting for linger time to expire. When traffic is sparse, linger adds a brief window for subsequent records to join the batch.

`buffer.memory` is the producer's shared total buffer across active partitions and pending batches. If the producer generates data faster than the broker acknowledges it, the buffer can fill up. When that happens, `send()` may block up to the configured limit or throw a timeout error if memory cannot be reclaimed in time.

## 5. Configuring Batching in Java and Spring Kafka

Example configuration in `application.yml` for a producer sending keyless telemetry:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      batch-size: 32768
      linger-ms: 5
      buffer-memory: 33554432
      compression-type: gzip
```

In this example, the target batch size is 32 KiB, linger is 5 ms, producer buffer is 32 MiB, and batches are compressed with gzip. This is a starting point for hands-on practice, not an optimal configuration for every workload. Gzip often achieves good size reduction yet can consume more CPU than options like LZ4; benchmark on realistic data before choosing.

Sample data model:

```java
package com.example.kafkalab.event;

import java.time.Instant;

public record SensorReading(
        String sensorId,
        double temperature,
        Instant measuredAt
) {
}
```

Producer sending records without providing a key:

```java
package com.example.kafkalab.producer;

import com.example.kafkalab.event.SensorReading;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class SensorReadingPublisher {
    private static final String TOPIC = "sensor.readings";

    private final KafkaTemplate<String, SensorReading> kafkaTemplate;

    public SensorReadingPublisher(
            KafkaTemplate<String, SensorReading> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, SensorReading>> publish(
            SensorReading reading) {
        // This overload sends the value and leaves the key as null.
        return kafkaTemplate.send(TOPIC, reading);
    }
}
```

If you want to express the `null` key explicitly, create a `ProducerRecord`:

```java
ProducerRecord<String, SensorReading> record =
        new ProducerRecord<>("sensor.readings", null, reading);

CompletableFuture<SendResult<String, SensorReading>> result =
        kafkaTemplate.send(record);
```

No partition is passed in `ProducerRecord`, so the producer's partitioner is allowed to select the partition. If a constructor taking both partition and key is used, the specified partition determines the destination; sticky partitioning does not select a partition for the application in that case.

To verify which partition was chosen, read metadata from the send result:

```java
publisher.publish(reading).thenAccept(result -> {
    var metadata = result.getRecordMetadata();
    log.info("topic={}, partition={}, offset={}, timestamp={}",
            metadata.topic(),
            metadata.partition(),
            metadata.offset(),
            metadata.timestamp());
});
```

`send()` is asynchronous and returns a future. Do not call `.get()` or `.join()` on every single record in a high-load loop, because doing so turns sending into sequential blocking and reduces batching opportunities. In production applications, handle callbacks/futures, send errors, limits on pending tasks, and proper producer shutdown/flush.

## 6. Observing Keyless Records with Kafka CLI

Create a practice topic with three partitions:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic sensor.readings \
  --partitions 3 \
  --replication-factor 1
```

Open a console consumer and print key, partition, and offset:

```bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic sensor.readings \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

Open a second terminal and run the console producer:

```bash
kafka-console-producer.sh \
  --bootstrap-server localhost:9092 \
  --topic sensor.readings
```

Enter several JSON records, one per line:

```json
{"sensorId":"S-01","temperature":25.4,"measuredAt":"2026-11-20T09:00:00Z"}
{"sensorId":"S-02","temperature":26.1,"measuredAt":"2026-11-20T09:00:01Z"}
{"sensorId":"S-03","temperature":24.8,"measuredAt":"2026-11-20T09:00:02Z"}
{"sensorId":"S-01","temperature":25.6,"measuredAt":"2026-11-20T09:00:03Z"}
```

By default, the console producer sends each line as a value with no key. The console consumer will display empty/null keys alongside partitions and offsets. Records may land on different partitions; exact placement depends on the client, partitioner, and topic state. Four records are far too little data to conclude which partition distributes better or whether batches filled.

Inspect topic metadata:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic sensor.readings
```

The output reports partitions, leaders, and replicas. It does not directly tell you how many records the producer grouped per batch; evaluating batching requires inspecting producer metrics or measuring throughput/latency during a controlled load run.

## 7. Experimenting with the Effect of batch.size and linger.ms

For a meaningful comparison, keep the topic, partition count, payload data, number of producers, and run duration constant. Change only one parameter group per run, run long enough to minimize warm-up effects, and record both throughput and latency.

Run three test configurations:

| Run | `batch.size` | `linger.ms` | Observation Goal |
|---|---:|---:|---|
| A | 16 KiB | 0 ms | Baseline, minimal wait time for batching |
| B | 32 KiB | 5 ms | Increase opportunity to form larger batches |
| C | 64 KiB | 10 ms | Further increase batch capacity and accumulation window |

These values are only test configurations. They do not guarantee B or C is always faster than A. Under low traffic, a larger linger can raise latency while batches remain small. With large records or many partitions, large batches can noticeably increase memory usage.

A simple test can generate many independent records in an application loop. Wait for all futures to finish at the end of the run to confirm the producer received send acknowledgments; avoid awaiting each future immediately after each send:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import com.example.kafkalab.event.SensorReading;
import org.springframework.kafka.support.SendResult;

List<CompletableFuture<SendResult<String, SensorReading>>> sends =
        new ArrayList<>();

for (int i = 0; i < 100_000; i++) {
    SensorReading reading = createReading(i);
    sends.add(kafkaTemplate.send("sensor.readings", reading));
}

CompletableFuture.allOf(sends.toArray(CompletableFuture[]::new)).join();
```

Measure elapsed time from before the loop until all futures complete. For larger benchmarks, do not keep an unbounded list of per-record futures in memory because the list itself can consume significant heap; use a producer load generator, divide sends into bounded windows, or aggregate outcomes in groups.

Record these metrics for each run:

- Successful records sent and total duration, yielding records/second.
- Total bytes sent and byte/second throughput if appropriate metrics are available.
- Median, p95, and p99 send latency, rather than looking only at averages.
- Error rate, retry rate, and wait time due to full buffers.
- Producer/broker CPU and producer memory usage.
- Number of partitions that actually received records and the variance across partitions.

When comparing runs, keep `acks`, compression, record size, and partition count identical. Changing multiple variables simultaneously makes it hard to tell which factor caused the difference.

## 8. Compression and Data Transfer Efficiency

Kafka compresses at the batch level. When a batch contains many similar records, the compression algorithm usually has more repetitive data to exploit and achieves a better compression ratio. Batching therefore not only reduces request counts but can also improve compression efficiency.

Common options:

| Codec | General Characteristics | When to Consider |
|---|---|---|
| `none` | No compression, minimal CPU overhead for compression/decompression | Fast internal network, tiny payloads, or CPU-bound systems |
| `gzip` | Often high compression ratio but higher CPU usage | Need to minimize transmitted bytes and sufficient CPU is available |
| `snappy` | Prioritizes speed with moderate compression ratio | High-throughput workloads wanting a balance of CPU and bandwidth |
| `lz4` | Fast compression/decompression, often well suited to large streams | Need lower transfer overhead with low latency |
| `zstd` | Can achieve strong compression ratios and supports multiple compression levels | Need fine-tuning across CPU, ratio, and client version |

Codec availability depends on the Kafka client and dependencies present in the application. Verify that the codec is supported in your deployed version. Compression can reduce network I/O while increasing CPU; the best choice must be validated on actual payloads and load.

## 9. Impact on Ordering and Consumer Groups

Keyless records can be sent to multiple partitions. Kafka preserves ordering within each partition, but there is no global order across partitions. Therefore, two readings from the same `sensorId` can be read from two different partitions and processed concurrently; consumers cannot infer a global order from offsets alone.

Within a consumer group, each partition is assigned to at most one consumer at a time. When a topic has three partitions, one group can process at most three partitions in parallel; adding consumers beyond the partition count does not increase parallelism. When keyless data spreads across partitions, load can divide more evenly, yet each consumer still guarantees ordering only within its assigned partitions.

If business logic requires per-device ordering, use `sensorId` as the key. All records for the same device then generally go to the same partition and preserve order within that partition, at the risk of hot partitions if one device emits far more data than others. Choose between per-entity ordering and load distribution based on business requirements.

Batching does not alter record ordering within a partition. The producer appends records to a partition's batch in send order for that partition; the broker stores the batch in the partition log. However, when an application sends records of the same entity to multiple partitions, batching cannot create global ordering across them.

## 10. Common Issues

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Batches stay small despite large `batch.size` | Low traffic, short `linger.ms`, or too many partitions | Check per-partition record rate and test increasing linger cautiously |
| Latency increases after raising `linger.ms` | Producer waits longer to accumulate records | Track p95/p99; reduce linger if latency SLAs are impacted |
| High producer memory usage | Large batches across many partitions or buffer holding many unacknowledged records | Check partition count, `batch.size`, `buffer.memory`, and broker ack speed |
| Buffer full and `send()` blocks or fails | Producer emits faster than broker sends/acks | Inspect broker, network, retries, buffer, and emit rate |
| Throughput rises but CPU spikes | Expensive compression or producer serializing heavy volumes | Compare codecs, profile CPU, and inspect payload sizes |
| One partition receives more records | Test volume too small, sticky partition holding on one partition, or custom partitioner | Increase test duration and record count; check partitioner and per-partition metrics |
| No key visible in console consumer | Records were sent without keys | Confirm producer does not use keyed overloads or omit key in `ProducerRecord` |
| Events for the same device read out of order | No key, so records may span multiple partitions | Key by `sensorId` if per-device ordering is required |

Do not evaluate sticky partitioning with just a handful of manually typed records. Use a sufficiently large, steady workload across multiple runs to observe partition distribution and batching efficiency. Also avoid increasing `batch.size`, `linger.ms`, and `buffer.memory` simultaneously without monitoring latency and heap.

## 11. Producer Tuning Principles

A practical tuning workflow can proceed as follows:

1. Define SLAs: target throughput, p95/p99 latency, CPU usage, and memory limits.
2. Choose partition count based on required parallelism and expected consumers; avoid excessive partitions that fragment batches under low traffic.
3. Start with moderate batching settings, keeping `acks` and compression fixed during the baseline run.
4. Increase `batch.size` or `linger.ms` incrementally while observing batch/record rates, throughput, and latency.
5. Choose compression after understanding payload size and CPU cost; compare both transmitted bytes and CPU.
6. Monitor buffer usage, block time, retries, and send errors to see whether the producer is bottlenecked by brokers or network.
7. Repeat measurements with production-representative data, then test degraded scenarios with slow or disconnected brokers.

Useful metrics include records sent per second, bytes sent per second, average batch size, request count, request latency, record queue time, available buffer bytes, buffer pool wait time, and retry/error rates. Exact metric names vary by Kafka client version and application metric exporter.

## 12. Key Takeaways

| Concept | Meaning |
|---|---|
| Null key | Record without a key for entity-based routing |
| Partitioner | Producer component that selects the partition for a record |
| Sticky partitioning | Temporarily focusing null-key records on one partition so batches fill more efficiently |
| Batch | Group of records belonging to the same topic-partition sent together |
| `batch.size` | Target size of a batch |
| `linger.ms` | Maximum wait time for additional records to fill a batch |
| `buffer.memory` | Overall buffer memory of the producer |
| `compression.type` | Compression codec applied to batches when sending |

Keyless records fit independent data that does not require per-entity ordering. Sticky partitioning helps producers pack records into batches efficiently while distributing load across partitions over time. Effective tuning requires balancing throughput, latency, CPU, memory, and partition count through realistic load measurements.
