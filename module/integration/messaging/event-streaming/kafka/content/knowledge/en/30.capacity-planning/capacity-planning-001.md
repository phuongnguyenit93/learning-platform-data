# Estimating Ingress Traffic from Event Rate and Event Size

## Objective

For Kafka capacity planning, you first need to answer two questions: how many events does the system generate per second, and how many bytes does each event occupy after serialization? The product of these two quantities gives the application-level data ingress rate. From there, you can estimate hourly, daily, and peak load as well as the amount of data that needs to be stored.

The calculation is only meaningful when event size is clearly defined. In-memory object size, JSON character count, post-serialization byte count, and the bytes Kafka transmits over the network are different quantities. This lesson walks from business events to serialized bytes, record batches, compression, and observable broker traffic.

After this lesson, you will be able to:

- Determine the event rate from business volume and time windows.
- Measure the size of key, value, and headers after serialization.
- Calculate ingress per event type and total workload.
- Convert bytes/s to MB/s, MiB/s, GB/day, and TiB/day.
- Estimate average, peak, and burst load across time windows.
- Distinguish between payload bytes, Kafka record bytes, compressed batch bytes, and replication traffic.
- Use producer/broker metrics to validate calculations.
- Build a table of assumptions and headroom margins for capacity planning.

## 1. Ingress Traffic Formula

If a workload generates:

- R: number of events per second, in events/s.
- S: average size of one event, in bytes/event.

Then the approximate payload ingress traffic is:

\[
Ingress_{payload} = R \times S
\]

Units:

\[
\frac{events}{s} \times \frac{bytes}{event}
= \frac{bytes}{s}
\]

For example, a system generates 10,000 events/s, with each event averaging 1,024 bytes:

\[
10,000 \times 1,024 = 10,240,000\ bytes/s
\]

Equivalent to:

- 10.24 MB/s in decimal units.
- Approximately 9.77 MiB/s in binary units.

This is the payload rate before accounting for record/batch/protocol overhead and before compression. It is not yet the exact network bandwidth that the broker will observe.

### 1.1. Distinguishing Event Rate and Byte Rate

Two systems with the same event rate can still generate very different loads:

| Workload | Event rate | Average event size | Payload ingress |
|---|---:|---:|---:|
| Small telemetry | 50,000 events/s | 200 B | 10 MB/s |
| Order events | 10,000 events/s | 2 KiB | 20.48 MB/s |
| Document events | 1,000 events/s | 100 KiB | 102.4 MB/s |

A workload with fewer events can still produce a much higher byte rate if the payload is large. Therefore, do not size Kafka using records/s alone.

### 1.2. Units Must Be Consistent

| Unit | Bytes |
|---|---:|
| 1 KB | 1,000 B |
| 1 MB | 1,000,000 B |
| 1 GB | 1,000,000,000 B |
| 1 KiB | 1,024 B |
| 1 MiB | 1,048,576 B |
| 1 GiB | 1,073,741,824 B |
| 1 TiB | 1,099,511,627,776 B |

When writing capacity documentation, state clearly whether decimal MB/GB or binary MiB/GiB is used. Do not mix 1,000 and 1,024 in the same calculation.

## 2. Determining Event Rate from Business Data

Not every system has an events/s metric readily available. You can derive the rate from business volume.

If:

- N: number of business entities within a time interval.
- E: average number of events generated per entity.
- T: length of the time interval in seconds.

Then the average event rate is:

\[
R_{avg} = \frac{N \times E}{T}
\]

For example, a system processes 500,000 orders/day, with each order generating an average of 4 events:

\[
R_{avg} =
\frac{500,000 \times 4}{86,400}
\approx 23.15\ events/s
\]

This is only the 24-hour average. If most orders are created within 10 active hours, the average rate during active hours will be higher:

\[
\frac{2,000,000}{10 \times 3,600}
\approx 55.56\ events/s
\]

In practice, traffic also surges during flash sales, marketing campaigns, end-of-day processing, or batch job runs. Using the daily average to design peak capacity will underestimate load.

