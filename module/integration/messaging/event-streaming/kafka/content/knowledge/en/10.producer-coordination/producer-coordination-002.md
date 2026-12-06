# `batch.size` and `linger.ms` in latency-throughput trade-offs

A Kafka producer does not need to send each record as a separate request. The producer groups records into batches per partition and sends them to the broker. Two configurations that directly affect how batches are grouped are `batch.size` and `linger.ms`: `batch.size` defines the target batch size threshold the producer aims for, while `linger.ms` specifies how long the producer can wait for additional records to fill a batch further before sending.

Increasing batching capability typically reduces the number of requests, uses network and CPU more efficiently, and improves compression efficiency. In return, the producer may hold records in the accumulator longer, increasing send latency. If the chosen batch is too large or the wait is too long, more producer memory is occupied and p95/p99 latency can increase. Therefore, there is no single optimal pair of values for all workloads; you must measure on traffic close to production.

## Lesson objectives

After this lesson, you will be able to:

- Explain the accumulator and per-partition batching mechanism.
- Distinguish the roles of `batch.size` and `linger.ms`.
- Analyze the impact on latency, throughput, compression, and producer memory.
- Identify the effects of partition count, key distribution, and record emission rate on batch size.
- Configure both parameters using the Java Kafka client and Spring Kafka.
- Read producer metrics to determine when to increase or decrease batching.
- Design controlled measurements instead of adjusting configurations by guesswork.

## 1. Why does the producer need batching?

Suppose a service emits 50,000 events per second. If each event were sent in a separate request, the producer and broker would have to handle a huge number of small requests. Every request incurs protocol, scheduling, network, and broker processing overhead. Grouping multiple records into one batch amortizes those costs across many records.

Batching brings several benefits:

- Reduces the number of requests needed to send the same number of records.
- Increases useful payload per network transmission.
- Reduces request-processing overhead on both producer and broker.
- Creates larger data blocks for compression, usually improving the compression ratio.
- Can increase throughput when the system is constrained by request overhead or network costs.

Batching also has costs. The producer must hold records in memory before sending, and sometimes wait for more records to arrive. For applications requiring very fast responses per event, this wait time can increase latency. The goal of tuning is to find a balance between transmission efficiency and wait time.

## 2. How does the producer group records into batches?

When the application calls `send(record)`, the Kafka producer serializes the key and value, determines the target partition, and adds the record to that partition's accumulator. The producer maintains in-progress batches for partitions that have data to send.

```mermaid
flowchart TD
    A[Application calls send] --> B[Serialize key and value]
    B --> C[Select partition]
    C --> D[Add record to partition accumulator]
    D --> E{Batch full?}
    E -- Yes --> G[Enqueue batch for sending]
    E -- No --> F{linger.ms expired?}
    F -- No --> D
    F -- Yes --> G
    G --> H[Send request to broker]
    H --> I[Receive result and complete callback/future]
```

This is a conceptual model. The producer can also send a batch due to other conditions such as flush, closing the producer, memory pressure, or request state. Sending a batch and the broker acknowledging a successful write are two separate stages.

### 2.1. Batches are grouped by partition

Producer batches are tied to the target partition. Records belonging to different partitions are not mixed into the same partition record batch. The producer can send data for multiple partitions in a single network request, but each partition still has its own batch inside that request.

This has practical implications: partition count and key distribution affect how well batches fill up. If a producer sends data to very many partitions at a low rate per partition, each batch may contain only a few records even if overall producer throughput is fairly high.

Example:

```text
Producer accumulator

Partition 0: [record A] [record B] [record C] ---> Batch 0
Partition 1: [record D] [record E]             ---> Batch 1
Partition 2: [record F]                         ---> Batch 2

Batches are sent according to the producer's request mechanism.
```

If a hot key causes most records to go to one partition, that partition's batch can fill quickly, but the partition becomes a bottleneck. If keys are evenly spread across many partitions while the per-partition rate is low, the producer may create many small batches. You need to inspect both per-partition metrics and overall producer metrics.

## 3. `batch.size`: the batch size threshold

`batch.size` is measured in bytes and sets the target size for each partition's record batch. The producer tries to accumulate records into a batch until the batch reaches this threshold or until the batch needs to be sent due to another condition.

Configuration example:

```properties
batch.size=32768
```

