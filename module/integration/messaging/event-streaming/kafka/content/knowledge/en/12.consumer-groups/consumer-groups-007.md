# `max.poll.records`, `fetch.min.bytes`, and Poll Batch Limits

A Kafka consumer reads data using a pull model: the client sends a FetchRequest to the broker to retrieve records from assigned partitions. Several settings affect how much data is pulled over the network and how many records are returned to the application on each poll call. Three settings commonly tuned together are **max.poll.records**, **fetch.min.bytes**, and byte-based fetch limits.

These settings serve distinct roles. max.poll.records caps the number of records the application receives in a single poll; fetch.min.bytes specifies the minimum amount of data the broker should accumulate before returning a fetch response; and max.partition.fetch.bytes and fetch.max.bytes cap fetch response size per partition and per request. Tuning them properly balances throughput, latency, memory usage, and batch processing duration.

## 1. Two Stages: Fetching Data and Returning Records via Poll

The consumer client can fetch data from brokers and buffer it in internal memory. When the application calls poll(), the client returns already-buffered records up to max.poll.records. Thus, the number of records returned in one poll and the number of bytes a broker sends in a FetchResponse are two separate limits.

~~~mermaid
flowchart LR
    A["Application calls poll()"] --> B["KafkaConsumer"]
    B --> C["Fetcher sends FetchRequest"]
    C --> D["Broker returns FetchResponse"]
    D --> E["Consumer buffers fetched records"]
    E --> F["poll() returns at most<br/>max.poll.records"]
    F --> G["Application processes batch"]
    G --> A
~~~

A consumer can receive many bytes across one or more fetch responses and then hand records out gradually across poll calls. Therefore, lowering max.poll.records does not necessarily reduce the volume of data pulled from the broker or the client's memory consumption.

## 2. `max.poll.records` Limits Records Returned per Poll

**max.poll.records** sets the maximum number of records returned to the application by a single poll() call. The common default for Kafka consumers is 500; verify the default for your exact client version.

Example:

~~~properties
max.poll.records=200
~~~

If the consumer has enough data buffered, a single poll can return up to 200 records. The actual count may be lower depending on available data, assigned partitions, fetch responses, poll timing, or other limits.

max.poll.records:

- Limits the number of records the application receives in a single poll.
- Does not limit the byte size of a fetch response.
- Does not directly alter network-level fetch sizes.
- Affects how many records the application must process before the next poll.

### When Should You Lower `max.poll.records`?

Lower this value when each record takes a long time to process, large batches cause memory pressure, or processing duration exceeds the poll interval limit. Smaller batches let the application finish work sooner before the next poll, though they can increase poll, commit, and processing overhead.

### When Should You Increase `max.poll.records`?

Increase this value when per-record processing is lightweight, the consumer can process batches efficiently, and you want to reduce per-record overhead. Larger batches can increase throughput, though they also lengthen processing time per poll and increase how many records may be re-read if a batch has not yet committed.

## 3. `fetch.min.bytes` and `fetch.max.wait.ms`

**fetch.min.bytes** is the minimum amount of data a broker should accumulate for a FetchResponse before replying. The common default is 1 byte, meaning the broker can return data as soon as any record is available.

Setting a higher value allows the broker to wait for more data to form larger responses, improving throughput efficiency when data streams continuously.

Example:

~~~properties
fetch.min.bytes=65536
fetch.max.wait.ms=250
~~~

In this example, the broker tries to accumulate roughly 64 KiB of data before returning a response, while waiting no longer than 250 ms per fetch.max.wait.ms. If the timeout expires before 64 KiB is reached, the broker still returns whatever data is available.

How these two settings work together:

| Setting | Role |
|---|---|
| fetch.min.bytes | Minimum byte threshold the broker tries to accumulate |
| fetch.max.wait.ms | Maximum time the broker waits to reach that byte threshold |

Increasing fetch.min.bytes can improve fetch efficiency and throughput, but increases latency when traffic is low or sporadic. Increasing fetch.max.wait.ms lets the broker wait longer to coalesce data, while potentially delaying record delivery to the consumer.