### 2.1. Separating Events by Type

An entity can generate multiple event types of different sizes. Build an inventory by event type:

| Event type | Rate | Average size |
|---|---:|---:|
| OrderCreated | 1,000 events/s | 2,048 B |
| PaymentAuthorized | 500 events/s | 819 B |
| InventoryAdjusted | 5,000 events/s | 512 B |

Calculate each type separately:

\[
R_{Order} = 1,000 \times 2,048 = 2,048,000\ B/s
\]

\[
R_{Payment} = 500 \times 819 = 409,500\ B/s
\]

\[
R_{Inventory} = 5,000 \times 512 = 2,560,000\ B/s
\]

Total payload ingress:

\[
R_{total} = 2,048,000 + 409,500 + 2,560,000
= 5,017,500\ B/s
\]

Equivalent to approximately 5.02 MB/s or 4.79 MiB/s.

Do not take a simple arithmetic mean of the three event sizes and multiply by the total rate. The average event size must be weighted by rate:

\[
S_{weighted} =
\frac{\sum_i R_i S_i}{\sum_i R_i}
\]

In the example above, the total event rate is 6,500 events/s and the weighted event size is approximately 772 B/event.

### 2.2. Calculating Rate from Measurement Windows

For running systems, measure the actual number of events across windows:

- 1 second to observe short spikes.
- 10 seconds or 1 minute to observe bursts.
- 5 minutes or 15 minutes to observe sustained peak load.
- 1 hour and 24 hours to understand daily cycles.

Rate within a window:

\[
R_{window} = \frac{EventCount_{window}}{WindowDurationSeconds}
\]

If a 60-second window has 720,000 events:

\[
720,000 / 60 = 12,000\ events/s
\]

When planning, record the average, p95/p99 of the windowed rate, and observed maximum. A 1-second spike and a 15-minute sustained peak require different capacity strategies.

## 3. Determining Actual Event Size

### 3.1. Object Size Is Not Serialized Size

A Java object can occupy much more or much less RAM than the data sent over the wire. An object contains JVM headers, references, padding, collections, and internal structures; those parts do not necessarily appear in a Kafka record.

Conversely, a serializer can add metadata:

- JSON field names, braces, commas, and escape sequences.
- Avro schema ID or serializer-specific envelope.
- Protobuf field tags and wire types.
- Schema Registry framing or custom envelopes.
- UTF-8 encoding for strings.

For example, an object with 8 fields does not mean the event only occupies 8 times the value size. A Vietnamese string can also occupy more UTF-8 bytes than the number of visible characters.

Therefore, measure after the actual serializer. Do not use the JSON character count or heap object size as the byte size.

### 3.2. Application-Level Size Components

At the application level, you can break this down as:

\[
S_{app} = S_{key} + S_{value} + S_{headers}
\]

Where:

- S_key: bytes of the key after the key serializer; can be 0 if the key is null.
- S_value: bytes of the value after the value serializer; can be 0 if the value is null.
- S_headers: total bytes of header names and header values after encoding.

Example:

| Component | Size |
|---|---:|
| UTF-8 Key | 24 B |
| UTF-8 JSON Value | 1,200 B |
| Header event-type | 18 B |
| Header trace-id | 32 B |
| Header source | 8 B |
| Approximate application total | 1,282 B |

This is the total bytes of key/value/header data, excluding record field encoding, record batch header, request protocol, and TCP/TLS/IP/Ethernet overhead.

### 3.3. Kafka Records and Record Batches

Kafka stores and transmits records in record batches. A batch has its own header; each record inside has fields such as:

- Record length and attributes.
- Timestamp delta and offset delta.
- Key length and key bytes.
- Value length and value bytes.
- Header count and header key/value pairs.

Each header also has length fields and the header name. Length fields use varint encoding, so overhead varies with actual values. A batch has a base offset, batch length, leader epoch, magic, CRC, attributes, and other metadata.

Therefore:

\[
S_{record} \neq S_{key} + S_{value} + S_{headers}
\]