The value above equals 32 KiB. It is only a configuration example, not a default recommendation for every application.

### 3.1. What can increasing `batch.size` improve?

When a batch can hold more records:

- The producer has the opportunity to send fewer batches for the same number of records.
- Request and protocol overhead is amortized across more records.
- Compression typically has more data to find repeated patterns, potentially achieving a better compression ratio.
- Throughput can increase if the system is limited by the overhead of small requests.

However, a larger batch is only useful if the per-partition record rate is high enough to fill the batch or the wait time allows the producer to accumulate more records. If traffic is very sparse, increasing `batch.size` may not change the number of records in a batch because `linger.ms` expires first.

### 3.2. Trade-offs of large batches

Large batches can increase the memory the producer needs to allocate for active partitions. `batch.size` applies per partition batch, so the number of partitions receiving data concurrently is a factor to account for when estimating memory pressure. Actual memory usage also depends on the number of pending batches, record sizes, compression, and `buffer.memory`.

Large batches can also increase wait time to accumulate enough data if traffic is intermittent. In addition, large requests must be checked for compatibility with limits on the producer, broker, and topic, such as `max.request.size`, `message.max.bytes`, or `max.message.bytes` depending on configuration and version. Do not increase batch size to the point where requests exceed system limits.

A single record larger than `batch.size` does not mean the producer will split the record into smaller records. `batch.size` is a batching threshold, not a payload-splitting mechanism or a record size limit. Record and request sizes are still governed by their own limits.

## 4. `linger.ms`: wait time to accumulate more records

`linger.ms` tells the producer the maximum extra time it can wait to group more records into a batch before sending an unfilled batch. The value is measured in milliseconds.

Example:

```properties
linger.ms=5
```

If a batch is not yet full, the producer can wait for additional records during this period. If the batch fills up before the wait time expires, the producer can send immediately without waiting the full `linger.ms`.

### 4.1. When does increasing `linger.ms` usually help?

Increasing the wait time can be helpful when incoming traffic is bursty/intermittent or each partition receives records at a moderate rate. Instead of immediately sending a batch with only a few records, the producer gets extra time to accumulate subsequent records.

For example, a partition receiving around 100 records per millisecond can fill a batch quickly. In that case, a small `linger.ms` can still produce large batches because the batch fills before the timer expires. Conversely, if a partition only receives a few records over several milliseconds, increasing linger can increase the number of records per batch.

### 4.2. Trade-offs of wait time

When traffic is low, the first record in a batch may have to wait nearly the entire linger period before the batch is sent. Therefore, increasing `linger.ms` can increase the latency from when the application calls `send()` to when the producer issues the request.

When traffic is high, batches often fill up before linger expires, so increasing linger may have little impact on actual latency. However, you should not assume linger is always free: traffic varies over time, per-partition distribution varies, and buffer state can still cause some batches to wait.

`linger.ms` is not a timeout for the broker to acknowledge a write. It controls batch accumulation time on the producer. Parameters such as `request.timeout.ms`, `delivery.timeout.ms`, and `max.block.ms` address different timeout aspects.

## 5. How the two parameters work together

`batch.size` and `linger.ms` jointly control the data accumulation condition:

| Scenario | Prominent role | Observable behavior |
|---|---|---|
| High traffic per partition | `batch.size` | Batches fill quickly and are sent before linger expires |
| Low traffic per partition | `linger.ms` | Producer waits for more records so batches hold more data |
| Small batch size, high traffic | `batch.size` | Batches are sent frequently, potentially increasing request count |
| Large linger, sparse traffic | `linger.ms` | Batches can be larger, but the first record waits longer |
| Many partitions, few records per partition | Both | Many small batches; increasing linger can group more but increases latency |

One way to visualize it:

```text
A batch is sent when:
  - the batch reaches the batch.size threshold, or
  - the linger.ms wait time has expired,
  - or another producer send condition is triggered.
```

Do not treat the two parameters as independent knobs. Increasing `batch.size` while keeping linger very low may fail to produce large batches under sparse traffic. Increasing linger when batch size is too small also will not group more records beyond the configured threshold.

## 6. Impact on latency, throughput, and compression

### 6.1. Latency