fetch.max.wait.ms is how long the broker waits for a FetchRequest. It differs from the timeout passed to poll(Duration): the poll timeout is how long the application waits for a result from the consumer API; fetch wait is the broker-side data accumulation wait policy. Both can affect perceived latency, but they are not the same timer.

## 4. Per-Partition and Request-Wide Fetch Limits

Beyond minimum byte thresholds, Kafka consumers also enforce response size ceilings:

| Setting | Scope | Meaning |
|---|---|---|
| max.partition.fetch.bytes | Each partition in a fetch | Maximum bytes the broker should return for one partition |
| fetch.max.bytes | Entire FetchResponse of one request | Maximum bytes the broker should return for a single fetch request |
| fetch.min.bytes | Entire response | Minimum byte threshold the broker tries to accumulate before replying |
| fetch.max.wait.ms | One FetchRequest | Maximum time the broker waits for data to reach fetch.min.bytes |

Common defaults are 1 MiB for max.partition.fetch.bytes and 50 MiB for fetch.max.bytes. Defaults can vary across Kafka client versions, so verify them before applying them in production.

Example:

~~~properties
max.partition.fetch.bytes=1048576
fetch.max.bytes=52428800
~~~

If a consumer is assigned multiple partitions, max.partition.fetch.bytes applies per partition; total data across multiple partitions can exceed that value. fetch.max.bytes caps the total response of a single request, though it is not an absolute cap on the consumer's total memory usage.

### Why Do Brokers Sometimes Return More Bytes Than the Limit?

Kafka must ensure consumers can always make progress. If the first record batch in the first non-empty partition of a fetch response is larger than max.partition.fetch.bytes or fetch.max.bytes, the broker can still return that batch so the consumer does not get stuck indefinitely on a batch exceeding the configured limit.

Therefore, fetch byte settings are target limits for normal responses rather than strict hard walls in every case. Coordinate consumer limits with producer record batch sizes and broker/topic message size limits.

## 5. Distinguishing the Three Types of Limits

| Question | Relevant configuration |
|---|---|
| How many records at most does one poll return to application code? | max.poll.records |
| How many bytes should the broker wait for before returning a fetch response? | fetch.min.bytes |
| How long at most should the broker wait to accumulate data? | fetch.max.wait.ms |
| How many bytes at most should one partition return in a fetch? | max.partition.fetch.bytes |
| How many total bytes at most should one fetch response contain? | fetch.max.bytes |

For instance, max.poll.records=100 does not mean the broker sends at most 100 records or at most 100 KiB. The broker can send more data into the client buffer; the consumer then returns up to 100 records per poll.

## 6. How `max.poll.records` Relates to `max.poll.interval.ms`

**max.poll.interval.ms** is the maximum time allowed between two poll() calls before the consumer is considered stalled in the group. If the application spends too long processing a batch and misses the poll deadline, the consumer can leave the group and trigger partition rebalancing.

Example:

~~~properties
max.poll.records=500
max.poll.interval.ms=300000
~~~

If each record averages 800 ms and 500 records are processed sequentially, estimated processing time is 400 seconds—longer than 5 minutes. The consumer risks breaching max.poll.interval.ms before its next poll.

This is only a rough estimate; real duration must include p95/p99 latency, database/network calls, business retries, GC pauses, and application overhead. Never rely solely on average time.

To reduce the risk:

- Lower max.poll.records so batches finish within the allowed window.
- Optimize record or batch processing at the business layer.
- Offload long-running work from the poll thread while explicitly managing backpressure, partition ownership, and commit ordering.
- Increase max.poll.interval.ms only when long processing is intentional and rebalance impact has been evaluated.

Increasing max.poll.interval.ms does not make a consumer process faster. It only extends the allowed interval between polls; if the application hangs, detecting the stalled consumer takes longer as well.

## 7. Estimating Batch Size from Processing Time

For sequential processing, you can estimate an initial max.poll.records bound from your time budget:

\[
N_{\max} \approx \frac{T_{\text{poll budget}}}{T_{\text{record,p99}}}
\]

Where:

- T_poll budget is the time allocated to batch processing after subtracting poll time, commit time, application overhead, and a safety margin from max.poll.interval.ms.
- T_record,p99 is the 99th-percentile processing time of a single record.
- N_max is the estimated initial upper bound on records per batch.