And:

\[
S_{batch} \approx S_{batchHeader}
+ \sum_{j=1}^{n} S_{record,j}
\]

A batch has a shared header amortized across multiple records. The fuller the batch, the smaller the batch overhead per record typically becomes. Large record sizes, many headers, or batches containing only a single record can make overhead proportionally higher.

Do not add a fixed byte overhead per record for precise forecasting. Use the payload formula for an initial estimate and use metrics/benchmarks to calibrate the record/batch/protocol overhead.

## 4. Calculating Ingress Across Multiple Event Types

With multiple event types, the general formula is:

\[
Ingress_{payload} = \sum_{i=1}^{n} R_i \times S_i
\]

Where R_i is the rate and S_i is the average serialized application size of the i-th event type.

Example:

| Topic/event type | Average rate | Serialized size | Payload ingress |
|---|---:|---:|---:|
| orders.created | 8,000/s | 1.5 KiB | 12.29 MB/s |
| payments.authorized | 2,000/s | 2 KiB | 4.10 MB/s |
| inventory.changed | 10,000/s | 700 B | 7.00 MB/s |
| **Total** | **20,000/s** | — | **23.39 MB/s** |

The total event rate is the sum of the rates, while the total byte rate is the sum of each rate × size product. You can compute a weighted size for reporting:

\[
S_{weighted} =
\frac{Ingress_{payload}}{R_{total}}
\]

However, when sizing topics, still keep per-topic figures because retention, compression, partitions, key distribution, and consumer groups may differ.

### 4.1. Multiple Producers

If multiple applications write to the cluster:

\[
Ingress_{cluster} = \sum_{p=1}^{m} Ingress_{producer,p}
\]

Tabulate by service:

| Producer | Event rate | Average size | Payload ingress |
|---|---:|---:|---:|
| order-service | 8,000/s | 1.5 KiB | 12.29 MB/s |
| payment-service | 2,000/s | 2 KiB | 4.10 MB/s |
| inventory-service | 10,000/s | 700 B | 7.00 MB/s |
| **Total** | **20,000/s** | — | **23.39 MB/s** |

Avoid double-counting when the same event is forwarded across multiple services or republished to multiple topics. Be explicit about whether you are calculating original application ingress or the total number of records Kafka receives across all topics.

### 4.2. Fan-Out and Duplicate Publishing

One business event can be published to multiple topics or multiple clusters. If a producer sends one event to three topics, the broker receives three times the record bytes. If a pipeline reads an event and republishes it, that counts as new ingress at the destination topic.

Distinguish between:

- Unique business events/s.
- Kafka records produced/s.
- Total bytes produced/s across all topics.

Broker capacity depends on actual Kafka records/bytes, not just unique business events.

## 5. From Average to Peak and Burst

### 5.1. Peak Multiplier

If you do not yet have a long enough measured profile, you can model peak using a multiplier:

\[
R_{peak} = R_{avg} \times PeakFactor
\]

Example:

- Average: 12,000 events/s.
- Assumed peak factor: 2.5.
- Peak: 30,000 events/s.

With an average event size of 1.5 KiB:

\[
Ingress_{peak} = 30,000 \times 1,536
= 46,080,000\ B/s
\]

Equivalent to approximately 46.08 MB/s or 43.95 MiB/s payload before compression.

A peak factor is only an assumption when data is lacking. Once metrics are available, use peak rates across 1-second, 10-second, 1-minute, and 15-minute windows to describe load more accurately.

### 5.2. Burst Volume

If a burst rate is sustained for D seconds:

\[
BurstBytes = R_{burst} \times S_{avg} \times D
\]

For example, 30,000 events/s, size 1.5 KiB, and a burst lasting 120 seconds:

\[
30,000 \times 1,536 \times 120
= 5,529,600,000\ bytes
\]

Equivalent to approximately 5.53 GB of payload in two minutes.

This is the amount of data the producer sends during the burst. Consumers may process concurrently; if consumers cannot keep up, the difference becomes backlog.