Producer send latency can be broken into several parts: serialization and queueing time, batch wait time, network and broker request time, acknowledgement wait time according to `acks`, plus retries if any. `linger.ms` directly affects batch wait time; `batch.size` indirectly affects when a batch hits its threshold.

When an application has strict per-event SLAs, track p50, p95, and p99. Averages can mask periods when unfilled batches wait for linger or the producer experiences buffer pressure.

### 6.2. Throughput

Throughput is the number of records or bytes processed per unit of time. Batching can increase throughput by reducing per-record overhead. However, if the broker, disk, network, partition leader, or consumer is the bottleneck, increasing batch size may not improve overall throughput.

Measure both records/sec and bytes/sec. Two workloads with the same records/sec but different record sizes can exhibit very different batching and compression characteristics.

### 6.3. Compression

Kafka compresses data per record batch. Larger batches usually give the compression algorithm more data to exploit repeated patterns, which can reduce network bytes and storage bytes. The improvement ratio depends on payload content, codec, batch size, and CPU cost.

If the producer sends many very small batches, compression can be less effective. However, do not increase linger excessively just to optimize compression if application latency becomes unacceptable. Measure `compression-rate-avg`, byte rate, and CPU simultaneously.

### 6.4. Memory and buffer pressure

The producer holds records in buffers before sending. `buffer.memory` sets the total memory the producer allocates for records waiting to be sent. If the producer cannot send fast enough, the accumulator can fill up; new `send()` calls may have to wait up to `max.block.ms` and raise an error if a buffer still cannot be acquired.

Increasing `batch.size` and `linger.ms` can keep records in the accumulator longer and increase memory demand when many partitions are active. If buffer pressure rises, check broker throughput, request latency, retries, partition count, and record size before increasing batch size further.

## 7. Configuring with the Java Kafka client

The following example configures batching explicitly for a producer:

```java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

public class ProducerFactoryExample {
    public static KafkaProducer<String, String> createProducer() {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());

        props.put(ProducerConfig.BATCH_SIZE_CONFIG, 32 * 1024);
        props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
        props.put(ProducerConfig.BUFFER_MEMORY_CONFIG, 64L * 1024 * 1024);
        props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");

        return new KafkaProducer<>(props);
    }
}
```

The values in the example are a starting point for an experiment, not a standard configuration for every environment. `compression.type=lz4` is also an illustrative choice; the codec must be chosen based on client/broker version, CPU, compatibility requirements, and benchmark results. The producer must be closed properly to flush remaining records and release resources.

### 7.1. Sending asynchronously to enable batching

The Producer API is inherently asynchronous. If an application calls `send()` and immediately calls `get()` for every record, the sending thread is blocked waiting for acknowledgement and can reduce the number of pending records available for batching.

Example of sending multiple records while handling results via callback:

```java
for (OrderEvent event : events) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
        "orders",
        event.orderId(),
        event.toJson()
    );

    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            // Record the error and route to the appropriate handling policy.
            return;
        }

        // Partition and offset can be recorded for observability.
    });
}
```

The application still needs to control the number of in-flight records, handle callback errors, and ensure business ordering by design. Asynchronous sending does not mean ignoring backpressure or letting application queues grow without bound.

### 7.2. Do not call `flush()` after every record

`flush()` instructs the producer to send buffered records and wait for in-flight requests to complete per the API. Calling `flush()` after every record eliminates most batching opportunities, increases request count, and can severely degrade throughput.

Typically, only flush at necessary boundaries such as before closing the producer, during a special coordination step, or when the application genuinely needs to ensure previously sent records have been processed before continuing. Do not use flush as a per-message acknowledgement mechanism in the normal flow.

## 8. Configuring with Spring Kafka

Spring Boot allows configuring Kafka producer properties in `application.yml` or `application.properties`. YAML example:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      batch-size: 32768
      properties:
        linger.ms: 5
        buffer.memory: 67108864
        compression.type: lz4
```

`batch-size` is a Spring Boot property mapped to `batch.size`. `linger.ms`, `buffer.memory`, and `compression.type` are Kafka producer properties passed via `properties`. Exact configuration structure may vary across Spring Boot versions; verify against the configuration reference/metadata of your dependency version.

If creating a `ProducerFactory` manually, you can put the corresponding properties in the configuration map:

```java
Map<String, Object> props = new HashMap<>();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class);
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, StringSerializer.class);
props.put(ProducerConfig.BATCH_SIZE_CONFIG, 32 * 1024);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);