For example, max.poll.interval.ms is 300 seconds. After reserving 60 seconds for overhead and safety margin, the processing budget is 240 seconds. If p99 per record is 200 ms:

\[
N_{\max} \approx \frac{240000}{200}=1200
\]

You can start testing with max.poll.records below 1200—say 300 or 500—then measure actual batch processing durations and rebalances. This formula is only a starting point; batching effects, concurrency, and per-record latency distributions can shift real results significantly.

If processing asynchronously, do not treat submitting a task to an executor as completing processing. The consumer must bound pending work, prevent polling too fast into an unbounded internal queue, and commit offsets only once records prior to the checkpoint have completed.

## 8. Java Kafka Consumer Configuration Example

Example consumer reading topic orders.events with String keys/values:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "billing-service");
properties.put("key.deserializer", StringDeserializer.class.getName());
properties.put("value.deserializer", StringDeserializer.class.getName());
properties.put("enable.auto.commit", false);
properties.put("max.poll.records", 200);
properties.put("fetch.min.bytes", 65_536);
properties.put("fetch.max.wait.ms", 250);
properties.put("max.partition.fetch.bytes", 1_048_576);
properties.put("fetch.max.bytes", 52_428_800);
properties.put("max.poll.interval.ms", 300_000);

try (KafkaConsumer<String, String> consumer =
         new KafkaConsumer<>(properties)) {
    consumer.subscribe(List.of("orders.events"));

    while (true) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrder(record);
        }

        consumer.commitSync();
    }
}
~~~

This is an illustrative configuration for sequential batch processing. Production applications must handle shutdown, exceptions, rebalances, and safe commits. If processOrder fails, do not commit past unprocessed records.

## 9. Configuring with Spring Boot and Spring Kafka

Consumer properties can be configured in application.yml:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: billing-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      max-poll-records: 200
      fetch-min-size: 65536
      fetch-max-wait: 250ms
      max-poll-interval: 5m
      properties:
        max.partition.fetch.bytes: 1048576
        fetch.max.bytes: 52428800
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: batch
~~~

Supported Spring Boot properties may vary by version. If the binder does not recognize a property, declare it directly under consumer.properties using the standard Kafka property name and verify the resolved configuration at startup.

For batch-processing listeners, you can receive a list of records:

~~~java
import java.util.List;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderBatchListener {

    @KafkaListener(
        topics = "orders.events",
        groupId = "billing-service"
    )
    public void onMessages(List<String> events) {
        for (String event : events) {
            processOrder(event);
        }
    }
}
~~~

To receive batches, enable batch listening on the listener container factory (for example, setBatchListener(true)) or the equivalent setting for your Spring Kafka version. AckMode and error handlers must be designed to match whole-batch processing.

## 10. Balancing Throughput and Latency

Fetch settings introduce explicit trade-offs:

| Goal | Tuning direction to test | Impact to watch |
|---|---|---|
| Lower latency under low traffic | Decrease fetch.min.bytes or fetch.max.wait.ms | Smaller fetch responses, potentially more requests |
| Higher throughput under steady traffic | Moderately increase fetch.min.bytes | Larger fetch batches, though low-traffic latency may rise |
| Shorter processing time per poll | Decrease max.poll.records | Fewer records per batch, more poll calls |
| Lower overhead for lightweight records | Increase max.poll.records | Larger batches, requires enough processing time |
| Support large record batches | Increase max.partition.fetch.bytes and fetch.max.bytes if needed | Memory usage and response sizes may increase |
| Lower rebalance risk from slow processing | Shrink batches or optimize processing; review max.poll.interval.ms | Measure p99 processing time and poll gaps |

Do not raise every limit simultaneously. Adjust one group of settings at a time, measure the impact, and iterate so you can isolate what caused any change.

## 11. Memory Usage and Record Batch Size

Fetch byte limits are not exact caps on total consumer memory. Memory consumption also depends on:

- Number of partitions assigned to the consumer.
- Number of brokers serving fetch requests.
- Number of fetch responses held in internal buffers.
- Size of record batches after decompression.
- Java object overhead after deserialization.
- Number of batches the application processes concurrently.

A JSON payload can occupy significantly more memory once deserialized into objects than the compressed bytes received from the broker. If the application dispatches batches to workers, bound queue sizes and active tasks to avoid retaining too many objects on the heap.