### 5.3. Distinguishing Peak Rate and Burst Volume

Peak rate answers "how many bytes enter per second?" Burst volume answers "how many bytes arrive during the entire load surge?" Both are necessary:

- Network and broker request capacity care about bytes/s.
- Storage/retention care about accumulated bytes.
- Consumer capacity cares about processing rate and backlog.
- Recovery planning cares about burst duration and backlog drain rate.

### 5.4. Do Not Arbitrarily Combine Percentiles

Do not default to multiplying p99 event rate by p99 event size and calling it the p99 byte rate. The two distributions may be correlated or independent, and the byte rate in a window is the sum of the sizes of many events.

Prefer measuring the byte rate directly per window. If you must forecast from separate data, build a workload envelope using grounded scenarios: observed peak rate, size distribution by event type, and the correlation between rate and size.

## 6. Compression and Actual Transmitted Traffic

Producers typically group records into batches and compress each batch before sending. The compression ratio depends on:

- The codec such as gzip, snappy, lz4, or zstd.
- Batch size and number of records per batch.
- Payload content: JSON with repeated fields usually compresses better than already-compressed or encrypted data.
- Distribution of keys, headers, and record sizes.
- Per-partition event rate and linger settings.

Define the empirical compression ratio:

\[
C = \frac{CompressedBatchBytes}{UncompressedBatchBytes}
\]

If C = 0.45, the batch after compression is about 45% of its uncompressed size. Estimated batch traffic:

\[
Ingress_{compressed} \approx Ingress_{uncompressed} \times C
\]

For example, a payload rate of 17.58 MiB/s and an observed compression ratio of 0.45:

\[
17.58 \times 0.45 \approx 7.91\ MiB/s
\]

This is the estimated compressed record-batch bytes before adding request/protocol/network overhead. Do not treat 7.91 MiB/s as the exact NIC bandwidth.

In Kafka producer metrics, `compression-rate-avg` is defined as the ratio of compressed batch size to uncompressed size. A lower value generally means smaller compressed batches. Obtain the ratio from a real workload rather than assuming every topic has the same ratio.

### 6.1. Compression Depends on Batching

If each partition receives only a few records within a time interval, batches may be small and compression less effective. For the same payload, a producer with dense traffic generally forms better batches than one with sparse traffic.

Therefore, do not take a compression ratio from a single test and apply it to the entire cluster. Measure per topic and workload, especially when:

- A topic has small event sizes and sparse traffic.
- A topic has large payloads with few records.
- A topic has JSON with many repeated fields.
- A topic has already-compressed payloads such as images, video, or archives.

### 6.2. Compression Does Not Reduce All Traffic Types

Compression reduces the size of transmitted record batches, but does not eliminate:

- TLS record overhead.
- TCP/IP/Ethernet headers.
- Kafka request/response framing.
- Metadata and control traffic.
- Consumer fetch response overhead.
- Replication and reassignment traffic.

Brokers may also need to decompress, convert message formats, or recompress depending on configuration and version. Measure both CPU and byte rates to assess total cost.

## 7. From Payload Ingress to Broker and Cluster Traffic

Do not use a single "Kafka traffic" number for all purposes. Distinguish between the streams:

| Quantity | Meaning |
|---|---|
| Application payload ingress | Total serialized key/value/headers generated by applications |
| Producer batch bytes | Record batches after Kafka forms batches and applies compression |
| Broker client ingress | Byte rate the broker receives from producer clients |
| Replication traffic | Bytes brokers exchange with other brokers to replicate partitions |
| Consumer egress | Bytes the broker sends to consumer groups |
| Network interface traffic | Actual bytes passing through the NIC, including protocol layers and other traffic |

### 7.1. Replication Is Not Producer Ingress

With replication factor 3, the leader and two followers each store a copy of the data. Producers only send records to the leader; followers fetch data from the leader. Therefore:

- Producer client ingress is not automatically multiplied by three.
- Logical storage for the topic must account for all three replicas.
- Inter-broker network carries additional replication traffic.
- Broker egress to consumer groups is a separate stream.