ProducerFactory<String, String> producerFactory =
    new DefaultKafkaProducerFactory<>(props);
KafkaTemplate<String, String> kafkaTemplate =
    new KafkaTemplate<>(producerFactory);
```

Spring Kafka does not change the underlying batching mechanism. `KafkaTemplate` still sends through the Kafka producer client, so the rules regarding per-partition batches, linger, buffers, and compression still apply.

## 9. Reading metrics to tell if batching is effective

You cannot conclude batching is good simply by increasing `batch.size` or `linger.ms`. Examine producer metrics alongside application latency and throughput.

| Metric | What it observes | How to interpret |
|---|---|---|
| `batch-size-avg` | Average batch size | Compare against `batch.size`; very small batches can indicate sparse traffic or many partitions |
| `records-per-request-avg` | Average records per request | Shows how effectively records are grouped per request |
| `record-queue-time-avg` | Time records spend in the producer before sending | Increases can reflect linger or queue pressure |
| `request-latency-avg` | Broker request latency | Helps separate batch wait time from broker/network time |
| `compression-rate-avg` | Batch data compression ratio | Evaluates compression effectiveness for the workload |
| `bufferpool-wait-time` | Time producer waits to acquire buffers | Increases signal the need to investigate buffer pressure or a broker falling behind |
| `record-send-rate` | Record send rate | Used to compare throughput before and after tuning |
| `record-error-rate` and `record-retry-rate` | Error and retry rates | Ensures tuning does not increase errors or mask broker issues |

Metric names, units, and export formats can differ by client version or metrics system. Check the actual metrics exposed via your JMX/metrics exporter. In particular, a low `batch-size-avg` does not automatically mean the configured batch size is too small; each partition may simply be receiving too few records within the linger window.

### 9.1. Correlating signals

- Low `batch-size-avg`, low `records-per-request-avg`, and low queue time: the producer may be sending small batches due to sparse traffic or a high partition count. Try increasing linger in a controlled way and observe latency.
- Average batch near the threshold, high request rate: batches may be filling quickly. Increasing batch size can reduce request count if memory and latency permit.
- Queue time rising alongside buffer wait: the producer may be experiencing send or buffer congestion. Check broker/network/retries before increasing batch size.
- Better compression but p99 exceeds SLA: reduce linger or batch size, or review the codec and CPU load.
- Throughput unchanged even though batch size grew: the bottleneck may be at the broker, disk, network, partition leader, or consumer rather than batching.

## 10. Controlled tuning process

Use benchmarks or traffic replay with record sizes, partition counts, key distributions, and send rates close to production. Change one parameter group purposefully and keep other conditions constant for comparison.

A practical process:

1. **Capture baseline:** record throughput in records/sec and bytes/sec, p50/p95/p99 send latency, `batch-size-avg`, `records-per-request-avg`, queue time, buffer wait, retries, and CPU.
2. **Define SLAs:** lock down latency limits, durability requirements, acceptable data loss level, and throughput targets.
3. **Inspect workload:** record message size, active partition count, key skew, producer instance count, and per-partition traffic.
4. **Test linger:** hold batch size constant and increase `linger.ms` in small steps. Observe batch size, queue time, and p99.
5. **Test batch size:** hold linger at a suitable value and vary `batch.size` to observe request rate, throughput, and memory.
6. **Test compression:** if appropriate, benchmark codecs together with batch settings because compression efficiency depends on both payload and batch.
7. **Run long enough:** include warm-up, steady load, and burst phases; avoid drawing conclusions from a short measurement window.
8. **Verify errors and recovery:** confirm retries, buffer wait, delivery timeout, and slow-broker behavior stay within limits.
9. **Select configuration:** choose the option that meets SLAs with suitable throughput and resource usage; save the configuration, workload, and results for reproducibility.

Example test matrix:

| Run | `batch.size` | `linger.ms` | Purpose |
|---|---:|---:|---|
| A | 16 KiB | 0 ms | Minimal-wait baseline |
| B | 16 KiB | 5 ms | Measure impact of linger |
| C | 32 KiB | 5 ms | Measure impact of batch size |
| D | 64 KiB | 5 ms | Check benefit of larger batches |
| E | 32 KiB | 10 ms | Test additional batch accumulation time |

The values above are only an example matrix. Choose test steps according to SLA, traffic, and Kafka version. Do not change `batch.size`, `linger.ms`, `acks`, compression, partition count, and concurrency simultaneously and then attribute the entire result change to one parameter.

## 11. Other factors affecting batching

### 11.1. Partition count and key distribution

Because batches are grouped per partition, more partitions split total traffic further if the send rate does not grow proportionally. A producer sending 10,000 records/sec into 10 partitions has a different opportunity to fill batches than one sending the same volume into 100 partitions.

Key skew also creates uneven batch distribution. One partition may continuously form full batches while many others only have small batches. Producer tuning cannot completely fix key distribution issues; inspect the partitioner and key design.

### 11.2. Record size

With small records, batching usually brings large benefits because per-record overhead is relatively high. With large records, a batch may reach its threshold after only a few records. Measure both records/batch and bytes/batch to understand true effectiveness.

### 11.3. `buffer.memory` and `max.block.ms`

`buffer.memory` limits the memory the producer allocates for pending records. `max.block.ms` limits how long calls such as `send()` can wait when metadata or buffer space is needed. If the producer is congested, increasing `batch.size` without considering `buffer.memory` can worsen memory pressure.

### 11.4. `compression.type`

Compression operates on batches. Larger batches can improve the compression ratio, but codecs have different CPU costs. If producer CPU is already saturated, a heavy codec can reduce throughput even though fewer bytes are transmitted. Benchmarks must record both CPU and network.

### 11.5. `acks`, retries, and delivery timeout

`acks` determines the level of acknowledgement the producer waits for from the broker; retries and idempotence affect how the producer handles transient errors. `delivery.timeout.ms` sets the total time limit for successful delivery before a record is considered failed. These parameters affect send latency, though they are not the batching mechanism itself. When request latency is high, distinguish batch wait time from broker acknowledgement wait time.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Increasing `batch.size` very high without measuring | Increases memory usage; may not improve batches if traffic is sparse | Tune using per-partition metrics |
| Setting `linger.ms` high to maximize batches | Increases record latency at low load | Constrain by p95/p99 SLA |
| Thinking `linger.ms` is broker processing time | Misdiagnoses the root cause of latency | Distinguish queue time, request latency, and delivery timeout |
| Calling `flush()` after every record | Destroys batching opportunities and increases request overhead | Flush at required boundaries, not in per-record flow |
| Calling `send().get()` consecutively for every record | Blocks application producer thread, reducing concurrency | Use callbacks/futures and bound in-flight records |
| Looking only at total throughput | Misses hot partitions and small batches on other partitions | Monitor per-partition metrics and load distribution |
| Measuring only average latency | Misses tail latency | Monitor p50, p95, and p99 |
| Increasing batch size while forgetting request limits | May hit request/record size errors | Check producer, broker, and topic size limits |

## 13. Self-check exercise

A producer sends order events to 48 partitions. Each partition receives records sporadically, `batch-size-avg` is low, `records-per-request-avg` is close to 1, and p99 latency still has an 8 ms budget remaining. Answer:

1. Why can overall producer throughput be high while per-partition batches remain small?
2. What can increasing `linger.ms` improve, and which metrics does it affect?
3. If you increase `batch.size` while keeping `linger.ms` very low, will batches necessarily get larger?
4. Why is increasing `buffer.memory` not the first solution when `bufferpool-wait-time` rises?
5. If larger batches improve compression but p99 exceeds SLA, in which direction should you adjust?
6. Why should you not call `flush()` after every record to be sure data is sent?

Hint: batching happens per partition; linger helps accumulate more records when batches are not full; batch size is a size threshold; buffer wait can be a sign the producer cannot send fast enough; and you need to measure tail latency, throughput, CPU, network, and compression together.

## Conclusion

`batch.size` defines the per-partition batch size threshold, while `linger.ms` gives the producer time to accumulate more records when a batch is not yet full. Increasing these two parameters can reduce request overhead, increase throughput, and improve compression, but can also increase latency and memory pressure. Tune based on per-partition traffic, key distribution, record size, producer metrics, and p95/p99 SLAs. A good configuration is one that meets the real workload's goals with acceptable resources and latency.