For topics with large record batches, align max.partition.fetch.bytes with producer, broker, and topic message size settings. Kafka allows fetching a first batch that exceeds byte limits to guarantee forward progress, but do not rely on that exception as a substitute for proper size configuration.

## 12. Monitoring Batch and Fetch Effectiveness

When tuning, track both Kafka consumer metrics and application metrics:

- Records consumed rate and bytes consumed rate.
- Average/max fetch size and fetch latency.
- Average records per poll and empty poll ratio.
- Batch processing time at p50/p95/p99.
- Time between polls and rebalance count.
- Consumer lag per partition.
- Heap usage, allocation rate, GC pauses, and queued task count.
- Retry counts when calling databases/APIs from processing logic.

Read consumer lag alongside processing time. Falling lag does not mean the application finished processing if offsets were committed early; rising lag can also simply reflect large batches taking longer while still staying within the poll interval.

## 13. Practical Tuning Workflow

1. Measure baseline metrics with current settings: throughput, fetch latency, poll size, processing p99, lag, and heap.
2. Identify the primary objective: throughput, latency, memory footprint, or rebalance reduction.
3. To increase throughput, test adjusting fetch.min.bytes and fetch.max.wait.ms first while monitoring latency.
4. Tune max.poll.records based on batch processing time and max.poll.interval.ms.
5. Tune max.partition.fetch.bytes/fetch.max.bytes if large record batches or response caps restrict fetches.
6. Run load tests representative of production partition counts, consumer counts, and payload size distributions.
7. Inspect rebalances, memory/GC, and consumer lag after every change.
8. Record configurations and benchmark results so you can roll back if throughput or latency degrades.

## 14. Common Issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Poll returns fewer records than max.poll.records | Broker lacks enough data, fetch incomplete, or only some partitions have records | Check fetch size, lag, traffic, and partition assignment |
| Increasing max.poll.records does not increase throughput | Bottleneck is business logic, broker, network, or fetch bytes | Measure processing time, bytes consumed, and fetch latency |
| Consumer rebalances frequently | Batch processing exceeds max.poll.interval.ms or consumer does not poll steadily | Measure poll gap and p99 processing duration |
| Latency rises after increasing fetch.min.bytes | Broker waits to accumulate enough bytes before replying | Lower fetch.min.bytes or fetch.max.wait.ms |
| Heap grows even with small max.poll.records | Consumer still fetches and buffers bytes; many partitions/brokers or large deserialized objects | Check fetch bytes, assigned partitions, heap, and concurrency |
| Large record batches are not fetched as expected | Partition/response cap or broker/topic/client message size mismatch | Check max.partition.fetch.bytes, fetch.max.bytes, and message size limits |
| Empty polls despite new data arriving | Fetch wait, network latency, assignment, or data landing in unassigned partitions | Check fetch metrics, brokers, and group assignment |

## 15. Self-Check Exercises

1. Does max.poll.records=100 mean the broker sends at most 100 records in a single FetchResponse? Explain.
2. What do fetch.min.bytes=65536 and fetch.max.wait.ms=250 mean when the broker does not yet have 64 KiB of data?
3. How do max.partition.fetch.bytes and fetch.max.bytes differ in scope?
4. Why can an overly large max.poll.records lead to rebalances?
5. A consumer takes 300 ms per record and max.poll.records=500. What is the estimated sequential processing time? Should you check max.poll.interval.ms?
6. Why does lowering max.poll.records not necessarily reduce the bytes fetched by the consumer?
7. If you increase fetch.min.bytes, how can latency under low traffic change?

## Conclusion

max.poll.records caps the number of records returned to the application per poll; fetch.min.bytes and fetch.max.wait.ms control how the broker waits to coalesce data; max.partition.fetch.bytes and fetch.max.bytes cap fetch sizes per partition and per request. Each setting acts on a different stage of the consumption pipeline.

Size batches according to processing duration and max.poll.interval.ms, align fetch bytes with record batch sizes and memory budgets, and tune fetch.min.bytes to match your throughput and latency goals. Measure poll sizes, fetch latency, processing p99, lag, and heap after each adjustment to find the configuration suited to your real workload.