Do not multiply producer ingress by the replication factor and call the result `BytesInPerSec` from clients. Estimate storage and inter-broker network separately based on replica placement.

### 7.2. Consumer Groups Add Egress

If three independent consumer groups read a topic, each group can read the entire stream. Data egress to consumers can therefore be roughly three times the data read by one group, before accounting for fetch batching, retries, replays, and leader distribution.

If a consumer group has multiple members, they share the group's partitions; each member does not read the entire topic. You must distinguish the number of groups from the number of consumer instances.

### 7.3. Estimating Storage from Ingress

With average stored ingress B bytes/s, retention T seconds, and replication factor RF:

\[
Storage_{logical} \approx B \times T \times RF
\]

For example, 10 MiB/s, 7-day retention, and RF=3:

\[
10 \times 604,800 \times 3
= 18,144,000\ MiB
\]

Equivalent to approximately 17.3 TiB across all replicas, before indexes, segments, filesystem overhead, retention overlap, compaction, and headroom.

In the storage formula, use the byte rate close to what is actually persisted on the log after compression/recompression. Do not use the uncompressed payload rate if the topic stores compressed batches and no recompression step changes the size.

## 8. Measuring Post-Serialization Size in Java

To get reliable numbers, measure the byte array that the actual serializer produces. The following helper calculates the bytes of key, value, and headers:

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;
import org.apache.kafka.common.serialization.Serializer;

public final class EventSizeEstimator {

    private EventSizeEstimator() {
    }

    public static <K, V> long estimateApplicationBytes(
            String topic,
            K key,
            V value,
            Headers headers,
            Serializer<K> keySerializer,
            Serializer<V> valueSerializer) {

        byte[] keyBytes = keySerializer.serialize(topic, key);
        byte[] valueBytes = valueSerializer.serialize(topic, value);

        long total = lengthOf(keyBytes) + lengthOf(valueBytes);

        for (Header header : headers) {
            total += header.key().getBytes(StandardCharsets.UTF_8).length;
            total += lengthOf(header.value());
        }

        return total;
    }

    private static int lengthOf(byte[] bytes) {
        return bytes == null ? 0 : bytes.length;
    }
}
~~~

This helper only counts the bytes of the serialized key, value, and header contents. It does not include varint/record fields, record batch headers, request protocol, compression, or TCP/TLS/IP overhead. When using it in a real application:

- Use the exact serializer and configuration of the running producer.
- Avoid serializing a second time just to measure if CPU cost is significant.
- You can measure at the serialization boundary and then pass the byte arrays to the producer.
- Record a size histogram rather than only an average.
- Do not log payloads just to inspect size.

If key or value is null, the serializer may return null; the helper treats that part as 0 payload bytes. Kafka still encodes the corresponding length/record metadata fields.

### 8.1. Measuring JSON Properly

If the producer uses a JSON serializer, measure the byte output of the serializer. Do not use `String.length()` because `length()` counts UTF-16 code units of a Java `String`, not UTF-8 bytes.

For UTF-8 JSON:

~~~java
byte[] jsonBytes = json.getBytes(StandardCharsets.UTF_8);
int serializedSize = jsonBytes.length;
~~~

However, this is only accurate if that byte array is actually the payload sent to Kafka. If the serializer adds a schema ID, envelope, or metadata, measure the output of the actual serializer.

## 9. Validating with Kafka Metrics

Calculations from event rate and serialized size are an initial model. After deployment, compare them against producer and broker metrics.

### 9.1. Producer Metrics

Useful metrics:

| Metric | Meaning |
|---|---|
| record-send-rate | Number of records sent by the producer per second |
| record-size-avg | Average record size |
| record-size-max | Maximum record size |
| per-topic byte-rate | Bytes sent per second by the producer for a topic |
| batch-size-avg | Average batch size |
| records-per-request-avg | Average number of records per request |
| compression-rate-avg | Ratio of compressed batch size to uncompressed size |
| record-retry-rate | Number of retried records per second |
| record-error-rate | Number of failed records per second |

Per-topic `byte-rate` measures the rate of bytes the producer sends in record batches; in the producer implementation, the value is recorded from the estimated batch size after the batch is compressed. Therefore, compare this metric with the compressed batch estimate, not directly with the uncompressed payload rate. `record-size-avg` helps verify record size assumptions; `compression-rate-avg` shows the compressed-to-uncompressed batch ratio.

### 9.2. Broker Metrics

Monitor the broker topic metrics:

| Metric | Meaning |
|---|---|
| MessagesInPerSec | Number of messages/records received by the broker |
| BytesInPerSec | Bytes received by the broker from clients |
| ReplicationBytesInPerSec | Bytes received by the broker from other brokers |
| BytesOutPerSec | Bytes sent by the broker to clients |
| ReplicationBytesOutPerSec | Bytes sent by the broker to other brokers |

`BytesInPerSec` and `ReplicationBytesInPerSec` are two separate streams. If you combine them, it becomes difficult to tell whether producer traffic increased or replication traffic increased due to recovery/reassignment.

### 9.3. Comparing Model and Reality

| Comparison | Question |
|---|---|
| Event count vs MessagesInPerSec | Are there duplicate publishes or writes to multiple topics? |
| Estimated compressed batch bytes vs producer byte-rate | Were key, headers, serializer envelope, and compression included? |
| Producer byte-rate vs broker BytesInPerSec | Are there differences due to sampling, compression, or metric scope? |
| Compression ratio vs batch-size-avg | Are batches large enough and is the payload compressible? |
| Broker BytesInPerSec vs NIC receive | Is there protocol overhead, replication, or other traffic? |
| ReplicationBytesInPerSec vs replica movement | Is recovery/reassignment running? |

Do not expect metrics to match identically: they are measured at different layers, have different sampling intervals, and may apply different aggregations.

## 10. Complete Capacity Estimate Example

Assume an event streaming system has:

- 12,000 events/s during a normal peak hour.
- Average serialized application size of 1.5 KiB/event.
- Reserve peak factor of 2.5.
- Compression ratio measured from batch benchmarks of 0.45.
- Retention to be calculated separately once the byte rate stored on the log is known.

### Step 1: Calculate Payload Ingress

\[
12,000 \times 1,536
= 18,432,000\ B/s
\]

Equivalent to:

- 18.43 MB/s.
- 17.58 MiB/s.

### Step 2: Calculate Peak Ingress

\[
R_{peak} = 12,000 \times 2.5 = 30,000\ events/s
\]

\[
30,000 \times 1,536
= 46,080,000\ B/s
\]

Equivalent to approximately 46.08 MB/s or 43.95 MiB/s payload before compression.

### Step 3: Estimate Compressed Batch Bytes

At average load:

\[
17.58 \times 0.45 \approx 7.91\ MiB/s
\]

At peak:

\[
43.95 \times 0.45 \approx 19.78\ MiB/s
\]

These are estimated batch bytes using the observed compression ratio, excluding request/network overhead. The compression ratio at peak may differ if batch sizes and payload distributions change.

### Step 4: Estimate Daily Volume

If 17.58 MiB/s is sustained continuously for 24 hours:

\[
17.58 \times 86,400
\approx 1,518,912\ MiB/day
\]

Equivalent to roughly 1.45 TiB/day of uncompressed payload. If the log retains compressed batches at a ratio of 0.45, the theoretical compressed volume will be lower, but actual disk/log measurements must be used to finalize retention capacity.

### Step 5: Verify with Metrics

After deployment, compare:

1. Producer `record-send-rate` against 12,000 events/s.
2. Producer `record-size-avg` against 1.5 KiB.
3. Producer topic `byte-rate` against the compressed batch estimate of about 7.91 MiB/s; 18.43 MB/s is the uncompressed payload rate.
4. Producer `compression-rate-avg` against 0.45 and check whether batch sizes match the benchmark.
5. Broker `BytesInPerSec` against the compressed batch rate sent by producers to brokers, aggregated over the same topic/broker scope and measurement window.
6. Broker `ReplicationBytesInPerSec` separately for replication traffic.

If there is a large discrepancy, check event fan-out, duplicate publishing, headers, serializer framing, compression, sampling intervals, and metric aggregation.

## 11. Input Collection Checklist

Before submitting a capacity estimate, collect:

- [ ] Event types and target topics.
- [ ] Daily/hourly event counts and rates across 1s, 1m, 5m, and 15m windows.
- [ ] Average, p95, p99, and maximum event sizes after serialization.
- [ ] Key size and headers size.
- [ ] Serializer and schema/envelope in use.
- [ ] Compression codec and benchmarked compression ratio.
- [ ] Producer count and number of publishes per business event.
- [ ] Peak factor, burst duration, and peak event schedule.
- [ ] Consumer group count and replay/backfill patterns.
- [ ] Replication factor and inter-broker traffic.
- [ ] Retention and compaction policy.
- [ ] Producer/broker byte metrics for post-deployment reconciliation.

## 12. Practice Labs and Self-Check

### Practice A — Calculate Ingress from Business Volume

1. Choose a business domain such as orders, payments, or telemetry.
2. Estimate entities/day and events/entity.
3. Calculate the 24-hour average event rate and the active-hours average rate.
4. Record the peak rate over a 1-minute window.
5. Explain why the daily average is insufficient for network sizing.

### Practice B — Measure Serialized Event Size

1. Create a Java producer with the application's actual serializer.
2. Serialize key, value, and headers into byte arrays.
3. Record a size histogram by event type.
4. Compare JSON character length with UTF-8 byte length.
5. Measure p50/p95/p99 and maximum to identify abnormally large payloads.

### Practice C — Calculate Byte Rate and Compression

1. Tabulate rate and average size for at least three event types.
2. Calculate payload ingress by summing R_i × S_i.
3. Run the producer with the codec used in production.
4. Collect `byte-rate`, `batch-size-avg`, and `compression-rate-avg`.
5. Calculate compressed batch byte rate and compare with broker `BytesInPerSec`.
6. Explain discrepancies caused by record/batch/protocol overhead and sampling.

### Practice D — Peak and Burst Estimation

1. Choose a peak factor from data or a clearly documented assumption.
2. Calculate peak bytes/s.
3. Calculate total burst bytes over 30 seconds, 5 minutes, and 15 minutes.
4. Compare burst volume with consumer processing capacity.
5. Propose headroom levels and how to verify them with load tests.

### Self-Check Questions

1. What is the basic formula to calculate payload ingress from event rate and event size?
2. Why is records/s insufficient to describe Kafka load?
3. How is event rate derived from business volume?
4. Why must size be measured after the serializer?
5. How does JVM object size differ from serialized size?
6. How do key, value, and headers contribute to application bytes?
7. What overhead components exist in a Kafka record batch?
8. How is the weighted average event size calculated?
9. Why should you not multiply p99 rate by p99 event size and call it the p99 byte rate?
10. How do peak rate and burst volume differ?
11. How is compression ratio defined in producer metrics?
12. Why does compression ratio depend on batching and payload content?
13. How does producer ingress differ from replication traffic?
14. How do multiple consumer groups affect byte egress?
15. Which metrics help reconcile a capacity estimate with actual brokers?

## Conclusion

Ingress estimation starts with event rate and post-serialization byte size. For multiple event types, sum each rate × size product; use windowed rates to distinguish average, peak, and burst. Then incorporate Kafka record/batch overhead, compression, and protocol overhead using real measurements. Producer `byte-rate` and broker `BytesInPerSec` verify client ingress; `ReplicationBytesInPerSec` must be tracked separately. When assumptions are documented and validated against metrics, the capacity estimate becomes a reliable input for planning network, storage, partitions, and headroom.

## References

- [Apache Kafka 4.4 — Message Format](https://kafka.apache.org/44/implementation/message-format/)
- [Apache Kafka 4.4 — Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 — Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 — Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
